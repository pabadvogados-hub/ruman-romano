# -*- coding: utf-8 -*-
"""Texto fixo do primeiro contato. Sem IA: o que sai para estranhos é revisado uma vez e não muda sozinho."""
from ..config import settings

# Lista fechada: a origem sai escrita para um desconhecido, então ninguém digita texto livre aqui.
ORIGENS = {
    'processo_publico': 'consulta a processo público',
    'indicacao': 'indicação',
    'formulario': 'formulário preenchido por você',
    'cliente_do_escritorio': 'cadastro anterior no escritório',
}


def texto_primeiro_contato(nome, origem) -> str:
    saudacao = 'Olá, %s!' % nome.split()[0] if (nome or '').strip() else 'Olá!'
    return ('%s Aqui é a assessoria do Dr. Daniel Romano, do %s. '
            'Seu contato chegou até nós por meio de: %s. '
            'Estamos entrando em contato porque identificamos um processo em que a equipe pode analisar o seu caso. '
            'Isso não é promessa de resultado, e quem analisa é um advogado. '
            'Se não quiser receber mensagens, responda SAIR e removemos seu número na hora.'
            % (saudacao, settings.ESCRITORIO_NOME, ORIGENS[origem]))
