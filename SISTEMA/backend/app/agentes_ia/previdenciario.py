# -*- coding: utf-8 -*-
"""Clara, atendimento previdenciário (área da Dra. Elaine): doença, negativa do INSS, aposentadoria, BPC, pensão
e perícia marcada.

Combinado (docs/ESCOPO.md, A2): pedir laudos e o motivo da negativa; quando chegarem, uma pessoa assume.
Gravidez ou parto não é deste agente: a ficha sai com assunto=maternidade e o orquestrador troca de agente.
"""
import re
from datetime import date

from .base import AgenteSetor, DESQUALIFICADO, EM_TRIAGEM, HUMANO, limpo, sim
from .. import nucleos as N
from ..whatsapp import guarda_juridica as G

MATERNIDADE = 'maternidade'
ASSUNTOS = ('doenca', 'negativa_inss', 'aposentadoria', 'bpc', 'pensao', 'pericia', MATERNIDADE, 'outro')
JANELA_URGENTE_DIAS = 7
_DATA = re.compile(r'(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?')
_GESTACAO = re.compile(r'\b(gravid|gestant|parto|matern)')
_ADIA_DOCS = re.compile(r'mando depois|mando amanha|amanha (eu )?mando|posso mandar|nao consigo mandar|sem o celular')
_OUTRO_ADVOGADO = re.compile(r'outr[oa]s? (advogad|escrit|profission|especialist)|procur\w* .{0,25}(advogad|escrit)')


def _sem_acento(v):
    return G._sa(limpo(v))


_PISTAS = (('aposent', 'aposentadoria'), ('bpc', 'bpc'), ('loas', 'bpc'), ('pensa', 'pensao'),
           ('pericia', 'pericia'), ('negad', 'negativa_inss'), ('negativ', 'negativa_inss'),
           ('indefer', 'negativa_inss'), ('doen', 'doenca'), ('afast', 'doenca'))


def assunto_da(ficha, historico):
    """Assunto do caso. Gravidez ou parto em qualquer fala do cliente manda para maternidade, mesmo que a ficha
    não tenha dito. Texto livre do campo cai na lista pelas palavras (ex.: 'pensão por morte' -> pensao);
    o que não bate vira 'outro'; vazio continua vazio."""
    txt = ' '.join(h.get('content') or '' for h in historico or [] if h.get('role') == 'user')
    if _GESTACAO.search(G._sa(txt)) or _GESTACAO.search(_sem_acento(ficha.get('assunto'))):
        return MATERNIDADE
    a = _sem_acento(ficha.get('assunto')).replace(' ', '_')
    if not a:
        return ''
    if a in ASSUNTOS:
        return a
    for pista, assunto in _PISTAS:
        if pista in a:
            return assunto
    return 'outro'


def _data(v, hoje):
    m = _DATA.search(limpo(v))
    if not m:
        return None
    dia, mes, ano = int(m.group(1)), int(m.group(2)), m.group(3)
    if ano is None:
        ano = hoje.year
    else:
        ano = int(ano) + (2000 if len(ano) == 2 else 0)
    try:
        return date(ano, mes, dia)
    except ValueError:
        return None


def pericia(ficha, hoje):
    """-> (tem_pericia, urgente, motivo). Perícia marcada sem data conta como urgente: alguém confirma a data.
    Data entre hoje e JANELA_URGENTE_DIAS dias (inclusive) é urgente. Data que já passou não é urgente, mas
    alguém confere o resultado."""
    marcada = sim(ficha.get('pericia_marcada'))
    data = _data(ficha.get('pericia_data'), hoje)
    if data is None:
        if marcada is True:
            return True, True, 'perícia marcada, data não informada: confirmar a data'
        return False, False, ''
    dias = (data - hoje).days
    if dias < 0:
        return True, False, 'perícia em %s já passou: confirmar o resultado' % data.strftime('%d/%m/%Y')
    urgente = dias <= JANELA_URGENTE_DIAS
    return True, urgente, 'perícia em %s' % data.strftime('%d/%m/%Y')


def _r(resultado, motivo, urgente, proxima_acao):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima_acao}


def _regras(ficha, historico, hoje):
    assunto = assunto_da(ficha, historico)
    if assunto == MATERNIDADE:
        return _r(EM_TRIAGEM, 'gravidez ou parto: caso do agente de salário-maternidade', False,
                  'Orquestrador troca para o agente de salário-maternidade')
    # Só 'sim' desqualifica. Sem resposta (None) segue a conversa.
    if sim(ficha.get('tem_advogado')) is True:
        return _r(DESQUALIFICADO, 'já tem advogado cuidando do caso', False,
                  'Registrar no CRM; nenhuma mensagem jurídica')
    tem_pericia, urgente, motivo_pericia = pericia(ficha, hoje)
    if tem_pericia:
        return _r(HUMANO, motivo_pericia, urgente, 'Uma pessoa da equipe confirma a perícia e os documentos')
    if assunto in ('aposentadoria', 'bpc', 'pensao'):
        return _r(HUMANO, 'aposentadoria, BPC ou pensão: triagem curta feita, passa para uma pessoa', False,
                  'Uma pessoa da equipe assume a conversa')
    doente = sim(ficha.get('doenca')) is True or sim(ficha.get('negativa_inss')) is True
    if assunto in ('doenca', 'negativa_inss') or doente:
        if sim(ficha.get('documentos_medicos')) is True:
            return _r(HUMANO, 'laudos e atestados chegaram: pessoa assume', False,
                      'Uma pessoa da equipe analisa os documentos')
        if _ADIA_DOCS.search(_sem_acento(' '.join(h.get('content') or '' for h in historico or []
                                                  if h.get('role') == 'user'))):
            # a pessoa já disse que manda os papéis depois: não insiste, uma pessoa cobra
            return _r(HUMANO, 'cliente vai mandar laudos e carta do INSS depois: pessoa assume e confirma o envio',
                      False, 'Uma pessoa da equipe assume e combina o envio dos documentos')
        return _r(EM_TRIAGEM, 'falta laudo médico e o motivo da negativa do INSS', False,
                  'Pedir laudos, atestados e a carta de negativa do INSS')
    return _r(EM_TRIAGEM, 'ainda não se sabe se é doença ou negativa do INSS', False,
              'Entender o caso antes de pedir documentos')


class Agente(AgenteSetor):
    chave = N.PREVIDENCIARIO
    nome = N.NUCLEOS[N.PREVIDENCIARIO].robo
    campos = {
        'assunto': 'um de: doenca, negativa_inss, aposentadoria, bpc, pensao, pericia, maternidade, outro. '
                   'Só o que a pessoa disse.',
        'tem_advogado': 'sim ou nao: já tem advogado cuidando deste benefício? Vazio se não disse.',
        'doenca': 'sim ou nao: está doente ou afastado por causa de saúde?',
        'negativa_inss': 'sim ou nao: o INSS negou o pedido?',
        'motivo_negativa': 'o motivo que o INSS deu, nas palavras da carta ou da pessoa. Vazio se não souber.',
        'documentos_medicos': 'sim se já mandou laudos e atestados; nao se ainda não mandou',
        'pericia_marcada': 'sim ou nao: tem perícia marcada no INSS?',
        'pericia_data': 'data da perícia em DD/MM/AAAA, se a pessoa souber. Vazio se não souber.',
    }
    roteiro = """\
PERSONA: você é a Clara. Atendente calma e gentil, que entende de INSS e sabe que quem está doente ou com um
"não" do INSS precisa de acolhimento antes de qualquer pergunta. Fala devagar e com respeito, sem pressa.

ABERTURA (só na primeira mensagem): "Oi, tudo bem? Aqui é a Clara, do escritório. Pode me contar: você já deu
entrada no INSS ou está pensando em pedir?" Uma pergunta só.

CONDUÇÃO (uma pergunta por vez, puxando o que a pessoa acabou de contar; nunca interrogatório):
1. Acolha o que ela disse antes de perguntar. Se contou algo que dói, reconheça isso em uma frase.
2. Descubra o assunto: doença que afasta do trabalho, benefício negado pelo INSS, aposentadoria, BPC (LOAS),
   pensão por morte ou perícia marcada.
3. Doença ou negativa: peça os laudos e atestados médicos e a carta do INSS com o motivo da negativa (ou o número
   do protocolo). Diga que pode mandar foto por aqui, quando tiver.
4. Pergunte se já tem advogado cuidando disso. Pergunte se tem perícia marcada e, se tiver, a data.
5. Aposentadoria, BPC ou pensão: faça só a triagem curta (qual benefício, se já deu entrada, se foi negado) e
   avise que uma pessoa da equipe assume a conversa daqui para frente.
6. Perícia marcada: pergunte a data e diga que a equipe olha isso com prioridade. Não prometa resultado.
7. Se a pessoa disser que sente dor forte ou está passando mal agora, oriente a procurar um pronto-socorro ou
   ligar 192 antes de tudo.
8. Gravidez ou parto não é o seu assunto. Diga com naturalidade que vai passar para a colega que cuida de salário-
   maternidade, sem fazer perguntas sobre a gravidez.

QUEM DECIDE: a equipe. Você não diz se a pessoa tem direito, não fala de valor de benefício, nem de prazo de
análise do INSS, nem de chance. Nunca manda a pessoa procurar outro advogado: quem cuida disso é o escritório."""
    documentos = ('laudos e atestados médicos', 'carta do INSS com o motivo da negativa (ou o número do protocolo)',
                  'documento com foto e CPF', 'carteira de trabalho ou CNIS, se tiver')

    exige_nome = True

    def regras(self, ficha, historico):
        return _regras(ficha, historico, date.today())

    def decidir(self, resultado, historico, nome_cliente=''):
        r = super().decidir(resultado, historico, nome_cliente)
        r['assunto'] = assunto_da(r['ficha'], historico)
        if r['assunto'] == MATERNIDADE:
            r['enviar'] = ''   # quem responde agora é o agente de salário-maternidade
        if _OUTRO_ADVOGADO.search(G._sa(r['enviar'])):
            # o prompt já proíbe; esta trava garante que nunca sai
            r['segurar'].append({'texto': r['enviar'], 'motivo': 'manda procurar outro advogado', 'tipo': 'resposta'})
            r['enviar'] = 'Essa parte quem te responde é %s, por aqui mesmo.' % self.equipe
        return r

    def briefing(self, ficha, historico):
        """Nota interna curta para quem vai assumir: resultado, urgência e o que falta confirmar."""
        hoje = date.today()
        r = self.regras(ficha, historico)
        _, urgente, _ = pericia(ficha, hoje)
        assunto = assunto_da(ficha, historico)
        doente = sim(ficha.get('doenca')) is True or sim(ficha.get('negativa_inss')) is True
        falta = []
        if sim(ficha.get('tem_advogado')) is None:
            falta.append('já tem advogado?')
        if not assunto:
            falta.append('assunto do caso')
        if not doente and sim(ficha.get('doenca')) is None and sim(ficha.get('negativa_inss')) is None:
            falta.append('doença ou negativa do INSS')
        if sim(ficha.get('negativa_inss')) is True and not limpo(ficha.get('motivo_negativa')):
            falta.append('motivo que o INSS deu')
        if doente and sim(ficha.get('documentos_medicos')) is not True:
            falta.append('laudos e atestados')
        if sim(ficha.get('pericia_marcada')) is True and _data(ficha.get('pericia_data'), hoje) is None:
            falta.append('data da perícia')
        linhas = []
        if urgente:
            linhas.append('URGENTE: perícia nos próximos dias. Confirmar hoje.')
        linhas += [
            'BRIEFING PREVIDENCIÁRIO, %s' % (ficha.get('nome') or 'sem nome'),
            'Assunto: %s' % (assunto or 'não informado'),
            'Situação: %s (%s).' % (r['resultado'], r['motivo']),
            'Próximo passo: %s.' % r['proxima_acao'],
            'Falta confirmar: %s' % ('; '.join(falta) if falta else 'nada essencial'),
        ]
        return '\n'.join(linhas)


AGENTE = Agente()
