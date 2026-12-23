# -*- coding: utf-8 -*-
"""Cálculos por área (C4): trabalhista, bancário (revisional) e salário-maternidade.

Toda rota exige login. Nada é gravado nem enviado: a conta volta na resposta ou em .xlsx (?planilha=1).
Com origem='landing' (dados vindos da landing page) o resultado é só para a equipe e a mensagem ao cliente
não cita valor. Rotas são `def` porque a leitura da série SGS faz rede e não pode travar o loop.
"""
from datetime import date
from typing import Annotated, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, BeforeValidator, Field

from ..calculos_motor import bancario, maternidade, planilha, tabelas, trabalhista
from ..calculos_motor.base import ErroCalculo
from ..database import Usuario
from ..deps import usuario_atual

router = APIRouter(prefix='/api/calculos', tags=['calculos'])

MENSAGEM_LANDING = ('Recebemos as suas informações. A equipe do escritório vai analisar o seu caso e responder por aqui. '
                    'Esta conversa ainda não tem nenhum valor definido.')
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def _so_texto(v):
    if isinstance(v, (float, bool)):
        raise ValueError('envie o valor em texto, por exemplo "1500,00"')
    if isinstance(v, int):
        return str(v)
    return v


Dinheiro = Annotated[str, BeforeValidator(_so_texto)]
MODALIDADES = Literal['sem_justa_causa', 'rescisao_indireta', 'acordo_484a', 'pedido_demissao',
                      'termino_prazo', 'justa_causa']


class HoraExtraIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{2}/\d{4}$", max_length=7)
    horas: Dinheiro
    percentual: Literal[50, 100] = 50
    feriados: int = Field(0, ge=0, le=31)


class NoturnoIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{2}/\d{4}$", max_length=7)
    horas: Dinheiro


class IntrajornadaIn(BaseModel):
    dias: int = Field(0, ge=0, le=31)
    minutos_por_dia: Optional[Dinheiro] = None


class OutraVerbaIn(BaseModel):
    descricao: str = Field(max_length=120)
    valor: Dinheiro
    fgts: bool = False


class TrabalhistaIn(BaseModel):
    admissao: date
    saida: date
    modalidade: MODALIDADES
    salario: Dinheiro
    variaveis: Optional[Dinheiro] = None
    periculosidade: bool = False
    insalubridade_grau: Literal[0, 10, 20, 40] = 0
    ano_sm: Optional[int] = Field(None, ge=2000, le=2100)
    ferias_vencidas: int = Field(0, ge=0, le=10)
    divisor: int = Field(220, ge=100, le=250)
    horas_extras: List[HoraExtraIn] = Field(default_factory=list, max_length=60)
    noturnas: List[NoturnoIn] = Field(default_factory=list, max_length=60)
    intrajornada: Optional[IntrajornadaIn] = None
    outras_verbas: List[OutraVerbaIn] = Field(default_factory=list, max_length=20)
    fgts_depositado: Optional[Dinheiro] = None
    origem: Literal['interno', 'landing'] = 'interno'


class BancarioIn(BaseModel):
    valor_financiado: Dinheiro
    parcela: Dinheiro
    prazo: int = Field(ge=1, le=360)
    parcelas_pagas: int = Field(0, ge=0, le=360)
    tarifas_financiadas: Optional[Dinheiro] = None
    data_contrato: Optional[date] = None
    taxa_media_mensal_pct: Optional[Dinheiro] = None
    serie_sgs: Optional[int] = Field(None, gt=0)
    fonte_taxa: str = Field('', max_length=200)
    origem: Literal['interno', 'landing'] = 'interno'


CATEGORIAS = Literal['empregada', 'trabalhadora_avulsa', 'empregada_domestica', 'contribuinte_individual',
                     'facultativo', 'segurada_especial']


class MaternidadeIn(BaseModel):
    categoria: CATEGORIAS
    data_parto: Optional[date] = None
    data_inicio: Optional[date] = None
    adocao_idade_anos: Optional[int] = Field(None, ge=0, le=30)
    prorrogacao_empresa_cidada: bool = False
    remuneracao: Optional[Dinheiro] = None
    ultimo_salario: Optional[Dinheiro] = None
    salarios_contribuicao: List[Dinheiro] = Field(default_factory=list, max_length=12)
    ano: Optional[int] = Field(None, ge=2000, le=2100)
    origem: Literal['interno', 'landing'] = 'interno'


def _entregar(res, origem, com_planilha, nome):
    """JSON com o aviso de uso interno, ou .xlsx quando pedido."""
    if com_planilha:
        return Response(content=planilha.planilha_xlsx(res), media_type=XLSX,
                        headers={'Content-Disposition': 'attachment; filename="calculo-%s.xlsx"' % nome})
    res['origem'] = origem
    res['pode_mostrar_ao_cliente'] = False
    if origem == 'landing':
        res['mensagem_cliente'] = MENSAGEM_LANDING
    return res


def _falha(e):
    raise HTTPException(422, str(e))


@router.get('/tabelas')
def ver_tabelas(user: Usuario = Depends(usuario_atual)):
    """Valores de salário mínimo e teto do INSS com vigência, fonte e status de conferência."""
    return tabelas.resumo()


@router.post('/trabalhista')
def calcular_trabalhista(corpo: TrabalhistaIn, planilha_xlsx: bool = Query(False, alias='planilha'),
                         user: Usuario = Depends(usuario_atual)):
    try:
        res = trabalhista.calcular_rescisao(
            admissao=corpo.admissao, saida=corpo.saida, modalidade=corpo.modalidade, salario=corpo.salario,
            variaveis=corpo.variaveis, periculosidade=corpo.periculosidade,
            insalubridade_grau=corpo.insalubridade_grau, ano_sm=corpo.ano_sm,
            ferias_vencidas=corpo.ferias_vencidas, divisor=corpo.divisor,
            horas_extras=[h.model_dump() for h in corpo.horas_extras],
            noturnas=[n.model_dump() for n in corpo.noturnas],
            intrajornada=corpo.intrajornada.model_dump() if corpo.intrajornada else None,
            outras_verbas=[o.model_dump() for o in corpo.outras_verbas],
            fgts_depositado=corpo.fgts_depositado)
    except ErroCalculo as e:
        _falha(e)
    return _entregar(res, corpo.origem, planilha_xlsx, 'trabalhista')


@router.post('/bancario')
def calcular_bancario(corpo: BancarioIn, planilha_xlsx: bool = Query(False, alias='planilha'),
                      user: Usuario = Depends(usuario_atual)):
    taxa = corpo.taxa_media_mensal_pct
    fonte = corpo.fonte_taxa
    try:
        if taxa is None:
            if corpo.serie_sgs is None:
                raise HTTPException(422, 'Informe a taxa média do BCB ou o código da série SGS.')
            if corpo.data_contrato is None:
                raise HTTPException(422, 'Para ler a série SGS, informe a data da contratação.')
            lido = bancario.consultar_sgs(corpo.serie_sgs, corpo.data_contrato)
            taxa = str(lido['taxa_media_mensal_pct'])
            fonte = fonte or lido['fonte']
        res = bancario.calcular_revisional(
            valor_financiado=corpo.valor_financiado, parcela=corpo.parcela, prazo=corpo.prazo,
            taxa_media_mensal_pct=taxa, parcelas_pagas=corpo.parcelas_pagas, tarifas=corpo.tarifas_financiadas,
            fonte_taxa=fonte, data_contrato=corpo.data_contrato.isoformat() if corpo.data_contrato else None)
    except ErroCalculo as e:
        _falha(e)
    return _entregar(res, corpo.origem, planilha_xlsx, 'bancario')


@router.post('/maternidade')
def calcular_maternidade(corpo: MaternidadeIn, planilha_xlsx: bool = Query(False, alias='planilha'),
                         user: Usuario = Depends(usuario_atual)):
    try:
        res = maternidade.calcular_salario_maternidade(
            categoria=corpo.categoria, data_parto=corpo.data_parto, data_inicio=corpo.data_inicio,
            adocao_idade_anos=corpo.adocao_idade_anos,
            prorrogacao_empresa_cidada=corpo.prorrogacao_empresa_cidada, remuneracao=corpo.remuneracao,
            ultimo_salario=corpo.ultimo_salario, salarios_contribuicao=corpo.salarios_contribuicao, ano=corpo.ano)
    except ErroCalculo as e:
        _falha(e)
    return _entregar(res, corpo.origem, planilha_xlsx, 'maternidade')
