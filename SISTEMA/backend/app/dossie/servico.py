# -*- coding: utf-8 -*-
"""Regras de acesso, leitura e recálculo, usadas pelas telas Dossiê Vivo e Mapa de Direitos."""
import json
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import or_, select

from .. import nucleos as N
from ..juridico import equipe as EQ
from . import direitos as DR
from . import lacunas as LC
from .modelo import AcessoDossie, Dossie, FatoDossie, Possibilidade, RegistroDossie, TrilhaDossie


def lista(txt):
    try:
        v = json.loads(txt or '[]')
        return v if isinstance(v, list) else []
    except ValueError:
        return []


def iso(d):
    return d.isoformat() if d else None


def socio_do_usuario(user):
    """'elaine', 'daniel' ou '' (equipe), pelo id em juridico/equipe.json."""
    return next((s for s in N.SOCIOS if (EQ.PESSOAS.get(s) or {}).get('id') == user.id), '')


def filtro_de_acesso(user):
    """Sócio da área, quem abriu o dossiê e quem foi liberado por nome. Ser administrador, sozinho, não abre."""
    socio, email = socio_do_usuario(user), (user.email or '').lower()
    cond = [Dossie.criado_por == email,
            Dossie.id.in_(select(AcessoDossie.dossie_id).where(AcessoDossie.email == email))]
    if socio:
        cond.append(Dossie.area.in_(N.areas_do_socio(socio)))
    return or_(*cond)


async def abrir(db, dossie_id, user):
    d = (await db.execute(select(Dossie).where(Dossie.id == dossie_id, filtro_de_acesso(user)))).scalar_one_or_none()
    if d is None:
        raise HTTPException(404, 'Dossiê não encontrado ou sem acesso para você')
    return d


def exigir_socio(dossie, user):
    if socio_do_usuario(user) != N.socio_da_area(dossie.area):
        raise HTTPException(403, 'Só o sócio responsável pela área faz isto')


def anotar(db, dossie_id, user, acao, detalhe=''):
    db.add(TrilhaDossie(dossie_id=dossie_id, quem=(user.email or '').lower(), acao=acao, detalhe=detalhe[:300]))


async def registros(db, dossie_id):
    return (await db.execute(select(RegistroDossie).where(RegistroDossie.dossie_id == dossie_id)
                             .order_by(RegistroDossie.recebido_em, RegistroDossie.id))).scalars().all()


def fato_dict(f, naturezas):
    """com_prova = algum registro ligado (a origem ou os anexados) é documento, foto, print ou gravação."""
    ligados = [i for i in lista(f.provas) if naturezas.get(i) == 'prova']
    if naturezas.get(f.registro_id) == 'prova' and f.registro_id not in ligados:
        ligados.insert(0, f.registro_id)
    return {'id': f.id, 'registro_id': f.registro_id, 'categoria': f.categoria, 'descricao': f.descricao,
            'trecho': f.trecho, 'data': f.data, 'precisao': f.precisao, 'data_deduzida': bool(f.data_deduzida),
            'data_texto': LC.data_br(f.data, f.precisao), 'pessoas': f.pessoas, 'provas': ligados,
            'com_prova': bool(ligados), 'status': f.status, 'sugerido_por': f.sugerido_por,
            'decidido_por': f.decidido_por}


async def fatos(db, dossie_id, status=None, regs=None):
    regs = regs if regs is not None else await registros(db, dossie_id)
    naturezas = {r.id: r.natureza for r in regs}
    q = select(FatoDossie).where(FatoDossie.dossie_id == dossie_id)
    if status:
        q = q.where(FatoDossie.status == status)
    linhas = [fato_dict(f, naturezas) for f in (await db.execute(q)).scalars()]
    return sorted(linhas, key=lambda f: (f['data'] or '9999', f['id']))


async def recalcular(db, dossie_id):
    """Atualiza as possibilidades ainda não decididas. O que uma pessoa já decidiu não muda sozinho."""
    await db.flush()
    achadas = {x['chave']: x for x in DR.calcular(await fatos(db, dossie_id, 'confirmado'))}
    for p in (await db.execute(select(Possibilidade).where(Possibilidade.dossie_id == dossie_id))).scalars():
        x = achadas.pop(p.chave, None)
        if p.status != 'sugerida':
            continue
        if x is None:
            await db.delete(p)
        else:
            p.fatos = json.dumps(x['fatos'])
    for x in achadas.values():
        db.add(Possibilidade(dossie_id=dossie_id, chave=x['chave'], area=x['area'], socio=x['socio'],
                             fatos=json.dumps(x['fatos']), atualizado_em=datetime.utcnow()))
