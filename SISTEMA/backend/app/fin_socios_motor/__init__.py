# -*- coding: utf-8 -*-
"""FINANCEIRO POR SÓCIO (ESCOPO D4): dois Asaas (um por sócio), ZapSign com reserva por sócio,
régua de cobrança com aprovação humana e lista de não cobrar. Só os dois sócios acessam.

Módulos:
  contas.py     qual Asaas serve cada área (nucleos.socio_da_area) e se está conectado
  regua.py      lógica pura da régua: etapa do dia, quem já pagou, quem não cobrar
  modelos.py    tabelas próprias (rascunhos, itens da régua, não cobrar)
  servico.py    o que fala com o Asaas e grava no banco; nada sai sem aprovação humana

Cobrança nunca nasce direto: contrato assinado abre um RASCUNHO; uma pessoa aprova; só então a
cobrança é emitida, sempre na conta do sócio da área.
"""
