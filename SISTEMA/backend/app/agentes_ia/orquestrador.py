# -*- coding: utf-8 -*-
"""Hermes, o orquestrador: escolhe o agente, revisa a resposta antes de sair e registra cada decisão.

Ordem de uma mensagem:
  1. cliente já contratado -> agente 'clientes';
  2. área já definida na conversa -> segue com o agente dela, salvo se a última fala aponta, de forma
     clara, outra área (troca de agente sem recomeçar a conversa);
  3. sem área -> 'recepcao'; se ela identificar a área, o agente da área responde na mesma vez;
  4. área desligada, sem agente no disco ou erro no agente -> humano (nada sai sozinho).

Depois de escrita, a resposta passa pela revisão: código primeiro; a IA só entra quando o texto
toca tema jurídico e o código não decidiu. Se reprovar, segura e chama gente.

Registro: uma linha por decisão (agente, área, resultado, motivo, revisão, tempo). A conversa não é gravada.
"""
import difflib
import re
import sys
import time
from datetime import datetime, time as hora, timedelta, timezone

from sqlalchemy import Boolean, DateTime, Integer, String, create_engine, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .. import nucleos as N
from ..config import settings
from ..database import Base
from ..whatsapp import guarda_juridica as G
from . import recesso

EM_TRIAGEM, QUALIFICADO, DESQUALIFICADO, HUMANO = 'em_triagem', 'qualificado', 'desqualificado', 'humano'
RESULTADOS = (EM_TRIAGEM, QUALIFICADO, DESQUALIFICADO, HUMANO)
APOIO = {'recepcao': 'Recepção', 'clientes': 'Clientes'}
TODAS = N.ORDEM + tuple(APOIO)
REVISOES = ('liberado', 'liberado_ia', 'segurado', 'sem_envio')
BRT = timezone(timedelta(hours=-3))  # o Brasil não tem horário de verão desde 2019
TEXTO_ESPERA = 'Recebi sua mensagem e já passei para %s, que responde por aqui.'


# ---------------------------------------------------------------- tabelas
class DecisaoAgente(Base):
    __tablename__ = 'agentes_ia_decisoes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    agente: Mapped[str] = mapped_column(String(40), default='')
    area: Mapped[str] = mapped_column(String(40), default='', index=True)
    resultado: Mapped[str] = mapped_column(String(30), default='')
    motivo: Mapped[str] = mapped_column(String(300), default='')
    revisao: Mapped[str] = mapped_column(String(30), default='')
    com_resposta: Mapped[bool] = mapped_column(Boolean, default=False)
    tempo_ms: Mapped[int] = mapped_column(Integer, default=0)
    conversa_ref: Mapped[str] = mapped_column(String(80), default='')


class AgenteLigado(Base):
    """Liga/desliga feito no painel. Sem linha, vale o padrão do .env (nucleos)."""
    __tablename__ = 'agentes_ia_ligados'
    chave: Mapped[str] = mapped_column(String(40), primary_key=True)
    ligado: Mapped[bool] = mapped_column(Boolean)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_por: Mapped[str] = mapped_column(String(200), default='')


# Acesso síncrono (o atendimento roda em thread). Mesmo arquivo do banco assíncrono.
_MOTOR = None


def _motor():
    global _MOTOR
    if _MOTOR is None:
        url = settings.DATABASE_URL.replace('sqlite+aiosqlite', 'sqlite')
        _MOTOR = create_engine(url, connect_args={'timeout': 30} if url.startswith('sqlite') else {})
        Base.metadata.create_all(_MOTOR, tables=[DecisaoAgente.__table__, AgenteLigado.__table__])
    return _MOTOR


def _gravar(linha):
    with Session(_motor()) as s:
        s.add(DecisaoAgente(**linha))
        s.commit()


def gravar_ligado(chave, ligado, por=''):
    with Session(_motor()) as s:
        linha = s.get(AgenteLigado, chave) or AgenteLigado(chave=chave)
        linha.ligado, linha.atualizado_por, linha.atualizado_em = bool(ligado), por, datetime.utcnow()
        s.add(linha)
        s.commit()


def esta_ligado(chave):
    """Liga/desliga do painel vence o padrão do .env. Se o banco falhar, vale o padrão."""
    try:
        with Session(_motor()) as s:
            linha = s.get(AgenteLigado, chave)
            if linha is not None:
                return bool(linha.ligado)
    except Exception as e:
        print('[hermes] nao consegui ler o liga/desliga de %s: %r' % (chave, e), flush=True)
    n = N.nucleo(chave)
    return N.ligado(chave) if n else True


# ---------------------------------------------------------------- agentes e catálogo
def _agentes():
    from . import carregar
    return carregar()


def catalogo():
    """Lista para o painel: uma linha por agente, com o que está ligado e se existe no disco."""
    agentes = _agentes()
    itens = []
    for chave in TODAS:
        n, ag = N.nucleo(chave), agentes.get(chave)
        itens.append({
            'chave': chave,
            'tipo': 'area' if n else 'apoio',
            'rotulo': n.rotulo if n else APOIO[chave],
            'robo': (n.robo if n else getattr(ag, 'nome', '')) or '',
            'socio': N.SOCIOS[n.socio]['tratamento'] if n else '',
            'ligado': esta_ligado(chave),
            'ligado_padrao': n.ligado_padrao if n else True,
            'no_disco': ag is not None,
        })
    return itens


# ---------------------------------------------------------------- roteamento
# Pistas de área na última fala do cliente. Só decide troca quando aponta UMA área só.
PISTAS = {
    N.MATERNIDADE: r'\b(gravid\w*|gestante|maternidade|salario maternidade|licenca maternidade|bebe|parto|amamenta\w*)\b',
    N.PREVIDENCIARIO: r'\b(inss|previdenc\w*|aposentadoria|auxilio doenca|bpc|loas|pericia|beneficio negado)\b',
    N.TRABALHISTA: r'\b(demitid\w*|demissao|rescis\w*|horas extras|carteira assinada|fgts|verbas|patrao|assedio|reclamacao trabalhista)\b',
    N.BANCARIO: r'\b(banco|busca e apreensao|apreenderam|financiad\w*|alienacao fiduciaria|execucao|emprestimo)\b',
    N.ALVARA: r'\b(alvara|autorizacao de viagem|viajar com (o |a )?(filho|filha|crianca|menor))\b',
    N.IMOBILIARIO: r'\b(imovel|quitacao|quitar|apartamento|caixa economica)\b',
}
_PISTAS = {k: re.compile(v) for k, v in PISTAS.items()}
# Troca de área no meio da conversa usa só pistas fortes: "demitida", "carta de demissão" ou "carteira assinada"
# aparecem na vida de quem é gestante ou tem benefício, e não mudam o agente (teste de conversa, 23/12).
PISTAS_FORTES = dict(PISTAS, **{N.TRABALHISTA: r'\b(horas extras|fgts|verbas|assedio|reclamacao trabalhista)\b'})
_PISTAS_FORTES = {k: re.compile(v) for k, v in PISTAS_FORTES.items()}


def pistas(texto, forte=False):
    t = G._sa(texto)
    tabela = _PISTAS_FORTES if forte else _PISTAS
    return {a for a, rx in tabela.items() if rx.search(t)}


def _ultima_fala_cliente(historico):
    for h in reversed(historico or []):
        if h.get('role') == 'user':
            return h.get('content') or ''
    return ''


def _rota(historico, interno):
    """-> (chave do agente, motivo da rota). Não fala com a rede; só decide."""
    if interno.get('e_cliente'):
        return 'clientes', 'cliente ja contratado'
    atual = (interno.get('area') or '').strip().lower()
    if atual in N.NUCLEOS:
        achadas = pistas(_ultima_fala_cliente(historico), forte=True)
        if len(achadas) == 1 and atual not in achadas:
            nova = next(iter(achadas))
            return nova, 'mudanca de assunto de %s para %s' % (atual, nova)
        return atual, 'area ja definida'
    return 'recepcao', 'sem area definida'


def _separar(contexto):
    """e_cliente sai do contexto (é só roteamento). conversa_ref FICA com o agente: o aviso de recesso
    e a checagem de repetição precisam saber de qual conversa se trata."""
    ctx = dict(contexto or {})
    interno = {'e_cliente': bool(ctx.pop('e_cliente', False)),
               'area': str(ctx.get('area') or '').strip().lower(),
               'conversa_ref': str(ctx.get('conversa_ref') or '')}
    return ctx, interno


# ---------------------------------------------------------------- revisão
PRECO = r'(honorari\w*|preco|precos|desconto|gratuit\w*|mensalidade|percentual|porcento|%|cobrar|cobramos|custa|custo|r\$)'
PROMESSA_OK = r'\b(nao (posso|consigo|podemos|vou) (garantir|prometer|afirmar)|sem (garantia|promessa))\b'
PROMESSA = r'\b(garant\w*|prometo|prometemos|com certeza|sem duvida|vai dar certo|ganhamos|ganha a causa|ganhar a causa|voce vai receber)\b'
RECUSA = r'\b(nao posso (ajudar|atender|responder|fornecer|auxiliar)|nao consigo (ajudar|atender|responder)|como (um|uma) (modelo|ia|inteligencia artificial)|as an ai)\b'
VAZAMENTO = r'(contexto interno|rascunho|</?(cliente|ficha|rascunho)>|ficha=|hermes|orquestrador|system prompt|prompt|fila de aprovacao|nucleo|claude|anthropic|modelo de linguagem)'
TEMA_JURIDICO = r'\b(prazo|direito|processo|justica|juiz|audiencia|acao|sentenca|recurso|acordo|indeniza\w*|pensao|pericia|decisao)\b'
_RX = {k: re.compile(v) for k, v in dict(PRECO=PRECO, PROMESSA_OK=PROMESSA_OK, PROMESSA=PROMESSA, RECUSA=RECUSA,
                                          VAZAMENTO=VAZAMENTO, TEMA=TEMA_JURIDICO).items()}


def _norma(t):
    return ' '.join(re.sub(r'[^a-z0-9 ]', ' ', G._sa(t)).split())


def revisar_texto(texto, historico, contexto):
    """Regras de código sobre a mensagem que sairia. Lista de motivos (vazia = passou)."""
    motivos = []
    t, s = texto.strip(), G._sa(texto)
    if G.sinais(t):
        motivos.append('guarda juridica')
    if _RX['PRECO'].search(s):
        motivos.append('fala de preco ou honorario')
    if _RX['PROMESSA'].search(_RX['PROMESSA_OK'].sub(' ', s)):
        motivos.append('promessa de resultado')
    t_pergunta = re.sub(r'\b(tudo (bem|bom)|como (voce|vc) esta|como vai)\?', '', t, flags=re.I)
    if t_pergunta.count('?') > 1:
        motivos.append('mais de uma pergunta')
    perguntas = [_norma(p) for p in re.findall(r'[^?]*\?', t_pergunta)]
    anteriores = [_norma(h.get('content', '')) for h in historico or [] if h.get('role') == 'assistant']
    for p in perguntas:
        if p and any(difflib.SequenceMatcher(None, p, a).ratio() >= 0.9 for a in anteriores if a):
            motivos.append('pergunta repetida')
            break
    linhas = [ln for ln in t.splitlines() if ln.strip()]
    if len(linhas) > 4 or len(t) > 700:
        motivos.append('tamanho acima do combinado')
    if _RX['RECUSA'].search(s):
        motivos.append('recusa ou resposta de robo')
    ja_ditos = G._sa(' '.join(str(h.get('content') or '') for h in historico or []))
    for m in _RX['VAZAMENTO'].finditer(s):
        if m.group(0) not in ja_ditos:          # palavra que a própria pessoa usou não é vazamento
            motivos.append('vazamento de contexto interno')
            break
    for chave, valor in (contexto or {}).items():
        if chave in ('conversa_ref', 'e_cliente'):
            continue
        v = G._sa(valor)
        # fato do próprio caso (o cliente disse, ou a equipe já mandou) não é vazamento de contexto interno
        if len(v) >= 12 and v in s and v not in ja_ditos:
            motivos.append('vazamento de contexto interno')
            break
    return motivos


_ABRE = set(G._sa('ola oi certo claro entendi entendo obrigada obrigado sim nao perfeito otimo prazer bom boa hoje agora antes '
                  'depois infelizmente tudo ok combinado parabens primeiro assim enquanto isso pronto anotado recebi '
                  'por favor desculpe calma beleza legal quando se para sobre entao tranquilo certinho').split())
_NOME = r'([A-ZÀ-Ý][a-zà-ÿ]+(?: [A-ZÀ-Ý][a-zà-ÿ]+)?)'
_VOC_VIRGULA = re.compile(r',\s+' + _NOME + r'(?=\s*(?:[.!?,:;]|$))', re.M)
_VOC_SAUDACAO = re.compile(r'\b(Oi|Olá|Obrigada|Obrigado|Prazer|Bom dia|Boa tarde|Boa noite) ' + _NOME + r'(?=\s*[.!?,:;])')
_VOC_INICIO = re.compile(r'^' + _NOME + r',\s+(\w)', re.M)


def _nomes_da_casa():
    """Nomes que o robô pode citar sem o cliente ter dito: as equipes e os próprios robôs."""
    robos = [a.nome for a in _agentes().values()]
    return ' '.join([N.equipe_da_area(a) for a in N.NUCLEOS] + [str(r) for r in robos])


def tirar_nome_estranho(texto, *conhecido):
    """Tira o nome com que o robô chama a pessoa quando esse nome não está em lugar nenhum da conversa.

    A IA roda pela conta de alguém do escritório e às vezes trata o cliente pelo nome dessa conta. Nome dito pelo
    cliente, vindo do cadastro ou do formulário, e nome da equipe continuam."""
    base = ' '.join(str(c or '') for c in conhecido)
    palavras = set(re.findall(r'\w+', G._sa(base)))
    proprios = [G._sa(p) for p in re.findall(r'\b[A-ZÀ-Ý]\w{2,}', base)]

    def estranho(nome):
        p = G._sa(nome).split()[0]
        return p not in palavras and p not in _ABRE and not any(q.startswith(p) for q in proprios)

    texto = _VOC_VIRGULA.sub(lambda m: '' if estranho(m.group(1)) else m.group(0), texto)
    texto = _VOC_SAUDACAO.sub(lambda m: m.group(1) if estranho(m.group(2)) else m.group(0), texto)
    return _VOC_INICIO.sub(lambda m: m.group(2).upper() if estranho(m.group(1)) else m.group(0), texto)


def _revisor_ia(texto):
    """-> (ok, motivo). Sem IA, reprova: na dúvida, segura."""
    from .. import claude_plano
    system = ('Você revisa mensagem que um robô de atendimento de escritório de advocacia vai mandar ao cliente. '
              'Responda só com JSON: {"ok": true ou false, "motivo": "frase curta"}. '
              'Reprove se afirma ou nega direito, fala de chance, valor, prazo legal, lei, decisão ou andamento, '
              'orienta o que fazer juridicamente ou sai do papel de atendimento. '
              'Aprove se só acolhe, pergunta uma coisa ou dá informação operacional. '
              'Os nomes da equipe (Dra. Elaine Ruman, Dr. Daniel Romano, o escritório) e o nome do robô são '
              'corretos: não reprove por citá-los.')
    try:
        r = claude_plano.perguntar_json('Mensagem:\n' + texto, system=system, model='haiku', origem='hermes-revisao',
                                        timeout=60)
    except Exception as e:
        return False, 'IA indisponivel (%s)' % type(e).__name__
    if not isinstance(r, dict) or 'ok' not in r:
        return False, 'IA sem resposta valida'
    return bool(r.get('ok')), str(r.get('motivo') or '')[:200]


def _textos_fixos():
    """Constantes TEXTO_* e ALERTA_* dos módulos dos agentes."""
    pacote = __name__.rsplit('.', 1)[0] + '.'
    return {v.strip() for nome, m in list(sys.modules.items()) if nome.startswith(pacote)
            for k, v in vars(m).items() if k.startswith(('TEXTO', 'ALERTA')) and isinstance(v, str)}


def _duvidosa(texto):
    """Vai para a revisão de IA: tema jurídico, ou qualquer frase fora do que é sabidamente operacional.
    Texto fixo do código (já revisado por gente) não precisa de IA."""
    texto = texto.replace(recesso.texto_aviso(), '').strip()
    if not texto or texto in _textos_fixos():
        return False
    return bool(_RX['TEMA'].search(G._sa(texto))) or not G.so_operacional(texto)


def _segurar(d, motivo, equipe):
    d = dict(d)
    d['segurar'] = list(d.get('segurar') or []) + [
        {'texto': d.get('enviar', ''), 'motivo': 'revisao: ' + motivo, 'tipo': 'revisao'}]
    d.update(enviar=TEXTO_ESPERA % equipe, resultado=HUMANO, pronto=True, urgente=d.get('urgente', False),
             proxima_acao='Uma pessoa da equipe revisa e responde')
    return d, 'segurado', motivo


REVISAO_LEVE = ('mais de uma pergunta', 'tamanho acima do combinado', 'pergunta repetida')


def _so_leve(motivos):
    """True se a reprovação é só de forma (uma pergunta, tamanho, repetição): dá para pedir outra redação."""
    return bool(motivos) and all(m in REVISAO_LEVE for m in motivos)


def revisar(d, historico, contexto, equipe):
    """-> (decisão liberada ou segurada, revisão, motivo). Sem envio: nada sai.

    Só 'resposta' (algo que não pode sair: guarda, outro advogado...) segura a mensagem. 'duvida' é o rascunho
    de resposta jurídica para a equipe: vai junto na decisão, mas o cliente continua recebendo a triagem."""
    texto = (d.get('enviar') or '').strip()
    seguros = [s for s in d.get('segurar') or [] if s.get('tipo') == 'resposta']
    if seguros:
        return _segurar(d, '; '.join(s.get('motivo', '') for s in seguros), equipe)
    if not texto:
        if d.get('resultado') == HUMANO:
            return d, 'sem_envio', ''
        return _segurar(d, 'resposta vazia', equipe)
    motivos = revisar_texto(texto, historico, contexto)
    if motivos:
        return _segurar(d, '; '.join(motivos), equipe)
    if _duvidosa(texto):
        ok, motivo = _revisor_ia(texto)
        if not ok:
            return _segurar(d, 'IA: ' + motivo, equipe)
        return d, 'liberado_ia', ''
    return d, 'liberado', ''


# ---------------------------------------------------------------- decisão pronta
def _humano(agente, motivo, historico, nome_cliente, area, equipe, enviar=''):
    return {
        'agente': agente, 'area': area, 'enviar': enviar, 'segurar': [], 'pergunta': _ultima_fala_cliente(historico),
        'ficha': {}, 'nome': nome_cliente, 'resumo': '', 'assunto': '', 'andamento': False, 'pronto': True,
        'resultado': HUMANO, 'motivo': motivo, 'urgente': False,
        'proxima_acao': 'Uma pessoa da equipe assume a conversa', 'formato_ok': True,
    }


def _finalizar(d, chave, rota, historico, contexto, registrar, inicio, conversa_ref, equipe):
    d['agente'] = chave
    d['area'] = chave if chave in N.NUCLEOS else (d.get('area') or '')
    d, revisao, motivo_rev = revisar(d, historico, contexto, equipe)
    if motivo_rev:
        d['motivo'] = ((d.get('motivo') or '') + ' | revisao: ' + motivo_rev).strip(' |')
    if registrar:
        try:
            _gravar({
                'agente': chave, 'area': d['area'], 'resultado': d['resultado'],
                'motivo': ('rota: %s. %s' % (rota, d.get('motivo') or ''))[:300], 'revisao': revisao,
                'com_resposta': bool(d.get('enviar')), 'tempo_ms': int((time.monotonic() - inicio) * 1000),
                'conversa_ref': str(conversa_ref or '')[:80],
            })
        except Exception as e:
            print('[hermes] decisao nao registrada: %r' % (e,), flush=True)
    return d


def responder(historico, pre_qualificado=False, dados_formulario=None, nome_cliente='', contexto=None, *,
              registrar=True, agente=None):
    """Decisão da mensagem (mesmas chaves de AgenteSetor.decidir). Não envia nada.

    contexto: dict interno (area, e_cliente, conversa_ref e notas). Nunca sai para o cliente.
    registrar=False e agente=<chave> são usados pelo simulador: não gravam nada e falam com um agente escolhido.
    """
    recesso.SIMULACAO.set(not registrar)
    inicio = time.monotonic()
    ctx, interno = _separar(contexto)
    agentes = _agentes()
    conversa_ref = interno.get('conversa_ref') or ''
    if agente:
        chave, rota = agente, 'simulacao: agente escolhido'
    else:
        chave, rota = _rota(historico, interno)

    def chamar(c):
        """Agente da vez. Erro vira decisão humana, nunca derruba o atendimento.

        Se a resposta só falhou por forma (mais de uma pergunta, tamanho, repetição), o agente escreve de novo
        UMA vez com o motivo no contexto interno. Se a nova também falhar, vale a primeira e a revisão segura."""
        if c not in agentes:
            return None
        try:
            d = agentes[c].responder(historico, pre_qualificado=pre_qualificado,
                                     dados_formulario=dados_formulario, nome_cliente=nome_cliente, contexto=ctx)
        except Exception as e:
            print('[hermes] erro no agente %s: %r' % (c, e), flush=True)
            return {'erro': type(e).__name__}
        motivos = revisar_texto((d.get('enviar') or '').strip(), historico, ctx) if d.get('enviar') else []
        if _so_leve(motivos) and d.get('resultado') != HUMANO:
            ctx2 = dict(ctx)
            ctx2['Correção obrigatória'] = ('a resposta anterior foi recusada na revisão (%s). Escreva de novo: no '
                                            'máximo 3 linhas, UMA pergunta só, sem repetir o que já foi perguntado.'
                                            % '; '.join(motivos))
            try:
                d2 = agentes[c].responder(historico, pre_qualificado=pre_qualificado,
                                          dados_formulario=dados_formulario, nome_cliente=nome_cliente, contexto=ctx2)
                if d2.get('enviar') and not revisar_texto(d2['enviar'].strip(), historico, ctx):
                    d2['motivo'] = (d2.get('motivo') or '') + ' (reescrita após revisão de forma)'
                    return d2
            except Exception as e:
                print('[hermes] reescrita falhou no agente %s: %r' % (c, e), flush=True)
        return d

    fala = _ultima_fala_cliente(historico)

    def fim(d, c):
        if d.get('enviar') and d['enviar'].strip() not in _textos_fixos():
            d = dict(d, enviar=tirar_nome_estranho(
                d['enviar'], nome_cliente, dados_formulario, ctx, N.equipe_da_area(c), _nomes_da_casa(),
                *[h.get('content') for h in historico or []]))
        # aviso de recesso vale para quem respondeu (recepção ou área), uma vez por conversa a cada 24 h.
        # Antes de revisar: o texto do aviso passa pela mesma revisão que o resto.
        if registrar:            # simulador (registrar=False) não grava aviso de recesso
            d = recesso.aplicar(d, recesso.chave_conversa(ctx, historico), fala)
        return _finalizar(d, c, rota, historico, ctx, registrar, inicio, conversa_ref, N.equipe_da_area(c))

    if not agente and chave == 'recepcao':
        if not esta_ligado('recepcao'):
            return fim(_humano('recepcao', 'recepcao desligada', historico, nome_cliente, '', N.equipe_da_area('recepcao')),
                       'recepcao')
        d = chamar('recepcao')
        if d is None or 'erro' in d:
            return fim(_humano('recepcao', 'agente da recepcao indisponivel', historico, nome_cliente, '',
                               N.equipe_da_area('recepcao')), 'recepcao')
        area = (d.get('area') or '').strip().lower()
        if area not in N.NUCLEOS:
            return fim(d, 'recepcao')
        chave, rota = area, 'recepcao identificou a area'

    equipe = N.equipe_da_area(chave)
    if not agente and not esta_ligado(chave):
        return fim(_humano(chave, 'area desligada no painel', historico, nome_cliente, chave, equipe), chave)
    if chave not in agentes:
        return fim(_humano(chave, 'agente ainda nao esta no ar', historico, nome_cliente, chave, equipe), chave)
    d = chamar(chave)
    if d is None or 'erro' in d:
        motivo = 'erro no agente (%s)' % d['erro'] if d else 'agente ainda nao esta no ar'
        return fim(_humano(chave, motivo, historico, nome_cliente, chave, equipe), chave)
    return fim(d, chave)


# ---------------------------------------------------------------- consulta do painel
def faixa_utc(de=None, ate=None):
    """Dias locais (BRT, inclusivos) em intervalo UTC sem fuso: (inicio, fim exclusivo)."""
    def meia_noite(dia):
        return datetime.combine(dia, hora(0), tzinfo=BRT).astimezone(timezone.utc).replace(tzinfo=None)
    ini = meia_noite(de) if de else None
    fim_ = meia_noite(ate + timedelta(days=1)) if ate else None
    return ini, fim_


def consulta_decisoes(agente='', area='', resultado='', revisao='', de=None, ate=None):
    """Statement do histórico (sem conversa: a tabela não tem texto de cliente)."""
    st = select(DecisaoAgente)
    if agente:
        st = st.where(DecisaoAgente.agente == agente)
    if area:
        st = st.where(DecisaoAgente.area == area)
    if resultado:
        st = st.where(DecisaoAgente.resultado == resultado)
    if revisao:
        st = st.where(DecisaoAgente.revisao == revisao)
    ini, fim_ = faixa_utc(de, ate)
    if ini:
        st = st.where(DecisaoAgente.criado_em >= ini)
    if fim_:
        st = st.where(DecisaoAgente.criado_em < fim_)
    return st.order_by(DecisaoAgente.criado_em.desc())


def contagem(filtros):
    """Statement COUNT com o mesmo filtro da lista (o número do painel abre exatamente essa lista)."""
    return select(func.count()).select_from(consulta_decisoes(**filtros).subquery())


NUMEROS_DO_DIA = (
    ('Chegaram', {}),
    ('Qualificados', {'resultado': QUALIFICADO}),
    ('Desqualificados', {'resultado': DESQUALIFICADO}),
    ('Para a equipe', {'resultado': HUMANO}),
    ('Segurados na revisão', {'revisao': 'segurado'}),
    ('Em triagem', {'resultado': EM_TRIAGEM}),
)


def dia_local(dia=None):
    return dia or datetime.now(BRT).date()


def serializa(linha):
    return {'id': linha.id, 'criado_em': linha.criado_em.isoformat() if linha.criado_em else None,
            'agente': linha.agente, 'area': linha.area, 'resultado': linha.resultado, 'motivo': linha.motivo,
            'revisao': linha.revisao, 'com_resposta': bool(linha.com_resposta), 'tempo_ms': linha.tempo_ms}

