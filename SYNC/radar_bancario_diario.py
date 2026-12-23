# -*- coding: utf-8 -*-
"""Rotina diaria do radar bancario (B1): le o DJEN, grava no radar e aplica a retencao.

RADAR_* (tribunais, comarca, retencao) vem do ambiente do processo, o mesmo das outras rotinas.
Por padrao SIMULA: le o DJEN e mostra os totais, sem gravar. Com --enviar grava na tabela radar_processos
(nao manda mensagem para ninguem). Cron sugerido (ver docs/RADAR_BANCARIO.md): uma vez por dia, de manha.

  python SYNC/radar_bancario_diario.py                          # simula (ontem, TJSP da RADAR_TRIBUNAIS)
  python SYNC/radar_bancario_diario.py --enviar                 # grava e aplica retencao
  python SYNC/radar_bancario_diario.py --dias 3 --comarca Sorocaba --paginas 3
  python SYNC/radar_bancario_diario.py --data 2026-12-22 --tribunais TJSP --paginas 2   # um dia
  python SYNC/radar_bancario_diario.py --arquivo pubs.json      # publicacoes salvas, sem rede
  python SYNC/radar_bancario_diario.py --json-saida CAMINHO     # grava os casos em JSON (use pasta fora do projeto)
"""
import argparse
import asyncio
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'SISTEMA' / 'backend'))


def main():
    from app.radar import djen, servico as S
    p = argparse.ArgumentParser()
    p.add_argument('--enviar', action='store_true', help='grava no radar e aplica a retencao')
    p.add_argument('--dias', type=int, default=1)
    p.add_argument('--data', default='', help='um dia fixo AAAA-MM-DD (em vez de --dias)')
    p.add_argument('--tribunais', default='')
    p.add_argument('--comarca', default=None)
    p.add_argument('--paginas', type=int, default=5)
    p.add_argument('--arquivo', default='', help='lista de publicacoes do DJEN salva em JSON (sem rede)')
    p.add_argument('--json-saida', default='')
    a = p.parse_args()

    cfg = S.configuracao()
    tribunais = [t.strip().upper() for t in (a.tribunais or ','.join(cfg['tribunais'])).split(',') if t.strip()]
    comarca = cfg['comarca'] if a.comarca is None else a.comarca
    ate = date.today()
    desde = ate - timedelta(days=a.dias)
    if a.data:
        desde = ate = date.fromisoformat(a.data)

    if a.arquivo:
        itens = json.loads(Path(a.arquivo).read_text(encoding='utf-8'))
        buscar = lambda trib, termo, d, t, pag: [i for i in itens if i.get('siglaTribunal', trib) == trib]  # noqa: E731
    else:
        buscar = djen.buscar
    casos, lidas = S.coletar(buscar, tribunais, desde.isoformat(), ate.isoformat(), comarca, max_paginas=a.paginas)
    print(f'Periodo {desde} a {ate} | tribunais {", ".join(tribunais)} | comarca {comarca or "todas"}')
    print(f'Publicacoes lidas: {lidas} | processos de banco: {len(casos)} | '
          f'sem advogado aparente: {sum(c["sem_advogado"] for c in casos)} | '
          f'pessoa fisica: {sum(c["pessoa"] == "fisica" for c in casos)}')

    if a.json_saida:
        Path(a.json_saida).write_text(json.dumps(casos, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
        print(f'Casos gravados em {a.json_saida} (dados pessoais: nao versionar)')

    if not a.enviar:
        print('SIMULACAO: nada foi gravado. Use --enviar para gravar no radar.')
        return

    async def gravar():
        from app.database import AsyncSessionLocal, init_db
        from app.radar.modelos import RadarProcesso  # noqa: F401  (registra a tabela antes do create_all)
        await init_db()
        async with AsyncSessionLocal() as db:
            r = await S.gravar(db, casos)
            apagados = await S.apagar_descartados(db, cfg['retencao_dias'])
        print(f'Gravado: {r["novos"]} novos, {r["ja_conhecidos"]} ja conhecidos. '
              f'Descartados apagados pela retencao ({cfg["retencao_dias"]} dias): {apagados}.')

    asyncio.run(gravar())


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
