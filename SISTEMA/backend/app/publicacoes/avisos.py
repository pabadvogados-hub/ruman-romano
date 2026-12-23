# -*- coding: utf-8 -*-
"""Aviso ao cliente em linguagem simples, por tipo (C2). Sempre RASCUNHO: quem envia e a equipe, depois da aprovacao.

Regras do escritorio: nada de resultado, chance, prazo da lei, preco, honorario ou "voce ganhou". O aviso so diz
o que aconteceu, que a equipe esta analisando e o que vem a seguir. Sem emoji, sem travessao.
"""
import re

from . import classificador as C

MODELOS = {
    C.SENTENCA: ('Saiu uma decisao no seu processo. Nossa equipe esta lendo o texto completo agora. '
                 'Assim que terminarmos a analise, te explicamos o que foi decidido e o que vem a seguir. '
                 'Por enquanto, nao precisa fazer nada.'),
    C.ATA: ('Saiu a ata da audiencia do seu processo. Estamos conferindo o documento e, em seguida, '
            'te explicamos o que foi combinado e quais sao os proximos passos.'),
    C.AUDIENCIA: ('Foi marcada uma audiencia no seu processo: {quando}. Vamos te orientar antes da data, '
                  'com tudo o que precisa levar. Se tiver duvida, pode responder por aqui.'),
    C.PERICIA: ('Foi marcada uma pericia no seu processo: {quando}. Vamos te orientar antes da data, '
                'com o local e o que levar. Se tiver duvida, pode responder por aqui.'),
}

_PROIBIDO = re.compile(r'prazo|honorar|honoraria|r\$|\d+\s?%|ganh|perd|garant|certeza|chance|dinheiro|'
                       r'indeniza|\bvalor|outro advogado|\bligar\b|\bligo\b', re.I)


def tem_modelo(tipo: str) -> bool:
    return tipo in MODELOS


def texto(tipo: str, quando: str = '') -> str:
    """Rascunho do aviso. Retorna '' para tipo sem aviso (andamento) ou sem data quando o modelo pede."""
    modelo = MODELOS.get(tipo)
    if not modelo:
        return ''
    if '{quando}' in modelo:
        if not quando:
            return ''
        modelo = modelo.replace('{quando}', quando)
    return modelo


def seguro(msg: str) -> bool:
    """Confere o texto antes de entrar na fila: sem termo proibido, sem emoji e sem travessao."""
    if not msg or _PROIBIDO.search(msg) or '\u2014' in msg or '\u2013' in msg:
        return False
    return not any(ord(c) > 0x2FFF for c in msg)
