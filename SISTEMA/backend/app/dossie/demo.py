# -*- coding: utf-8 -*-
"""Caso FICTÍCIO para mostrar o Dossiê Vivo sem dado de ninguém. Marcado em toda tela e no Word."""
import io
from datetime import datetime, timedelta

from .captura import guardar
from .modelo import ATIVO, Dossie, FatoDossie, RegistroDossie

NOME = 'Marina Exemplo (caso fictício)'

# (recebido, tipo, natureza, rótulo, texto, [fatos: categoria, descrição, trecho, data, precisão, pessoas, situação])
ROTEIRO = [
    ('2026-07-06', 'audio', 'relato', 'Primeiro áudio', 'Oi, doutora. Desde março eu sinto muita dor no ombro direito. '
     'Eu trabalho na linha de embalagem, levanto caixa o dia inteiro.',
     [('sintoma', 'Relata dor no ombro direito desde março.', 'Desde março eu sinto muita dor no ombro direito',
       '2026-03-01', 'mes', '', 'confirmado'),
      ('ordem_trabalho', 'Relata levantar caixas durante toda a jornada, na linha de embalagem.',
       'levanto caixa o dia inteiro', '2026-03-01', 'mes', '', 'confirmado')]),
    ('2026-07-08', 'imagem', 'prova', 'Atestado de 5 dias (exemplo)', '',
     [('atendimento_medico', 'Atendimento médico com atestado de cinco dias.', '', '2026-06-22', 'dia', '', 'confirmado'),
      ('afastamento', 'Afastamento de cinco dias.', '', '2026-06-22', 'dia', '', 'confirmado')]),
    ('2026-07-15', 'audio', 'relato', 'Áudio sobre o supervisor', 'Hoje eu falei para o supervisor que o ombro travou e ele '
     'disse na frente da Joana que dor todo mundo tem e que era para eu voltar para a linha.',
     [('aviso_empresa', 'Avisou o supervisor de que o ombro travou.', 'eu falei para o supervisor que o ombro travou',
       '2026-07-15', 'dia', 'Joana', 'confirmado'),
      ('ordem_trabalho', 'Supervisor mandou voltar para a linha depois do aviso de dor.',
       'era para eu voltar para a linha', '2026-07-15', 'dia', 'Joana', 'confirmado')]),
    ('2026-08-04', 'texto', 'relato', '', 'Ontem ele me chamou de encostada no grupo da equipe, todo mundo viu.',
     [('assedio', 'Supervisor a chamou de "encostada" no grupo da equipe.', 'ele me chamou de encostada no grupo da equipe',
       '2026-08-03', 'dia', 'Grupo da equipe', 'confirmado')]),
    ('2026-08-05', 'imagem', 'prova', 'Print do grupo da equipe (exemplo)', '', []),
    ('2026-11-09', 'audio', 'relato', 'Áudio sobre a demissão', 'Doutora, me mandaram embora na sexta. O INSS tinha negado o '
     'meu pedido em outubro e agora atrasei três parcelas do carro no banco.',
     [('demissao', 'Foi dispensada na sexta-feira anterior.', 'me mandaram embora na sexta', '2026-11-06', 'dia', '',
       'confirmado'),
      ('beneficio_inss', 'INSS negou o pedido em outubro.', 'O INSS tinha negado o meu pedido em outubro', '2026-10-01',
       'mes', '', 'confirmado'),
      ('divida_banco', 'Atrasou três parcelas do financiamento do carro.', 'agora atrasei três parcelas do carro no banco',
       '2026-11-09', 'dia', '', 'sugerido')]),
]


def _imagem(titulo):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (900, 620), '#f4f4f4')
    d = ImageDraw.Draw(im)
    grande, medio = ImageFont.load_default(size=40), ImageFont.load_default(size=26)
    d.rectangle((20, 20, 880, 600), outline='#777777', width=3)
    d.text((60, 70), 'EXEMPLO FICTÍCIO', fill='#333333', font=grande)
    d.text((60, 150), titulo, fill='#333333', font=medio)
    d.text((60, 210), 'Imagem criada para demonstração. Não é documento.', fill='#555555', font=medio)
    b = io.BytesIO()
    im.save(b, 'PNG')
    return b.getvalue()


async def criar(db, email):
    dossie = Dossie(area='trabalhista', cliente_nome=NOME, situacao=ATIVO, autorizado_em=datetime(2026, 7, 6, 12),
                    autorizacao_como='Autorização simulada para a demonstração', autorizacao_por=email,
                    demonstracao=True, criado_por=email)
    db.add(dossie)
    await db.flush()
    ids = []
    for i, (dia, tipo, natureza, rotulo, texto, fatos) in enumerate(ROTEIRO):
        r = RegistroDossie(dossie_id=dossie.id, origem='equipe', tipo=tipo, natureza=natureza, rotulo=rotulo, texto=texto,
                           recebido_em=datetime.fromisoformat(dia) + timedelta(hours=15, minutes=7 * i), analisado=True,
                           criado_por=email)
        db.add(r)
        await db.flush()
        ids.append(r.id)
        if tipo == 'imagem':
            guardar(r, _imagem(rotulo), 'exemplo.png')
        for cat, desc, trecho, data, precisao, pessoas, status in fatos:
            db.add(FatoDossie(dossie_id=dossie.id, registro_id=r.id, categoria=cat, descricao=desc, trecho=trecho,
                              data=data, precisao=precisao, pessoas=pessoas, status=status,
                              data_deduzida='Ontem' in texto or 'Hoje' in texto or 'sexta' in trecho,
                              provas='[%d]' % r.id if natureza == 'prova' else '[]',
                              decidido_por=email if status == 'confirmado' else ''))
    return dossie
