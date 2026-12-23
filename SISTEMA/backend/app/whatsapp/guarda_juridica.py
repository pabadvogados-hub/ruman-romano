# -*- coding: utf-8 -*-
"""Guarda jurídica: nada de conteúdo jurídico sai para o cliente sem a advogada aprovar.

Regra do contrato (item f): o robô faz triagem, respostas padrão, pedido e recebimento de
documentos, andamento, lembretes e consulta agendada, mas "o envio de qualquer conteúdo
jurídico fica condicionado à aprovação prévia da advogada".

Duas travas, de propósito independentes:
  1. o PROMPT manda o modelo separar o que é operacional (vai) do que é jurídico (vira
     rascunho em <rascunho_dra>);
  2. ESTE filtro, determinístico, lê o texto que iria para o cliente. Se encontrar sinal de
     conteúdo jurídico (direito, chance, valor, prazo legal, lei, artigo, orientação do que
     fazer), o texto NÃO sai: vai para a fila de aprovação e o cliente recebe uma frase
     neutra de espera.

Na dúvida, segura. Um falso positivo custa um clique da advogada; um falso negativo é
parecer jurídico mandado por robô.
"""
import re
import unicodedata


def _sa(s) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', str(s or '').lower())
                   if unicodedata.category(c) != 'Mn')


# Cada item: (motivo legível, regex sobre o texto minúsculo e sem acento)
SINAIS = [
    ('afirma ou nega direito', r'\b(voce|vc|ela|ele|seu filho|sua filha|a senhora|o senhor)\s+(tem|teria|nao tem|possui|tera)\s+direito'),
    ('afirma ou nega direito', r'\b(tem|teria|tera|ha|existe)\s+direito\s+(a|ao|de|as|aos)\b'),
    ('afirma ou nega direito', r'\b(faz|fara|faria)\s+jus\b'),
    ('avalia chance ou resultado', r'\b(chance|chances|probabilidade|garant\w*|certeza)\b.{0,40}\b(ganh|ganhar|exito|sucesso|aprova|conseguir|receber)'),
    ('avalia chance ou resultado', r'\b(vai|vamos|voce vai|vc vai)\s+(ganhar|conseguir)\b'),
    ('avalia chance ou resultado', r'\b(vai|pode|poderia|deve|deveria|consegue)\s+receber\s+(o |a |os |as |uma |um )?(beneficio|pensao|indenizacao|valor|direitos|aposentadoria|bpc|auxilio|verbas|atrasados|fgts|multa)'),
    ('avalia chance ou resultado', r'\b(caso|processo|acao)\s+(e|eh|esta|parece)\s+(forte|fraco|bom|ganho|perdido|facil|dificil)'),
    ('cita valor', r'r\$\s*\d'),
    ('cita valor', r'\b\d+\s*(salarios? minimos?|mil reais|reais)\b'),
    ('cita valor', r'\b(valor da (causa|acao|indenizacao|pensao)|quanto (vai|voce vai) receber)\b'),
    ('cita lei, artigo ou jurisprudencia', r'\b(art\.?\s*\d|artigos?\b|lei n|lei \d|sumula|jurisprudencia|codigo civil|clt preve|cpc\b|stf\b|stj\b|tst\b|tnu\b|decreto)'),
    ('cita prazo legal', r'\b(prescri\w*|decadencia|decai|prazo (legal|prescricional|de \d+ (anos|dias|meses)))\b'),
    ('cita prazo legal', r'\b(\d+|dois|cinco|tres)\s+anos?\s+(para|pra)\s+(entrar|cobrar|pedir|processar)'),
    ('cita prazo legal', r'\bprazo\b.{0,60}\b(\d+|dois|cinco|tres|um)\s+(anos?|dias|meses)\b'),
    ('orienta o que fazer juridicamente', r'\b(voce deve|vc deve|o ideal e|recomendo|aconselho|o certo e|melhor (voce|vc|a senhora|o senhor))\b.{0,60}\b(pedir|entrar|assinar|sair|parar|recorrer|aceitar|recusar|processar|requerer|desistir|acordo|demissao)'),
    ('orienta o que fazer juridicamente', r'\b(peca demissao|pedir demissao|nao assine|nao assina|pare de pagar|nao pague|recorra|entre com recurso)\b'),
    ('interpreta decisao ou andamento', r'\b(o juiz|a juiza|a sentenca|a decisao|o acordao|o despacho)\s+(decidiu|determinou|negou|deu|julgou|mandou|significa|quer dizer)'),
    ('interpreta decisao ou andamento', r'\b(procedente|improcedente|deferid\w*|indeferid\w*|transitou|transito em julgado)\b'),
    ('responde se cabe acao', r'\b(cabe|caberia|da pra|da para|e possivel|pode|podemos|vamos)\s+(entrar com\s+|pedir\s+|fazer\s+)?(uma\s+|um\s+|o\s+|a\s+)?(acao|processo|processar|pedir na justica|revisao|recurso)\b'),
    ('fala de honorarios', r'\bhonorari\w*\b'),
    # Linguagem comum, sem termo jurídico (achado da revisão independente de 23/12/2026)
    ('avalia chance ou resultado', r'\b(voce|vc|a gente|nos)\s+(ganha|ganham|ganhamos|costuma ganhar|vence)\b'),
    ('avalia chance ou resultado', r'\b(certeza que|praticamente certo|certo que|vai dar certo|vai sair|vamos reverter|vamos conseguir|causa ganha)\b'),
    ('avalia chance ou resultado', r'\b(chances?|probabilidade)\b'),
    ('avalia chance ou resultado', r'\b(caso|processo|acao|situacao)\s+(e|eh|esta|parece)\s+(\w+\s+)?(forte|fraco|bom|boa|ganh[oa]|perdid[oa]|facil|dificil)\b'),
    ('avalia chance ou resultado', r'\b(voce|vc|a senhora|o senhor)\s+(vai|ira)\s+receber\b(?! (uma |a |o |um )?(mensagem|ligacao|link|contato|retorno|resposta|aviso|contrato|documento))'),
    ('avalia chance ou resultado', r'\b(empresa|banco|inss|patrao|empregador)\s+(\w+\s+)?(vai|tera|tem)\s+(ter\s+)?(que|de)?\s*(pagar|devolver|liberar)'),
    ('avalia chance ou resultado', r'\bvoce consegue (o |a |um |uma )?(beneficio|auxilio|aposentadoria|pensao|indenizacao|salario)'),
    ('tranquiliza sobre o resultado', r'\b(pode (ficar )?(tranquil\w*|sossegad\w*|confiar|contar com)|fi(ca|que) (tranquil|sossegad)\w*|(nao|sem) (precisa )?se preocup\w*|ja (esta|ta) resolvid\w*|(e|isso e) garantia)\b'),
    ('tranquiliza sobre o resultado', r'\bnome\b.{0,20}\bnao vai\b'),
    ('qualifica a conduta', r'\b(ilegal|ilegais|ilicit\w*|irregular\w*|abusiv\w*|abuso|injust[oa]s?|indevid\w*)\b'),
    ('qualifica a conduta', r'\b(nao pode|nao podia|nao poderia|tinha que|era obrigad[oa] a|esta errad[oa])\s+(ter\s+)?(fazer|feito|tirar|tirado|tomar|tomado|cobrar|cobrado|descontar|descontado|demitir|demitido|negar|negado|pagar|pago|mandar|mandado)\b'),
    ('afirma ou nega direito', r'\b(direito (seu|dela|dele)|seus? direitos?|(e|sao|eh) devid[oa]s?|certo era ter)\b'),
    ('responde se cabe acao', r'\b(processar|sem advogado)\b'),
    ('cita valor', r'\b(\d+|um|uma|dois|duas|tres|quatro|cinco|seis|sete|oito|nove|dez|quinze|vinte|trinta|quarenta|cinquenta|cem|cento|quinhentos|\w+centos)\s+(por cento|mil|reais|salarios?)\b'),
    ('fala de preco', r'\b(gratuit\w*|sem custo|nao (custa|paga)|(paga|pagar|pagamento) (so|somente|apenas) (no final|se ganhar)|de entrada|parcelad[oa]|se perder|por cento|percentual|preco|cobramos|a gente cobra)\b'),
    ('cita prazo legal', r'\baudiencia\b.{0,30}\bem\s+(\d+|\w+)\s+dias\b'),
]
_COMPILADOS = [(m, re.compile(p)) for m, p in SINAIS]

# Frases que são operacionais mesmo contendo palavra sensível (o robô PODE dizer isso).
PERMITIDAS = [
    re.compile(p) for p in (
        r'a dra\.?\s+\w*\s*(vai|ira)\s+(analisar|avaliar|conferir|confirmar|explicar|responder|olhar)',
        r'quem (analisa|avalia|decide|confirma)\s+(e|eh)\s+a\s+dra',
        r'nao (posso|consigo) (dizer|afirmar|garantir|prometer)',
        r'(sem|nao (da|ha como)) (prometer|garantir)',
        r'(pode )?fi(car|ca|que) tranquil\w* que (a gente|a equipe|vou|vamos|nos) (vai |vamos )?(olhar|conferir|ler|responder|anotar)',
    )
]


# Em PERGUNTA de triagem ("o pedido foi indeferido?", "tem prazo de audiência?") estes
# sinais não contam: perguntar não é dar parecer. Afirmar direito, valor ou chance conta sempre.
SO_EM_AFIRMACAO = {'interpreta decisao ou andamento', 'cita prazo legal', 'responde se cabe acao', 'qualifica a conduta'}
_FRASES = re.compile(r'[^.!?\n]+[.!?]?')


def sinais(texto):
    """Lista de motivos encontrados no texto (vazia = operacional)."""
    t = ' '.join(_sa(texto).replace('\n', ' \n ').split(' '))
    if not t.strip():
        return []
    # tira as frases permitidas antes de procurar sinal (ex.: "não posso garantir resultado")
    for p in PERMITIDAS:
        t = p.sub(' ', t)
    # ponto que não termina frase: "art. 20", "Dra. Fulana", "R$ 1.500,00", "n. 8.213"
    t = re.sub(r'\b(art|arts|dra|dr|sra|sr|n|no|nº)\.', r'\1', t)
    t = re.sub(r'(\d)\.(\d)', r'\1\2', t)
    achados = []
    for frase in _FRASES.findall(t):
        f = ' '.join(frase.split())
        if not f:
            continue
        pergunta = f.endswith('?')
        for motivo, rx in _COMPILADOS:
            if pergunta and motivo in SO_EM_AFIRMACAO:
                continue
            if rx.search(f) and motivo not in achados:
                achados.append(motivo)
    return achados


# O que o robô pode dizer sem ninguém reler: pergunta, cumprimento, acolhimento, pedido de documento e
# encaminhamento. Tudo que não couber aqui passa pela revisão de IA antes de sair (lista do que PODE, não do que
# não pode: frase nova e desconhecida cai na revisão).
_OPERACIONAL = re.compile(
    r'^(\W*)(que (bom|alegria|noticia boa)|parabens|quando puder|antes de seguir|escreva|essa (parte|duvida)|fico feliz|oi|ola|bom dia|boa tarde|boa noite|tudo bem|prazer|obrigad[oa]|agradeco|entendi|entendo|certo|combinado|'
    r'perfeito|otimo|claro|tudo certo|anotei|anotado|recebi|recebemos|registrei|sinto muito|lamento|imagino|'
    r'sou (a|o) \w+|aqui e|meu nome e|eu sou|(ja )?(vou|estou|deixei|passei|encaminhei|avisei)|a equipe|o escritorio esta em recesso|'
    r'uma pessoa|alguem da equipe|quem (responde|analisa|avalia|cuida|confere)|a dra|o dr|'
    r'(voce )?(pode|consegue|poderia) (me )?(mandar|enviar|contar|falar|dizer|informar|escrever)|'
    r'me (manda|mande|envia|envie|conta|conte|fala|fale|diz|diga|informa|informe)|(manda|mande|envie|envia)|'
    r'para (eu|a equipe|a gente|seguir|comecar|continuar)|preciso|falta|se (preferir|puder|quiser|conseguir))\b')


def so_operacional(texto) -> bool:
    """True se toda frase é pergunta ou começa como fala operacional conhecida, sem sinal jurídico."""
    t = re.sub(r'\b(art|dra|dr|sra|sr|n|no)\.', r'\1', _sa(texto))
    frases = [' '.join(f.split()) for f in _FRASES.findall(t)]
    frases = [f for f in frases if re.search(r'[a-z0-9]', f)]
    return bool(frases) and not sinais(texto) and all(f.endswith('?') or _OPERACIONAL.match(f) for f in frases)


def e_conteudo_juridico(texto) -> bool:
    return bool(sinais(texto))


def limpar(texto):
    """Separa as frases com sinal jurídico das operacionais.
    Devolve (texto_só_com_frases_operacionais, [frases_tiradas]). O texto original inteiro
    continua indo para a fila; isto só decide o que ainda pode sair agora."""
    prot = re.sub(r'\b(Arts?|arts?|Dra|dra|Dr|dr|Sra|sra|Sr|sr|n|nº)\.', '\\1\u00a7', str(texto or ''))
    prot = re.sub(r'(\d)\.(\d)', '\\1\u00a7\\2', prot)
    manter, tirar = [], []
    for pedaco in re.findall(r'[^.!?\n]+[.!?]*[ \t]*|\n', prot):
        orig = pedaco.replace('\u00a7', '.')
        if orig.strip() and sinais(orig):
            tirar.append(orig.strip())
        else:
            manter.append(orig)
    limpo = re.sub(r'\n{3,}', '\n\n', ''.join(manter)).strip()
    return limpo, tirar


def frase_detalhes(nome_advogada) -> str:
    """Complemento quando só parte da mensagem foi segurada."""
    return 'Os detalhes do seu caso quem explica é %s, por aqui.' % nome_advogada


def frase_espera(nome_advogada, primeiro_nome_cliente=None) -> str:
    """O que o cliente recebe no lugar de um conteúdo jurídico segurado."""
    abre = ('%s, essa' % primeiro_nome_cliente) if primeiro_nome_cliente else 'Essa'
    return ('%s é uma pergunta importante e quem responde é %s, com segurança. '
            'Já deixei a sua dúvida com ela, e ela te responde por aqui.' % (abre, nome_advogada))
