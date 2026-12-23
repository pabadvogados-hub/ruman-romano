# -*- coding: utf-8 -*-
"""Classifica o texto da publicacao por regras (sem IA): sentenca, ata, audiencia, pericia ou andamento.

Regra de casa: na duvida vai para 'andamento' com confianca baixa, e a pessoa revisa. Nunca chuta sentenca.
"""
import re
import unicodedata

SENTENCA, ATA, AUDIENCIA, PERICIA, ANDAMENTO = 'sentenca', 'ata', 'audiencia_designada', 'pericia', 'andamento'

# ordem importa: o primeiro padrao que bate ganha
_REGRAS = (
    (SENTENCA, re.compile(r'\bsentenca\b|\bjulgo (procedente|improcedente|parcialmente|extinto)|'
                          r'\bjulgo\b.*\bpedido', re.S), 'alta'),
    (ATA, re.compile(r'\bata (de|da) (audiencia|instrucao)|\bfoi lavrada a ata\b|\bata\b.*\brealizad', re.S), 'alta'),
    (PERICIA, re.compile(r'\bpericia\b|\bperito\b|\blaudo pericial\b|\bquesitos\b', re.S), 'media'),
    (AUDIENCIA, re.compile(r'\bdesigno (a )?audiencia\b|\baudiencia (de (instrucao|conciliacao|una|julgamento))\b.*'
                           r'\b(designad|marcad)|\bfica designada\b|\bdesigna(da)? audiencia\b', re.S), 'media'),
)


def _norm(texto: str) -> str:
    t = unicodedata.normalize('NFKD', str(texto or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'\s+', ' ', t).strip().lower()


def classificar(texto: str) -> dict:
    """-> {'tipo': ..., 'confianca': 'alta' | 'media' | 'baixa'}"""
    t = _norm(texto)
    for tipo, padrao, conf in _REGRAS:
        if padrao.search(t):
            return {'tipo': tipo, 'confianca': conf}
    return {'tipo': ANDAMENTO, 'confianca': 'baixa'}
