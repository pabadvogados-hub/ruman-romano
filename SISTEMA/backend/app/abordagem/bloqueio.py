# -*- coding: utf-8 -*-
"""Pedido de saída e lista de bloqueio. Errar para o lado de bloquear é o certo: um falso positivo custa
uma pessoa a menos na lista; um falso negativo é mensagem para quem pediu para sair."""
import re
import unicodedata
from datetime import datetime

from sqlalchemy import select

from .modelos import AbordagemBloqueio, AbordagemContato

# Raiz do verbo, não a forma exata: "para de me mandar", "exclui aí", "tira da lista" valem igual a SAIR.
SAIDA = re.compile(
    r'\b(sair|saia|sai fora|sai dessa|stop|chega|basta|pare|parem|parar|para (de|com|por favor)|para$|'
    r'remov\w*|retir\w*|exclu\w*|apag\w*|bloque\w*|cancel\w*|descadastr\w*|desinscrev\w*|delet\w*|'
    r'(me )?tir(a|e|ar|em)( (me|meu|esse|este|o|da|dessa|desta|daqui|dai)\b| )|'
    r'(deixa|deixe|deixem) (de|eu em paz)|me (deixa|deixe|deixem) em paz|'
    r'nao (me |te |quero|queria|gostaria|aceito|autorizo|autorizei|permito|desejo|tenho (mais )?interesse|'
    r'(manda|mande|mandar|mandem|envia|envie|enviar|enviem|escreva|escreve|ligue|liga|entre|entra|procure|chame|'
    r'incomod\w*|perturb\w*)\b)|sem interesse|denunci\w*|spam|golpe)')
# Resposta curta e negativa ao primeiro contato: vale como pedido de saída.
NEGATIVA_CURTA = re.compile(r'^\W*(nao|n|nunca|nem|jamais|negativo|dispenso)\b')


def _sem_acento(texto) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', str(texto or '').lower())
                   if unicodedata.category(c) != 'Mn')


def e_pedido_de_saida(texto) -> bool:
    t = ' '.join(re.sub(r'[^a-z0-9 ]', ' ', _sem_acento(texto)).split())
    return bool(SAIDA.search(t))


def e_negativa_curta(texto) -> bool:
    t = ' '.join(_sem_acento(texto).split())
    return len(t.split()) <= 6 and bool(NEGATIVA_CURTA.search(t))


def so_digitos(telefone) -> str:
    return ''.join(c for c in str(telefone or '') if c.isdigit())


def telefone_valido(telefone) -> str:
    """Forma única: 55DDDNUMERO, celular sempre com o 9. '' se não couber. O mesmo celular com e sem o 9 tem de
    virar o mesmo texto, senão escapa da lista de bloqueio."""
    d = so_digitos(telefone)
    if not d.startswith('55') or len(d) not in (12, 13):
        return ''
    if len(d) == 12 and d[4] in '6789':
        d = d[:4] + '9' + d[4:]
    return d


async def bloqueado(db, telefone) -> bool:
    res = await db.execute(select(AbordagemBloqueio.id).where(AbordagemBloqueio.telefone == telefone).limit(1))
    return res.first() is not None


async def bloquear(db, telefone, motivo, origem, agora: datetime) -> bool:
    """Põe o número na lista e tira da fila os contatos dele. Não commita. False se já estava na lista."""
    if await bloqueado(db, telefone):
        return False
    db.add(AbordagemBloqueio(telefone=telefone, motivo=(motivo or '')[:300], origem=origem, criado_em=agora))
    contatos = (await db.execute(select(AbordagemContato).where(
        AbordagemContato.telefone == telefone, AbordagemContato.status.in_(('na_fila', 'enviado'))))).scalars().all()
    for c in contatos:
        c.status = 'saiu'
        c.atualizado_em = agora
    return True
