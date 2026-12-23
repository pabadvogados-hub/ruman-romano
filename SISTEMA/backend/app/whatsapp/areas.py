# -*- coding: utf-8 -*-
"""Áreas de atuação do escritório: fonte única para o robô de atendimento, o CRM e os fluxos.

As chaves são as de `app.nucleos` (previdenciario, trabalhista, maternidade, bancario, alvara,
imobiliario). Cada área tem:
  - rotulo e tag (etiqueta do card);
  - palavras que denunciam a área na fala do cliente (sem acento, minúsculas);
  - perguntas de qualificação (o robô faz UMA por vez, no fio da conversa);
  - checklist ENXUTO de documentos para pedir ao cliente pelo WhatsApp.

O checklist jurídico completo (o que o advogado precisa para a peça) é de outro módulo,
em app/juridico/. `checklist_completo(area, assunto)` tenta usá-lo e, se ainda não existir,
devolve o enxuto daqui. Ponto de integração: ver `_checklist_juridico`.

Área desligada em nucleos continua sendo reconhecida na fala, mas o card não vai para o quadro dela
(ver whatsapp/coluna_lead.py: cai em "Área a definir").
"""
import importlib
import unicodedata

from .. import nucleos as N

PREVIDENCIARIO = N.PREVIDENCIARIO
TRABALHISTA = N.TRABALHISTA
MATERNIDADE = N.MATERNIDADE
BANCARIO = N.BANCARIO
ALVARA = N.ALVARA
IMOBILIARIO = N.IMOBILIARIO

AREAS = {
    PREVIDENCIARIO: {
        'rotulo': 'Previdenciário',
        'tag': 'PREVIDENCIARIO',
        'palavras': (
            'inss', 'aposentad', 'aposentar', 'bpc', 'loas', 'beneficio', 'auxilio doenca', 'auxilio-doenca',
            'auxilio por incapacidade', 'auxilio acidente', 'auxilio-acidente', 'pericia', 'pensao por morte',
            'pensao do meu marido', 'pensao da minha esposa', 'faleceu', 'viuva', 'viuvo', 'rural', 'roca',
            'lavoura', 'trabalhador rural', 'sitio', 'deficiencia', 'deficiente', 'autismo', 'autista',
            'cadunico', 'cad unico', 'bolsa familia', 'idoso', '65 anos', 'cnis', 'meu inss', 'invalidez',
            'incapacidade', 'afastado pelo inss', 'beneficio negado', 'indeferid', 'revisao da aposentadoria',
            'tempo de contribuicao', 'carne do inss',
        ),
        'assuntos': {
            'bpc': 'BPC/LOAS (idoso ou pessoa com deficiência)',
            'incapacidade': 'Benefício por incapacidade (auxílio-doença, aposentadoria por invalidez)',
            'rural': 'Aposentadoria rural',
            'pensao': 'Pensão por morte',
            'aposentadoria': 'Aposentadoria (idade, tempo, especial)',
            'outro': 'Outro assunto do INSS',
        },
        'perguntas': {
            'bpc': [
                'Qual a idade da pessoa que precisa do benefício? Ou ela tem alguma deficiência ou doença de longa duração?',
                'Quantas pessoas moram na mesma casa e qual a renda total da família por mês, mais ou menos?',
                'A família tem cadastro no CadÚnico (aquele do CRAS) e ele está atualizado?',
                'Já pediu o benefício no INSS? Se pediu, foi negado e quando?',
            ],
            'incapacidade': [
                'Qual é o problema de saúde e desde quando ele impede você de trabalhar?',
                'Você está afastado do trabalho agora? Recebe ou já recebeu algum auxílio do INSS?',
                'Você tem laudos, exames ou atestados recentes do médico?',
                'Contribui para o INSS hoje (carteira assinada, carnê ou MEI)? Consegue ver o seu CNIS no Meu INSS?',
                'Fez perícia no INSS? Se fez, qual foi o resultado e quando?',
            ],
            'rural': [
                'Qual a sua idade?',
                'Por quantos anos trabalhou na roça e em qual cidade ou região?',
                'Trabalhava em terra própria, como meeiro, arrendatário ou como empregado?',
                'Tem algum papel dessa época: notas de produtor, contrato, declaração do sindicato, certidão com profissão de lavrador?',
            ],
            'pensao': [
                'Quem faleceu e qual era o parentesco com você? Quando foi o falecimento?',
                'A pessoa trabalhava, contribuía para o INSS ou já era aposentada?',
                'Vocês moravam juntos? Se era união estável, tem algum papel que mostre a convivência?',
                'Já pediu a pensão no INSS?',
            ],
            'aposentadoria': [
                'Qual a sua idade e mais ou menos quantos anos de contribuição você tem?',
                'Trabalhou em alguma atividade com barulho, produto químico ou outro risco à saúde?',
                'Já fez o pedido no INSS ou quer saber primeiro se já pode se aposentar?',
            ],
            'outro': [
                'Me conta um pouco mais: qual é a situação com o INSS?',
            ],
        },
        'documentos': [
            'Documento com foto (RG ou CNH) e CPF',
            'Comprovante de endereço',
            'Senha do Meu INSS ou o extrato CNIS (se tiver)',
            'Carta do INSS (se o pedido foi negado)',
            'Laudos, exames e receitas (se for por doença ou deficiência)',
        ],
    },
    TRABALHISTA: {
        'rotulo': 'Trabalhista',
        'tag': 'TRABALHISTA',
        'palavras': (
            'empresa', 'patrao', 'chefe', 'carteira assinada', 'registro', 'clt', 'demiti', 'demissao',
            'mandado embora', 'mandaram embora', 'justa causa', 'rescis', 'aviso previo', 'fgts', 'salario atrasado',
            'hora extra', 'horas extras', 'banco de horas', 'intervalo', 'acidente de trabalho', 'acidente no trabalho',
            'assedio', 'humilh', 'insalubr', 'periculos', 'sem registro', 'sem carteira', 'trabalhei', 'trabalho na',
            'trabalho no', 'trabalhava', 'acerto', 'seguro desemprego', 'seguro-desemprego', 'ferias', '13o', 'decimo terceiro',
        ),
        'assuntos': {
            'verbas': 'Verbas da saída (acerto, FGTS, multa, férias, 13º)',
            'vinculo': 'Trabalho sem carteira assinada',
            'jornada': 'Horas extras, intervalo, domingos e feriados',
            'acidente': 'Acidente ou doença do trabalho',
            'assedio': 'Assédio ou humilhação no trabalho',
            'outro': 'Outro problema do trabalho',
        },
        'perguntas': {
            '_todas': [
                'Você ainda trabalha na empresa ou já saiu? Se saiu, em que mês e ano?',
                'Como foi a saída: pediu as contas, foi mandado embora, acordo ou justa causa?',
                'Tinha carteira assinada? Se não tinha, trabalhava todo dia, com horário e recebendo salário?',
                'Quanto tempo trabalhou lá e em qual função?',
                'Você tem alguma prova do que aconteceu, como testemunha, documento, mensagem ou áudio?',
                'Já tem advogado ou processo sobre isso?',
                'Qual é o principal problema, com as suas palavras?',
            ],
            'acidente': [
                'O acidente ou a doença aconteceu quando? Houve afastamento e a empresa abriu a CAT?',
                'Recebeu algum auxílio do INSS por causa disso?',
            ],
        },
        'documentos': [
            'Documento com foto (RG ou CNH) e CPF',
            'Carteira de trabalho (pode ser a digital)',
            'Comprovante de endereço',
            'Termo de rescisão e holerites (se tiver)',
            'Prints de conversas, fotos ou atestados que mostrem o que aconteceu (se tiver)',
        ],
    },
    MATERNIDADE: {
        'rotulo': 'Salário-maternidade',
        'tag': 'MATERNIDADE',
        'palavras': (
            'salario maternidade', 'salario-maternidade', 'licenca maternidade', 'licenca-maternidade',
            'gravida', 'gestante', 'gravidez', 'maternidade', 'nasceu meu filho', 'nasceu minha filha',
            'bebe', 'estou gravida',
        ),
        'assuntos': {'salario': 'Salário-maternidade'},
        'perguntas': {
            '_todas': [
                'Você está grávida ou o bebê já nasceu? Qual a data prevista ou a data do nascimento?',
                'Hoje você trabalha com carteira assinada ou está desempregada?',
                'Você é MEI ou contribui para o INSS por conta própria?',
                'Já trabalhou com carteira assinada? Se sim, tem a carteira de trabalho à mão?',
            ],
        },
        'documentos': [
            'Documento com foto (RG ou CNH) e CPF',
            'Comprovante de endereço',
            'Exame, atestado ou declaração que comprove a gravidez, ou a certidão de nascimento do bebê',
            'Carteira de trabalho (CTPS) se já trabalhou com registro',
            'Extrato CNIS (Meu INSS) se tiver',
        ],
    },
    BANCARIO: {
        'rotulo': 'Bancário',
        'tag': 'BANCARIO',
        'palavras': (
            'banco', 'financeira', 'financiamento', 'busca e apreensao', 'apreenderam', 'apreendeu', 'carro foi apreendido',
            'parcelas atrasadas', 'parcela atrasada', 'atrasei', 'alienacao fiduciaria', 'execucao', 'divida',
            'juros', 'cartao de credito', 'emprestimo',
        ),
        'assuntos': {
            'busca': 'Busca e apreensão de bem financiado',
            'parcelas': 'Parcelas atrasadas',
            'processo': 'Processo movido pelo banco',
            'execucao': 'Execução de dívida',
        },
        'perguntas': {
            '_todas': [
                'Qual banco ou financeira está envolvido e o que aconteceu?',
                'Quando isso aconteceu? Recebeu alguma notificação, citação ou mandado?',
                'Qual o valor aproximado da dívida, se souber?',
                'Você ainda está pagando alguma parcela?',
            ],
        },
        'documentos': [
            'Documento com foto (RG ou CNH) e CPF',
            'Comprovante de endereço',
            'Contrato do financiamento ou do empréstimo',
            'Notificação, citação ou mandado recebido (foto de todas as páginas)',
            'Boletos ou extrato das parcelas (se tiver)',
        ],
    },
    ALVARA: {
        'rotulo': 'Alvará',
        'tag': 'ALVARA',
        'palavras': (
            'alvara', 'menor de idade', 'filho menor', 'filha menor', 'crianca', 'autorizacao judicial',
        ),
        'assuntos': {'alvara': 'Alvará para menor de idade'},
        'perguntas': {
            '_todas': [
                'Qual a idade do menor e para que o alvará é necessário (receber um valor, viajar, outra finalidade)?',
                'Quem é o responsável legal do menor e quem está pedindo a ajuda?',
            ],
        },
        'documentos': [
            'Documento com foto (RG ou CNH) e CPF do responsável',
            'Certidão de nascimento do menor',
            'Comprovante de endereço',
            'Documento que explica a necessidade do alvará (se tiver)',
        ],
    },
    IMOBILIARIO: {
        'rotulo': 'Imobiliário',
        'tag': 'IMOBILIARIO',
        'palavras': (
            'quitacao', 'quitar', 'imovel financiado', 'casa financiada', 'apartamento financiado',
            'financiamento do imovel', 'caixa economica', 'quitar o imovel',
        ),
        'assuntos': {'quitacao': 'Quitação de imóvel financiado'},
        'perguntas': {
            '_todas': [
                'Qual banco financia o imóvel e desde quando?',
                'O imóvel já foi pago por completo ou ainda faltam parcelas?',
            ],
        },
        'documentos': [
            'Documento com foto (RG ou CNH) e CPF',
            'Comprovante de endereço',
            'Contrato do financiamento',
            'Boletos ou extrato das parcelas',
            'Matrícula do imóvel (se tiver)',
        ],
    },
}

ORDEM = tuple(N.ORDEM)


def sa(s) -> str:
    """minúscula e sem acento."""
    return ''.join(c for c in unicodedata.normalize('NFD', str(s or '').lower())
                   if unicodedata.category(c) != 'Mn')


def pontuar(texto) -> dict:
    """Quantas palavras de cada área aparecem no texto."""
    t = ' ' + ' '.join(sa(texto).split()) + ' '
    return {a: sum(1 for p in AREAS[a]['palavras'] if p in t) for a in ORDEM}


def detectar_area(texto):
    """Área mais provável pelo texto, ou None quando nada bate.

    "pensão" só vira previdenciário quando aparece junto de morte/INSS (senão é alimentos, família,
    fora das áreas do escritório)."""
    pts = pontuar(texto)
    t = sa(texto)
    if 'pensao' in t and not any(k in t for k in ('morte', 'faleceu', 'falecimento', 'viuv', 'inss')):
        return None
    melhor = max(ORDEM, key=lambda a: pts[a])
    return melhor if pts[melhor] > 0 else None


def detectar_area_historico(historico):
    """Área pelo que o CLIENTE falou na conversa inteira."""
    txt = ' '.join(h.get('content', '') for h in (historico or []) if h.get('role') == 'user')
    return detectar_area(txt)


def rotulo(area) -> str:
    return (AREAS.get(area) or {}).get('rotulo', 'Área a definir')


def tag(area) -> str:
    return (AREAS.get(area) or {}).get('tag', '')


def area_da_tag(t):
    t = (t or '').strip().upper()
    for a, cfg in AREAS.items():
        if cfg['tag'] == t:
            return a
    return None


def documentos_enxutos(area) -> list:
    """Checklist curto para o cliente (WhatsApp). Sem área: o básico de qualquer caso."""
    cfg = AREAS.get(area)
    if not cfg:
        return ['Documento com foto (RG ou CNH) e CPF', 'Comprovante de endereço',
                'Qualquer papel, print ou foto ligado ao seu caso']
    return list(cfg['documentos'])


def texto_documentos(area) -> str:
    return '\n'.join('%d) %s' % (i, d) for i, d in enumerate(documentos_enxutos(area), 1))


# assunto da triagem -> tipo do checklist jurídico (juridico/checklists_documentos.json)
TIPO_CHECKLIST = {
    PREVIDENCIARIO: {'bpc': 'bpc_loas', 'incapacidade': 'incapacidade', 'rural': 'rural'},
    TRABALHISTA: {'verbas': 'reclamacao_verbas', 'vinculo': 'reclamacao_verbas', 'jornada': 'reclamacao_verbas',
                  'acidente': 'reclamacao_doenca_acidente', 'assedio': 'reclamacao_rescisao_indireta'},
}


def _checklist_juridico():
    """PONTO DE INTEGRAÇÃO com o checklist jurídico completo (app/juridico/, mantido por outro módulo).

    Usa `juridico.agentes.itens_checklist(area, tipos)` (lê juridico/checklists_documentos.json).
    Se ele não existir ou falhar, devolve None e o atendimento usa o checklist enxuto daqui."""
    try:
        mod = importlib.import_module('..juridico.agentes', package=__package__)
    except Exception:
        return None
    fn = getattr(mod, 'itens_checklist', None)
    if not callable(fn):
        return None

    def checklist(area, assunto=None):
        tipo = TIPO_CHECKLIST.get(area, {}).get((assunto or '').lower())
        itens = fn(area, [tipo] if tipo else [])
        return ['%s%s' % (i.get('nome', ''), ' (obrigatório)' if i.get('obrigatorio') else '') for i in itens]
    return checklist


def checklist_completo(area, assunto=None) -> list:
    """Checklist jurídico completo (para a equipe), com recuo para o enxuto."""
    fn = _checklist_juridico()
    if fn:
        try:
            itens = fn(area, assunto)
            if itens:
                return list(itens)
        except Exception:
            pass
    return documentos_enxutos(area)


def roteiro_qualificacao() -> str:
    """As perguntas de todas as áreas, no formato que entra no prompt do robô."""
    blocos = []
    for a in ORDEM:
        cfg = AREAS[a]
        linhas = ['%s:' % cfg['rotulo'].upper()]
        for chave, perguntas in cfg['perguntas'].items():
            nome = 'em todos os casos' if chave == '_todas' else cfg['assuntos'].get(chave, chave)
            linhas.append('  %s:' % nome)
            linhas += ['    - %s' % p for p in perguntas]
        linhas.append('  Documentos para pedir (só depois da triagem, lista curta): ' + '; '.join(cfg['documentos']))
        blocos.append('\n'.join(linhas))
    return '\n\n'.join(blocos)
