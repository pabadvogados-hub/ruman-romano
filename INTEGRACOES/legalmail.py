# -*- coding: utf-8 -*-
"""LegalMail: intimacoes diarias chegam por e-mail (em geral pela manha).

Duas vias:
1. IMAP (ler_caixa): le a caixa que recebe o LegalMail. Abre a pasta em somente-leitura (BODY.PEEK)
   e nao marca nada como lido.
2. Upload manual (parse_arquivo): .eml, .txt, .html, .pdf ou .json (lista de itens ja prontos).
   A via manual funciona sem nenhuma credencial.

Variaveis (config/.env): LEGALMAIL_IMAP_HOST, LEGALMAIL_IMAP_PORTA, LEGALMAIL_IMAP_USUARIO,
LEGALMAIL_IMAP_SENHA, LEGALMAIL_IMAP_PASTA, LEGALMAIL_REMETENTE, LEGALMAIL_IMAP_DIAS.

Item devolvido: {processo, tribunal, data_disponibilizacao, teor, prazo, origem}.
  - processo: numero CNJ (NNNNNNN-DD.AAAA.J.TR.OOOO)
  - tribunal: derivado do segmento J.TR do CNJ (ex.: 8.05 = TJBA)
  - prazo: numero de dias citado no texto (inteiro) ou None. So uma pista: conferir antes de computar.

Porte do conector ja usado em outro projeto do escritorio, sem dados daquele projeto.
"""
import email
import html
import imaplib
import io
import json
import os
import re
from datetime import date, timedelta
from email.header import decode_header, make_header

try:
    import escritorio_config as _CFG
except Exception:      # chamado de fora de INTEGRACOES
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import escritorio_config as _CFG

NOME = 'LegalMail'
VARS_IMAP = ('LEGALMAIL_IMAP_HOST', 'LEGALMAIL_IMAP_USUARIO', 'LEGALMAIL_IMAP_SENHA')

CNJ = re.compile(r'\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b')
DATA = re.compile(r'\b(\d{2}/\d{2}/\d{4})\b')
PRAZO = re.compile(r'prazo[^.\n]{0,60}?(\d{1,3})\s*(?:\([^)]*\)\s*)?dias?', re.IGNORECASE)
DISPONIB = re.compile(r'disponibiliza\w*[^.\n]{0,40}?(\d{2}/\d{2}/\d{4})', re.IGNORECASE)

# (segmento J, TR) -> sigla. Demais caem em "Justica J.TR".
TRIBUNAIS = {
    ('8', '05'): 'TJBA', ('8', '19'): 'TJRJ', ('8', '26'): 'TJSP',
    ('4', '01'): 'TRF1', ('4', '03'): 'TRF3',
    ('5', '05'): 'TRT5',
    ('3', '00'): 'STJ', ('1', '00'): 'STF',
}
SEGMENTO = {'1': 'STF', '3': 'STJ', '4': 'Justica Federal', '5': 'Justica do Trabalho',
            '6': 'Justica Eleitoral', '8': 'Justica Estadual', '9': 'Justica Militar Estadual'}


def _v(nome, padrao=''):
    return _CFG.valor(nome, padrao)


def faltando():
    return [n for n in VARS_IMAP if not _v(n)]


def tribunal_do_cnj(numero: str) -> str:
    partes = numero.split('.')
    if len(partes) < 5:
        return ''
    j, tr = partes[2], partes[3]
    return TRIBUNAIS.get((j, tr), '%s (%s.%s)' % (SEGMENTO.get(j, 'Justica ' + j), j, tr))


def status() -> dict:
    falt = faltando()
    return {
        'conector': 'legalmail',
        'nome': NOME,
        'modo': 'imap' if not falt else 'upload',
        'configurado': not falt,
        'faltando': falt,
        'vias': {'imap': not falt, 'upload_manual': True},
        'observacao': 'Sem IMAP configurado, use o upload manual do arquivo da intimacao.',
    }


def testar() -> dict:
    """Confere o login IMAP (so leitura). Sem IMAP, diz que so o upload esta disponivel."""
    st = status()
    if not st['configurado']:
        return {'ok': True, 'modo': 'upload',
                'mensagem': 'IMAP nao configurado: so o upload manual esta disponivel.'}
    try:
        with _conectar() as m:
            typ, dados = m.select(_v('LEGALMAIL_IMAP_PASTA', 'INBOX'), readonly=True)
            if typ != 'OK':
                return {'ok': False, 'modo': 'imap', 'mensagem': 'Pasta IMAP nao encontrada.'}
            return {'ok': True, 'modo': 'imap',
                    'mensagem': 'Login IMAP ok. Mensagens na pasta: %s.' % dados[0].decode()}
    except Exception as e:
        return {'ok': False, 'modo': 'imap', 'mensagem': 'Falha IMAP: %s' % e.__class__.__name__}


def _conectar() -> imaplib.IMAP4_SSL:
    porta = int(_v('LEGALMAIL_IMAP_PORTA', '993') or 993)
    m = imaplib.IMAP4_SSL(_v('LEGALMAIL_IMAP_HOST'), porta, timeout=30)
    m.login(_v('LEGALMAIL_IMAP_USUARIO'), _v('LEGALMAIL_IMAP_SENHA'))
    return m


def ler_caixa(dias: int | None = None) -> dict:
    """Le as mensagens recentes do LegalMail e devolve os itens. Nao altera a caixa."""
    if not status()['configurado']:
        raise RuntimeError('IMAP do LegalMail nao configurado (faltam: %s).' % ', '.join(faltando()))
    dias = dias or int(_v('LEGALMAIL_IMAP_DIAS', '2') or 2)
    desde = (date.today() - timedelta(days=dias)).strftime('%d-%b-%Y')
    criterio = '(SINCE %s)' % desde
    remetente = _v('LEGALMAIL_REMETENTE')
    if remetente:
        criterio = '(SINCE %s FROM "%s")' % (desde, remetente)

    itens, mensagens = [], 0
    with _conectar() as m:
        m.select(_v('LEGALMAIL_IMAP_PASTA', 'INBOX'), readonly=True)
        typ, dados = m.search(None, criterio)
        ids = dados[0].split() if typ == 'OK' and dados and dados[0] else []
        for num in ids:
            typ, partes = m.fetch(num, '(BODY.PEEK[])')
            if typ != 'OK' or not partes or not isinstance(partes[0], tuple):
                continue
            mensagens += 1
            msg = email.message_from_bytes(partes[0][1])
            assunto = _decodificar(msg.get('Subject', ''))
            itens.extend(parse_texto('%s\n%s' % (assunto, _texto_do_email(msg)), origem='imap'))
    return {'modo': 'imap', 'mensagens': mensagens, 'itens': _unicos(itens), 'periodo_dias': dias}


def parse_arquivo(nome: str, conteudo: bytes) -> dict:
    """Upload manual. Devolve os itens e o total."""
    nome_l = (nome or '').lower()
    if nome_l.endswith('.json'):
        dados = json.loads(conteudo.decode('utf-8-sig'))
        if isinstance(dados, dict):
            dados = dados.get('itens', [])
        itens = [_normalizar_item(x, origem='upload') for x in dados]
    elif nome_l.endswith('.eml'):
        msg = email.message_from_bytes(conteudo)
        itens = parse_texto(_decodificar(msg.get('Subject', '')) + '\n' + _texto_do_email(msg), origem='upload')
    elif nome_l.endswith('.pdf'):
        itens = parse_texto(_texto_pdf(conteudo), origem='upload')
    elif nome_l.endswith(('.html', '.htm')):
        itens = parse_texto(_sem_tags(conteudo.decode('utf-8', 'replace')), origem='upload')
    elif nome_l.endswith('.txt'):
        itens = parse_texto(conteudo.decode('utf-8', 'replace'), origem='upload')
    else:
        raise ValueError('Formato sem leitor: use .eml, .txt, .html, .pdf ou .json')
    itens = _unicos(itens)
    return {'modo': 'upload', 'arquivo': nome, 'itens': itens, 'total': len(itens)}


def parse_texto(texto: str, origem: str = '') -> list:
    """Um item por numero CNJ encontrado. O teor vai do numero ate o proximo numero da mensagem."""
    texto = texto or ''
    itens = []
    marcas = list(CNJ.finditer(texto))
    for i, m in enumerate(marcas):
        numero = m.group(0)
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        trecho = re.sub(r'\s+', ' ', texto[m.start():fim]).strip()[:1500]
        data = ''
        dm = DISPONIB.search(trecho) or DATA.search(trecho)
        if dm:
            data = dm.group(1)
        pm = PRAZO.search(trecho)
        itens.append({
            'processo': numero,
            'tribunal': tribunal_do_cnj(numero),
            'data_disponibilizacao': data,
            'teor': trecho,
            'prazo': int(pm.group(1)) if pm else None,
            'origem': origem,
        })
    return itens


def _normalizar_item(x: dict, origem: str) -> dict:
    return {
        'processo': x.get('processo', ''),
        'tribunal': x.get('tribunal') or tribunal_do_cnj(x.get('processo', '')),
        'data_disponibilizacao': x.get('data_disponibilizacao', ''),
        'teor': x.get('teor', ''),
        'prazo': x.get('prazo'),
        'origem': origem,
    }


def _unicos(itens: list) -> list:
    vistos, saida = set(), []
    for it in itens:
        chave = (it['processo'], it['data_disponibilizacao'], it['teor'][:80])
        if chave not in vistos:
            vistos.add(chave)
            saida.append(it)
    return saida


def _decodificar(valor: str) -> str:
    try:
        return str(make_header(decode_header(valor or '')))
    except Exception:
        return valor or ''


def _texto_do_email(msg) -> str:
    partes_txt, partes_html = [], []
    for parte in msg.walk():
        if parte.get_content_maintype() != 'text':
            continue
        payload = parte.get_payload(decode=True) or b''
        texto = payload.decode(parte.get_content_charset() or 'utf-8', 'replace')
        (partes_html if parte.get_content_subtype() == 'html' else partes_txt).append(texto)
    if partes_txt:
        return '\n'.join(partes_txt)
    return _sem_tags('\n'.join(partes_html))


def _sem_tags(texto: str) -> str:
    texto = re.sub(r'(?is)<(script|style).*?</\1>', ' ', texto)
    texto = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>', '\n\n', texto)
    return html.unescape(re.sub(r'<[^>]+>', ' ', texto))


def _texto_pdf(conteudo: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ValueError('Leitura de PDF indisponivel (pypdf nao instalado).')
    leitor = PdfReader(io.BytesIO(conteudo))
    return '\n\n'.join((p.extract_text() or '') for p in leitor.pages)
