# -*- coding: utf-8 -*-
"""Classifica um documento pelo nome do arquivo e, se houver, pelo texto. Sem IA aqui: o que nao se reconhece
fica como 'nao_identificado' para uma pessoa classificar (a IA entra so como apoio, em servico.py)."""
import re
import unicodedata

# ordem importa: o primeiro tipo que casar ganha
REGRAS = [
    ('cnh', ['cnh', 'carteira nacional de habilitacao', 'habilitacao']),
    ('rg', ['rg', 'carteira de identidade', 'identidade']),
    ('cpf', ['cpf', 'cadastro de pessoa fisica']),
    ('ctps', ['ctps', 'carteira de trabalho', 'carteira profissional']),
    ('certidao_nascimento', ['certidao de nascimento', 'certidao nascimento']),
    ('comprovante_endereco', ['comprovante de endereco', 'comprovante endereco', 'conta de luz', 'conta de agua',
                              'fatura de energia']),
    ('contracheque', ['contracheque', 'holerite', 'folha de pagamento']),
    ('termo_rescisao', ['rescisao', 'trct']),
    ('laudo_medico', ['laudo', 'atestado', 'receita medica']),
    ('procuracao', ['procuracao']),
    ('contrato', ['contrato']),
    ('extrato_bancario', ['extrato']),
    ('notificacao', ['notificacao', 'intimacao', 'citacao']),
    ('print_conversa', ['print', 'captura de tela', 'screenshot', 'whatsapp']),
]


def normalizar(t):
    t = unicodedata.normalize('NFKD', t or '')
    t = ''.join(c for c in t if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', t.lower().replace('_', ' ').replace('-', ' ')).strip()


def _casa(texto, termos):
    for termo in termos:
        if re.search(r'(?<![a-z0-9])' + re.escape(termo) + r'(?![a-z0-9])', texto):
            return True
    return False


def classificar(nome='', texto=''):
    """-> {'tipo', 'confianca': alta|media|baixa, 'fonte': nome|texto|nenhuma}"""
    n = normalizar(nome)
    for tipo, termos in REGRAS:
        if _casa(n, termos):
            return {'tipo': tipo, 'confianca': 'alta', 'fonte': 'nome'}
    t = normalizar(texto)[:4000]
    for tipo, termos in REGRAS:
        if t and _casa(t, termos):
            return {'tipo': tipo, 'confianca': 'media', 'fonte': 'texto'}
    return {'tipo': 'nao_identificado', 'confianca': 'baixa', 'fonte': 'nenhuma'}


ROTULO = {
    'cnh': 'CNH', 'rg': 'RG', 'cpf': 'CPF', 'ctps': 'CTPS', 'certidao_nascimento': 'Certidao_Nascimento',
    'comprovante_endereco': 'Comprovante_Endereco', 'contracheque': 'Contracheque',
    'termo_rescisao': 'Termo_Rescisao', 'laudo_medico': 'Laudo_Medico', 'procuracao': 'Procuracao',
    'contrato': 'Contrato', 'extrato_bancario': 'Extrato', 'notificacao': 'Notificacao',
    'print_conversa': 'Prints', 'nao_identificado': 'Documento_a_classificar',
}


def rotulo(tipo):
    return ROTULO.get(tipo, 'Documento_a_classificar')
