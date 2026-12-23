# -*- coding: utf-8 -*-
"""Painel por área (D1), operação nova x anterior (D2) e relatório semanal (D3).

Divisão: regras, comercial e juridico são funções PURAS (listas de dicionários entram, listas saem),
testadas offline. leitura.py é a única parte que toca o banco. acesso.py decide o que cada pessoa vê.
Todo número é `len(lista)` da mesma lista que a tela abre: não existe contagem paralela.
"""
