# -*- coding: utf-8 -*-
"""Funis (quadros) do CRM do escritório: fonte única de nomes, IDs e colunas.

Os quadros de área vêm de `app.nucleos` (cada área tem o seu ID fixo: 40, 41, 43, 44, 45, 46).
Os IDs são FIXOS de propósito: o seed cria cada quadro com o id abaixo, e os robôs (SYNC/*)
e as telas filtram por esses números.

Operação:
- A linha de WhatsApp do escritório cai no quadro TRIAGEM (id 10, o mesmo id da antiga
  "entrada" da base, para não quebrar os robôs que filtram por ele).
- Assim que o robô de atendimento identifica a área, o card vai para o quadro da ÁREA,
  coluna "Em Triagem". Quando a triagem termina, vai para "Aguardando a equipe".
- Área desligada (nucleos) não recebe card: fica no quadro de Triagem, coluna "Área a definir".
- Contratou: Contratação -> Produção -> Clientes (esteira comum às áreas).

Para mudar colunas: edite COLUNAS. O seed cria o que faltar num banco novo e acrescenta
quadros padrão ausentes num banco existente (não apaga nem renomeia nada que a equipe criou).
"""
from .. import nucleos as N

# ---------------- IDs ----------------
TRIAGEM = 10            # entrada única do WhatsApp (todas as áreas) até a área ser identificada
CLIENTES = 11           # cliente com processo/atendimento em curso
PRODUCAO = 18           # esteira da peça: documentos -> produção -> revisão -> protocolo
CONTRATACAO = 20        # contrato, documentos e assinatura

# quadros de área: ID vem de nucleos.NUCLEOS (fonte única)
PREVIDENCIARIO = N.NUCLEOS[N.PREVIDENCIARIO].quadro
TRABALHISTA = N.NUCLEOS[N.TRABALHISTA].quadro
MATERNIDADE = N.NUCLEOS[N.MATERNIDADE].quadro
BANCARIO = N.NUCLEOS[N.BANCARIO].quadro
ALVARA = N.NUCLEOS[N.ALVARA].quadro
IMOBILIARIO = N.NUCLEOS[N.IMOBILIARIO].quadro

# nome antigo (código e robôs herdados da base ainda importam este)
RECLAMANTES = TRIAGEM
PALESTRA = 31           # quadro da base que este escritório não usa (não é criado)

# ---------------- Nomes ----------------
NOME = {
    TRIAGEM: 'Triagem WhatsApp',
    CONTRATACAO: 'Contratação',
    PRODUCAO: 'Produção',
    CLIENTES: 'Clientes',
}
NOME.update({n.quadro: n.rotulo for n in N.NUCLEOS.values()})
PIPE_LEADS = NOME[TRIAGEM]
PIPE_CLIENTES = NOME[CLIENTES]
PIPE_PRODUCAO = NOME[PRODUCAO]
PIPE_CONTRATACAO = NOME[CONTRATACAO]
PIPE_PALESTRA = 'Palestra'

# área (chave de app.nucleos) -> quadro
QUADRO_DA_AREA = {n.chave: n.quadro for n in N.NUCLEOS.values()}
AREA_DO_QUADRO = {v: k for k, v in QUADRO_DA_AREA.items()}
QUADROS_AREA = tuple(QUADRO_DA_AREA[c] for c in N.ORDEM)

# ---------------- Colunas ----------------
CAIXA = 'Caixa de Entrada'
EM_TRIAGEM = 'Em Triagem'
AREA_A_DEFINIR = 'Área a definir'        # triagem: área ainda não identificada ou desligada
AGUARDANDO_EQUIPE = 'Aguardando a equipe'  # triagem terminada: o sócio da área assume
CONSULTA = 'Consulta Agendada'
DOCUMENTOS = 'Documentos'
CONTRATO = 'Contrato / Assinatura'
QUALIFICADO = AGUARDANDO_EQUIPE
DESQUALIFICADO = 'Lead Desqualificado'
GANHO = 'Ganho'

# Campanhas (anúncio de clique para o WhatsApp): origem -> frases
CAMPANHA_BPC = 'Campanha BPC/LOAS'
CAMPANHA_INCAPACIDADE = 'Campanha Auxílio por Incapacidade'
CAMPANHA_RURAL = 'Campanha Aposentadoria Rural'
CAMPANHA_FAMILIA = 'Campanha Família'
CAMPANHA_TRABALHISTA = 'Campanha Trabalhista'
CAMPANHA_GERAL = 'Campanha Geral'

# Frase exclusiva de cada anúncio (mensagem pré-preenchida). Comparação sem acento e minúscula.
FRASES_CAMPANHA = {
    CAMPANHA_BPC: ('quero saber sobre o bpc', 'quero saber sobre o loas', 'beneficio bpc'),
    CAMPANHA_INCAPACIDADE: ('quero saber sobre auxilio doenca', 'quero saber sobre auxilio por incapacidade'),
    CAMPANHA_RURAL: ('quero saber sobre aposentadoria rural', 'aposentadoria do trabalhador rural'),
    CAMPANHA_FAMILIA: ('quero saber sobre pensao alimenticia', 'quero saber sobre divorcio',
                       'quero saber sobre guarda'),
    CAMPANHA_TRABALHISTA: ('quero saber meus direitos trabalhistas', 'fui demitido e quero saber'),
    CAMPANHA_GERAL: ('vim pelo instagram', 'quero falar com a dra', 'quero falar com o dr',
                     'quero falar com a elaine', 'quero falar com o daniel'),
}
# Campanha de família não tem área no escritório: o card fica na Triagem ("Área a definir").
AREA_DA_CAMPANHA = {
    CAMPANHA_BPC: 'previdenciario', CAMPANHA_INCAPACIDADE: 'previdenciario', CAMPANHA_RURAL: 'previdenciario',
    CAMPANHA_TRABALHISTA: 'trabalhista',
}

_FUNIL_AREA = [CAIXA, EM_TRIAGEM, AGUARDANDO_EQUIPE, CONSULTA, DOCUMENTOS, CONTRATO, GANHO,
               DESQUALIFICADO, 'Perdido - Sem resposta', 'Perdido - Sem interesse', 'Perdido']
# Áreas de INSS ganham a coluna de requerimento/recurso (antes do ganho)
_FUNIL_INSS = _FUNIL_AREA[:6] + ['Requerimento / Recurso no INSS'] + _FUNIL_AREA[6:]

COLUNAS = {
    TRIAGEM: [CAIXA, EM_TRIAGEM, AREA_A_DEFINIR, 'Fora das áreas', DESQUALIFICADO,
              'Perdido - Sem resposta', 'Perdido'],
    PREVIDENCIARIO: list(_FUNIL_INSS),
    MATERNIDADE: list(_FUNIL_INSS),
    TRABALHISTA: list(_FUNIL_AREA),
    BANCARIO: list(_FUNIL_AREA),
    ALVARA: list(_FUNIL_AREA),
    IMOBILIARIO: list(_FUNIL_AREA),
    CONTRATACAO: ['Fechou! Boas-vindas e Documentos', 'Fase de Contratação', 'Contrato para Assinatura',
                  'Assinado', 'Ligação: lembrete de documentos', 'Perdido'],
    PRODUCAO: ['Aguardando Documentos', 'Producao da Inicial', 'Revisao', 'Distribuicao', 'Distribuida'],
    CLIENTES: ['Novo Cliente', 'Em Atendimento', 'Processo Ativo', 'Aguardando Perícia / Audiência',
               'Resolvido'],
}

# Coluna de entrada de cada campanha: o card nasce direto no quadro da área.
ETAPAS_ENTRADA = (CAIXA,)

# Ordem em que aparecem no CRM. O primeiro é o padrão da linha do escritório.
ORDEM = [TRIAGEM] + list(QUADROS_AREA) + [CONTRATACAO, PRODUCAO, CLIENTES]

# Esteira que a automação pode AVANÇAR mesmo com o quadro fixado por gente.
ESTEIRA = [PIPE_LEADS] + [NOME[q] for q in QUADROS_AREA] + [PIPE_CONTRATACAO, PIPE_PRODUCAO]

# Quadro padrão de cada agente (linha). Conversa nova nasce aqui.
QUADRO_DO_AGENTE = {'atendimento': TRIAGEM, 'reclamante': TRIAGEM}


def coluna_da_origem(origem: str):
    """Compatibilidade: campanha agora leva o card ao quadro da área (ver quadro_da_origem)."""
    return None


def quadro_da_origem(origem: str):
    """(quadro, coluna) de entrada para a campanha, ou None."""
    area = AREA_DA_CAMPANHA.get((origem or '').strip())
    if not area:
        return None
    return QUADRO_DA_AREA[area], EM_TRIAGEM


def origem_pela_frase(texto: str):
    """Descobre a campanha pela frase do anúncio. None se nenhuma bater."""
    import unicodedata
    t = unicodedata.normalize('NFKD', (texto or '').lower()).encode('ascii', 'ignore').decode()
    for origem, frases in FRASES_CAMPANHA.items():
        for f in frases:
            f2 = unicodedata.normalize('NFKD', f.lower()).encode('ascii', 'ignore').decode()
            if f2 in t:
                return origem
    return None
