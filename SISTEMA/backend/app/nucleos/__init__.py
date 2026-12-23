# -*- coding: utf-8 -*-
"""NÚCLEOS: fonte única das áreas do escritório, de quem responde por cada uma e do que está ligado.

Todo módulo (robôs, CRM, painel, financeiro, marketing, peças) lê daqui. Área nova ou troca de sócio
responsável se faz SÓ neste arquivo. A `chave` da área é a mesma em todo lugar: tag do card (maiúscula),
`Conversa.produto`, quadro do CRM, agente de IA, conta do Asaas e conta da Meta.
"""
import os
from dataclasses import dataclass

MATERNIDADE = 'maternidade'
PREVIDENCIARIO = 'previdenciario'
TRABALHISTA = 'trabalhista'
BANCARIO = 'bancario'
ALVARA = 'alvara'
IMOBILIARIO = 'imobiliario'

ELAINE, DANIEL = 'elaine', 'daniel'

# chave do sócio = chave da pessoa em juridico/equipe.json
SOCIOS = {
    ELAINE: {'tratamento': 'Dra. Elaine', 'equipe': 'a equipe da Dra. Elaine', 'env': 'ELAINE'},
    DANIEL: {'tratamento': 'Dr. Daniel', 'equipe': 'a equipe do Dr. Daniel', 'env': 'DANIEL'},
}


@dataclass(frozen=True)
class Nucleo:
    chave: str
    rotulo: str
    quadro: int          # id FIXO do quadro no CRM (whatsapp/funis.py)
    socio: str           # quem responde pela área no comercial
    robo: str            # nome público do agente de atendimento
    ligado_padrao: bool = True

    @property
    def tag(self):
        return self.chave.upper()


NUCLEOS = {n.chave: n for n in (
    Nucleo(PREVIDENCIARIO, 'Previdenciário', 40, ELAINE, 'Clara'),
    Nucleo(TRABALHISTA, 'Trabalhista', 41, ELAINE, 'Renata'),
    Nucleo(BANCARIO, 'Bancário', 43, DANIEL, 'Otávio'),
    Nucleo(MATERNIDADE, 'Salário-maternidade', 44, ELAINE, 'Lívia'),
    Nucleo(ALVARA, 'Alvará', 45, DANIEL, 'Helena'),
    # 2a etapa do projeto (fevereiro/março de 2027): nasce pronto e DESLIGADO
    Nucleo(IMOBILIARIO, 'Imobiliário', 46, DANIEL, 'Marcos', False),
)}
ORDEM = (MATERNIDADE, PREVIDENCIARIO, TRABALHISTA, BANCARIO, ALVARA, IMOBILIARIO)


def _bool(nome, padrao):
    v = (os.getenv(nome) or '').strip().lower()
    return padrao if not v else v in ('1', 'true', 'sim', 'on')


def ligado(chave) -> bool:
    """NUCLEO_<CHAVE>_ON no config/.env liga ou desliga uma área sem mexer em código."""
    n = NUCLEOS.get(chave)
    return bool(n) and _bool('NUCLEO_%s_ON' % n.tag, n.ligado_padrao)


def ativos():
    return [NUCLEOS[c] for c in ORDEM if ligado(c)]


def nucleo(chave):
    return NUCLEOS.get((chave or '').strip().lower())


def socio_da_area(chave) -> str:
    n = nucleo(chave)
    return n.socio if n else ELAINE


def equipe_da_area(chave) -> str:
    """'a equipe da Dra. Elaine' / 'a equipe do Dr. Daniel' (texto que o cliente lê)."""
    return SOCIOS[socio_da_area(chave)]['equipe']


def areas_do_socio(socio):
    return [c for c in ORDEM if NUCLEOS[c].socio == socio]


def env_do_socio(prefixo, socio, padrao='') -> str:
    """Credencial por sócio: env_do_socio('ASAAS_API_TOKEN', 'daniel') -> ASAAS_API_TOKEN_DANIEL."""
    return (os.getenv('%s_%s' % (prefixo, SOCIOS[socio]['env'])) or padrao).strip()
