# -*- coding: utf-8 -*-
"""Relatório semanal para os dois sócios (D3): leads, fechados e por que não fechou.

Uso:
  python SYNC/relatorio_semanal_socios.py                 # simula: imprime o texto de cada sócio
  python SYNC/relatorio_semanal_socios.py --socio daniel  # simula só um
  python SYNC/relatorio_semanal_socios.py --enviar        # envia SÓ se PAINEL_RELATORIO_ENVIO=1 no config/.env

Envio exige as duas coisas: a flag --enviar e PAINEL_RELATORIO_ENVIO ligada. Sem isso, nada sai.
O número de destino é o WhatsApp pessoal do sócio: PAINEL_WHATSAPP_ELAINE / PAINEL_WHATSAPP_DANIEL.
Sai pela linha comercial do sócio (wa_numeros, papel='comercial'), sem assinatura automática.
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BACK = RAIZ / 'SISTEMA' / 'backend'
sys.path.insert(0, str(BACK))
os.chdir(BACK)   # o DATABASE_URL é relativo, como no uvicorn que roda dentro de SISTEMA/backend

from dotenv import load_dotenv  # noqa: E402

load_dotenv(RAIZ / 'config' / '.env', override=False)

from sqlalchemy import select  # noqa: E402

from app import nucleos as N  # noqa: E402
from app.database import AsyncSessionLocal  # noqa: E402
from app.painel import leitura, relatorio  # noqa: E402
from app.whatsapp import zapi  # noqa: E402
from app.whatsapp.models import NumeroWhatsapp  # noqa: E402

LIGADO = ('1', 'true', 'sim', 'on')


def envio_ligado():
    return (os.getenv('PAINEL_RELATORIO_ENVIO') or '').strip().lower() in LIGADO


async def gerar(socios, dias):
    async with AsyncSessionLocal() as db:
        ap = await leitura.apurar_tudo(db, dias=dias)
        textos = {s: relatorio.montar(s, ap, ap['hoje'], dias) for s in socios}
        numeros = {}
        for s in socios:
            res = await db.execute(select(NumeroWhatsapp).where(
                NumeroWhatsapp.socio == s, NumeroWhatsapp.papel == 'comercial', NumeroWhatsapp.ativo.is_(True)))
            numeros[s] = res.scalars().first()
    return textos, numeros


def enviar(socio, texto, numero):
    telefone = N.env_do_socio('PAINEL_WHATSAPP', socio)
    if not telefone:
        return False, 'PAINEL_WHATSAPP_%s nao configurado' % N.SOCIOS[socio]['env']
    if numero is None:
        return False, 'nenhuma linha comercial ativa do socio'
    return zapi.enviar_texto(numero, telefone, texto, remetente='')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--socio', choices=['elaine', 'daniel'], default='')
    p.add_argument('--dias', type=int, default=7)
    p.add_argument('--enviar', action='store_true')
    a = p.parse_args()
    socios = [a.socio] if a.socio else [N.ELAINE, N.DANIEL]
    try:
        textos, numeros = asyncio.run(gerar(socios, a.dias))
    except Exception as e:  # banco sem as tabelas do painel (ex.: cópia local vazia): não manda nada
        print('Não consegui ler o banco: %s' % str(e).splitlines()[0])
        return 1
    real = a.enviar and envio_ligado()
    if a.enviar and not real:
        print('Envio pedido, mas PAINEL_RELATORIO_ENVIO nao esta ligada: so simulando.')
    for s in socios:
        print('--- %s ---' % N.SOCIOS[s]['tratamento'])
        print(textos[s])
        if real:
            ok, info = enviar(s, textos[s], numeros[s])
            print('ENVIADO' if ok else 'FALHOU: %s' % info)
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
