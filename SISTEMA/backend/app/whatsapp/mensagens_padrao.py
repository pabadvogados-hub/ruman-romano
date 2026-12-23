# -*- coding: utf-8 -*-
"""Respostas padrão e modelos de mensagem do atendimento por WhatsApp. Texto fixo, zero token.

Tudo aqui é OPERACIONAL (sem conteúdo jurídico), por isso pode sair sem aprovação:
horário, endereço, como funciona o atendimento, pedido e recebimento de documentos,
confirmação e lembrete de consulta, lembrete de audiência/perícia com orientações práticas.
Qualquer texto que diga se a pessoa tem direito, quanto recebe, qual a chance ou o que a
Justiça decidiu NÃO mora aqui: vai para a fila de aprovação (aprovacao.py).

Nomes vêm do .env e de juridico/equipe.json; nada de nome de pessoa fixo no código.
Linguagem: simples, respeitosa, frases curtas (público com muita gente idosa e da roça).
"""
import os
from datetime import date, datetime

from . import areas as A
from .. import nucleos as N

SEMANA = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']


def escritorio() -> str:
    return (os.getenv('ESCRITORIO_NOME') or 'Ruman & Romano Advogados').strip()


def nome_advogada(area=None) -> str:
    """Como o texto cita quem responde pela área, COM artigo: 'a Dra. Elaine', 'o Dr. Daniel'.
    Sem área conhecida: 'a equipe'. Quem responde é o sócio da área (app/nucleos.py), nunca uma pessoa fixa."""
    if not area or not N.nucleo(area):
        return 'a equipe'
    s = N.SOCIOS[N.socio_da_area(area)]['tratamento']
    return ('o ' if s.startswith('Dr.') else 'a ') + s


def _cap(s) -> str:
    return s[:1].upper() + s[1:]


def cidade() -> str:
    c = (os.getenv('ESCRITORIO_CIDADE') or '').strip()
    uf = (os.getenv('ESCRITORIO_UF') or '').strip()
    if not c or c.lower() == 'cidade':
        return 'São Paulo/SP'
    return '%s/%s' % (c, uf) if uf else c


def horario() -> str:
    return (os.getenv('ATENDIMENTO_HORARIO') or 'de segunda a sexta, das 9h às 18h').strip()


def endereco() -> str:
    return (os.getenv('ESCRITORIO_ENDERECO') or '').strip()


def primeiro_nome(nome) -> str:
    partes = [p for p in str(nome or '').split() if len(p) > 1 and '@' not in p]
    return partes[0].capitalize() if partes else ''


def _ola(nome):
    n = primeiro_nome(nome)
    return ('Olá, %s.' % n) if n else 'Olá.'


# ------------------------------------------------------------------ respostas padrão
def respostas_padrao() -> dict:
    """Atalhos do chat (a tela pode listar e o robô conhece). Chave -> texto."""
    adv = nome_advogada()
    end = endereco()
    return {
        'horario': 'O escritório atende %s. Pelo WhatsApp você pode mandar mensagem a qualquer hora, '
                   'e a gente responde assim que possível.' % horario(),
        'endereco': ('O escritório fica em %s: %s. Se preferir, a consulta também pode ser online, '
                     'por chamada de vídeo.' % (cidade(), end)) if end else
                    ('O escritório fica em %s. Se preferir, a consulta também pode ser online, por chamada de vídeo. '
                     'Antes da consulta a gente confirma o endereço certinho com você.' % cidade()),
        'como_funciona': 'Funciona assim: primeiro eu entendo a sua situação e anoto tudo. Depois %s '
                         'analisa com cuidado e te dá o retorno. Se for o caso, a gente marca uma consulta e '
                         'combina os documentos. Tudo pode ser resolvido por aqui, sem pressa.' % adv,
        'valores': 'Valores e forma de pagamento quem explica é %s, na conversa com você, '
                   'depois de entender o seu caso. Fique tranquilo, nada é cobrado sem você saber antes.' % adv,
        'documento_recebido': 'Recebi, obrigado. Vou deixar guardado no seu atendimento e %s confere. '
                              'Se faltar alguma coisa, eu te aviso por aqui.' % adv,
        'audio_ok': 'Pode mandar áudio sim, eu escuto e anoto tudo.',
        'fora_do_horario': 'Recebi a sua mensagem. Agora estamos fora do horário (%s), mas amanhã cedo a '
                           'gente continua. Pode ir me contando, eu anoto tudo.' % horario(),
        'andamento_pedido': 'Já pedi para %s conferir como está o seu processo. A equipe confirma e te responde '
                            'por aqui, com calma.' % adv,
        'duvida_juridica': 'Essa é uma pergunta importante e quem responde é %s, com segurança. '
                           'Já deixei a sua dúvida com a equipe, e ela te responde por aqui.' % adv,
        'encaminhado': 'Obrigado por me contar tudo. Já passei a sua história para %s. A equipe analisa '
                       'com cuidado e te dá o retorno por aqui.' % adv,
        'agradecimento': 'Por nada. Qualquer coisa, é só chamar por aqui.',
    }


def pedido_documentos(area, nome=None) -> str:
    """Checklist ENXUTO por área para o cliente."""
    abre = ('%s, para %s' % (primeiro_nome(nome), nome_advogada())) if primeiro_nome(nome) else \
        'Para %s' % nome_advogada()
    return ('%s olhar o seu caso direitinho, preciso de alguns documentos. Pode mandar foto aqui mesmo, '
            'um de cada vez, sem pressa:\n\n%s\n\nSe não tiver algum, me avise que a gente vê outro jeito.'
            % (abre, A.texto_documentos(area)))


# ------------------------------------------------------------------ consulta agendada
def _data_br(iso):
    d = datetime.strptime(iso, '%Y-%m-%d').date()
    return d.strftime('%d/%m/%Y'), SEMANA[d.weekday()]


def _onde(modalidade, local):
    mod = (modalidade or 'presencial').lower()
    if mod == 'online':
        return ('Será por chamada de vídeo. O link: %s' % local) if local else \
            'Será por chamada de vídeo. O link eu mando aqui antes do horário.'
    if mod == 'telefone':
        return 'Será por ligação. %s liga para este número no horário marcado.' % _cap(nome_advogada())
    if local:
        return 'Local: %s' % local
    end = endereco()
    return ('Local: %s (%s)' % (end, cidade())) if end else \
        'Local: escritório em %s. Confirmo o endereço com você antes.' % cidade()


def consulta_agendada(nome, data_iso, hora='', modalidade='presencial', local='') -> str:
    """Confirmação enviada quando a consulta é marcada."""
    dia, sem = _data_br(data_iso)
    linhas = ['%s Aqui é do %s.' % (_ola(nome), escritorio()), '',
              'A sua consulta com %s está marcada:' % nome_advogada(), '',
              'Data: %s (%s)' % (dia, sem)]
    if hora:
        linhas.append('Horário: %s' % hora)
    linhas.append(_onde(modalidade, local))
    linhas += ['', 'Se puder, traga ou mande antes: documento com foto e os papéis que tiver sobre o assunto.',
               'Se precisar remarcar, é só avisar por aqui.']
    return '\n'.join(linhas)


def lembrete_consulta(marco, nome, data_iso, hora='', modalidade='presencial', local='') -> str:
    """marco: 'vespera' | 'dia'."""
    dia, sem = _data_br(data_iso)
    abertura = 'Passando para lembrar: a sua consulta com %s é amanhã.' % nome_advogada() if marco == 'vespera' \
        else 'Hoje é o dia da sua consulta com %s.' % nome_advogada()
    linhas = ['%s Aqui é do %s.' % (_ola(nome), escritorio()), '', abertura, '',
              'Data: %s (%s)' % (dia, sem)]
    if hora:
        linhas.append('Horário: %s' % hora)
    linhas.append(_onde(modalidade, local))
    linhas += ['', 'Se não puder ir, me avise por aqui que a gente remarca.']
    return '\n'.join(linhas)


# ------------------------------------------------------------------ audiência e perícia
ORIENTACOES = {
    # (tipo, area) -> lista; area None = qualquer
    ('pericia', A.PREVIDENCIARIO): [
        'Leve documento com foto (RG ou CNH).',
        'Leve TODOS os laudos, exames, receitas e atestados que tiver, os mais novos e os antigos.',
        'Se toma remédio, leve as caixas ou a receita.',
        'Conte ao perito com calma e com sinceridade o que você sente e o que não consegue mais fazer no dia a dia.',
        'Chegue com 30 minutos de antecedência.',
    ],
    ('pericia', None): [
        'Leve documento com foto (RG ou CNH).',
        'Leve laudos, exames, receitas e atestados que tiver.',
        'Chegue com 30 minutos de antecedência.',
    ],
    ('audiencia', A.TRABALHISTA): [
        'Leve documento com foto (RG ou CNH) e a carteira de trabalho.',
        'Testemunha só vai se %s tiver combinado com você antes.',
        'Chegue com 40 minutos de antecedência.',
        'Use roupa discreta.',
        'Não converse sobre o processo com ninguém da empresa no dia.',
    ],
    ('audiencia', A.PREVIDENCIARIO): [
        'Leve documento com foto (RG ou CNH) e os papéis que comprovam o seu trabalho ou a sua situação.',
        'Testemunha só vai se %s tiver combinado com você antes.',
        'Chegue com 40 minutos de antecedência.',
        'Use roupa discreta.',
    ],
    ('audiencia', None): [
        'Leve documento com foto (RG ou CNH).',
        'Chegue com 40 minutos de antecedência.',
        'Use roupa discreta.',
    ],
}
ORIENTACOES_ONLINE = [
    'A audiência é por vídeo: entre no link uns 15 minutos antes, em lugar calmo e com o celular carregado.',
    'Tenha o documento com foto em mãos para mostrar na câmera.',
]


def orientacoes(tipo, area=None, online=False):
    base = ORIENTACOES.get((tipo, area)) or ORIENTACOES.get((tipo, None)) or ORIENTACOES[('audiencia', None)]
    itens = [o % nome_advogada(area) if '%s' in o else o for o in base]
    if online and tipo == 'audiencia':
        itens = [i for i in itens if 'antecedência' not in i and 'roupa' not in i] + ORIENTACOES_ONLINE
    return itens


def lembrete_audiencia(marco, tipo, nome, data_iso, hora='', local='', processo='', outra_parte='',
                       area=None, online=False) -> str:
    """marco: 'semana' | 'vespera' | 'dia'; tipo: 'audiencia' | 'pericia'.
    NÃO inventa endereço: sem local cadastrado, diz que vai confirmar."""
    dia, sem = _data_br(data_iso)
    rotulo = 'perícia' if tipo == 'pericia' else 'audiência'
    if marco == 'semana':
        abertura = 'Passando para lembrar que falta uma semana para a sua %s.' % rotulo
    elif marco == 'vespera':
        abertura = 'Está chegando: a sua %s é amanhã.' % rotulo
    else:
        abertura = 'Hoje é o dia da sua %s.' % rotulo
    linhas = ['%s Aqui é do %s.' % (_ola(nome), escritorio()), '', abertura, '']
    if outra_parte:
        linhas.append('Outra parte: %s' % outra_parte)
    if processo:
        linhas.append('Processo: %s' % processo)
    linhas.append('Data: %s (%s)' % (dia, sem))
    if hora:
        linhas.append('Horário: %s' % hora)
    if local:
        linhas.append(('Link: %s' if online else 'Local: %s') % local)
    else:
        linhas.append('Vamos confirmar o %s com você antes da data.' % ('link' if online else 'local'))
    linhas += ['', 'Orientações importantes:'] + orientacoes(tipo, area, online)
    linhas += ['', 'Qualquer dúvida, é só chamar por aqui. %s acompanha você.' % _cap(nome_advogada())]
    return '\n'.join(linhas)


def hoje_iso():
    return date.today().isoformat()
