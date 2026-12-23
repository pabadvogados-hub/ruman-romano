# -*- coding: utf-8 -*-
"""Recepção (A7): descobre a área em no máximo duas perguntas e entrega ficha com area=<chave>.

Saídas que não passam pela IA (decididas em código, texto fixo):
  - golpe: pedido de código ou de pagamento. Alerta e vai para a equipe como urgente;
  - oi solto e áudio sem transcrição: pede o assunto por escrito;
  - engano (pessoa ou número errado) e fornecedor: encerra com gentileza.
Quando a área não aparece depois de duas perguntas, a conversa vai para uma pessoa.
O orquestrador (Hermes) troca para o agente da área assim que a ficha traz uma área válida.
"""
import re

from .. import nucleos as N
from ..whatsapp import guarda_juridica as G
from .base import AgenteSetor, DESQUALIFICADO, EM_TRIAGEM, HUMANO, limpo
from . import recesso
from .orquestrador import pistas

MAX_PERGUNTAS = 2
MOTIVO_SEM_AREA = 'area nao identificada em duas perguntas'

ALERTA_GOLPE = ('Atenção: o escritório não pede pagamento, PIX, código nem senha por mensagem, principalmente de '
                'número que não conhecemos. Não envie valores e não passe códigos. Se alguém disser que fala em nome '
                'do escritório, confirme pelos contatos que você já conhece antes de qualquer coisa. '
                'Já avisei a equipe sobre essa mensagem.')
TEXTO_OI = 'Oi! Aqui é o atendimento do escritório. Escreva em poucas palavras o assunto que precisa resolver.'
TEXTO_AUDIO = 'Não consegui ouvir o áudio por aqui. Escreva em poucas palavras o assunto que precisa resolver, por favor.'
TEXTO_ENGANO = 'Acho que sua mensagem chegou no número errado. Obrigado, pode desconsiderar este contato.'
TEXTO_FORNECEDOR = ('Obrigado pelo contato. Este canal atende pessoas que precisam de orientação jurídica, '
                    'então não temos como seguir por aqui.')
TEXTO_PASSAGEM = 'Vou passar sua mensagem para uma pessoa da equipe, que responde por aqui.'

_OI = re.compile(r'^(oi+|oie|ola|bom dia|boa tarde|boa noite|e ai|eai|opa|alo)(\s+tudo (bem|bom))?[\s!.,?]*$')
_AUDIO = re.compile(r'^\s*\[?\s*(audio|ptt|mensagem de voz)\s*\]?\s*$')
_CODIGO = re.compile(r'\b(codigo|senha|token)\b.{0,50}\b(sms|whatsapp|verificacao|recebeu|chegou|me (manda|envia|passa)'
                     r'|mande|envie|passe)\b|\b(me|nos) (manda|envia|passa|fala)\w*.{0,20}\b(codigo|senha|token)\b')
_PAGAMENTO = re.compile(r'\b(pix|transferencia|deposito|boleto)\b.{0,60}\b(manda|mande|envia|envie|faca|fazer|pague|'
                        r'pagar|liberar|liberacao|taxa)\b|\b(manda|mande|envia|envie|faca|pague)\w*.{0,30}\b'
                        r'(pix|transferencia|deposito|boleto)\b')
_FORNECEDOR = re.compile(r'\b(sou (o |a )?(representante|vendedor\w*|fornecedor)|fornecemos|nosso (software|sistema|'
                         r'servico|produto)s?|proposta comercial|parceria comercial|gostaria de oferecer|'
                         r'oferecer (nosso|nossa|meu|minha))\b')

SAIDAS = {
    'oi': (EM_TRIAGEM, 'primeira mensagem sem assunto', 'Aguardar o assunto por escrito'),
    'audio': (EM_TRIAGEM, 'áudio sem transcrição', 'Pedir o assunto por escrito'),
    'golpe': (HUMANO, 'possível golpe: pedido de código ou de pagamento', 'Equipe confere; não responder ao número'),
    'engano': (DESQUALIFICADO, 'mensagem de engano (pessoa ou número errado)', 'Encerrar com gentileza'),
    'fornecedor': (DESQUALIFICADO, 'fornecedor ou proposta comercial', 'Encerrar com gentileza'),
}
TEXTO_SAIDA = {'oi': TEXTO_OI, 'audio': TEXTO_AUDIO, 'golpe': ALERTA_GOLPE, 'engano': TEXTO_ENGANO,
               'fornecedor': TEXTO_FORNECEDOR}
SEM_AVISO_DE_RECESSO = ('golpe', 'engano', 'fornecedor')

ROTEIRO = """\
PERSONA: você é a recepção do escritório. Acolhe, descobre a área do assunto e passa para o agente certo.
Você NÃO é advogado: não explica direito, não diz se a pessoa tem razão, não fala de valores nem de prazos.

COMO DESCOBRIR A ÁREA: no máximo DUAS perguntas no total.
1. Na primeira, peça em uma frase o que aconteceu, com as palavras da pessoa.
2. Se ainda não ficou claro, na segunda pergunte entre as áreas: trabalho (empresa, demissão, horas extras, FGTS),
   INSS ou benefício negado, gravidez ou salário-maternidade, banco ou financiamento, alvará para viajar com menor.
Se depois da segunda pergunta ainda não ficou claro, NÃO pergunte mais: diga que uma pessoa da equipe assume.
Se a pessoa falar de mais de uma área, escolha a mais urgente (prisão, busca e apreensão, afastamento, prazo).
Pegue o nome quando puder e chame pelo nome.
"""

_DESCRICAO_AREAS = ('trabalhista (demissão, horas extras, FGTS, assédio, empresa, carteira); previdenciario (INSS, '
                    'aposentadoria, benefício negado, perícia, doença); maternidade (gravidez, salário-maternidade, '
                    'bebê); bancario (banco, financiamento, busca e apreensão, dívida com banco); alvara (alvará para '
                    'viajar com menor); imobiliario (quitação de imóvel financiado)')


def ultima_fala(historico):
    """Último texto do cliente; None se ele ainda não escreveu."""
    for h in reversed(historico or []):
        if h.get('role') == 'user':
            return h.get('content') or ''
    return None


def e_golpe(texto) -> bool:
    s = G._sa(texto)
    return bool(_CODIGO.search(s) or _PAGAMENTO.search(s))


def _saida_sem_ia(texto):
    """Saída decidida em código, antes de qualquer chamada à IA. '' = segue para a triagem."""
    if texto is None:
        return ''
    s = ' '.join(G._sa(texto).split())
    if e_golpe(s):
        return 'golpe'
    if _FORNECEDOR.search(s):
        return 'fornecedor'
    if _AUDIO.match(s) or not s:
        return 'audio'
    if _OI.match(s):
        return 'oi'
    return ''


def perguntas_feitas(historico) -> int:
    """Quantas vezes a recepção já fez pergunta (fala do assistente com '?')."""
    return sum(1 for h in historico or [] if h.get('role') == 'assistant' and '?' in (h.get('content') or ''))


def _area(ficha, historico):
    """Área válida: a que a IA anotou; se ela não anotou, a única área que aparece nas falas do cliente."""
    a = limpo(ficha.get('area')).lower()
    if a in N.NUCLEOS:
        return a
    falas = ' '.join(h.get('content', '') for h in historico or [] if h.get('role') == 'user')
    achadas = pistas(falas)
    return next(iter(achadas)) if len(achadas) == 1 else ''


def _r(resultado, motivo, proxima, urgente=False):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima}


class Recepcao(AgenteSetor):
    chave = 'recepcao'
    nome = 'Assistente da recepção'
    campos = {
        'area': 'chave da área, só se ficou claro pelo que a pessoa contou: ' + _DESCRICAO_AREAS
                + '. Vazio se não ficou claro',
        'saida': 'engano se a mensagem é de outra pessoa ou de número errado; fornecedor se é proposta comercial; '
                 'vazio nos demais casos',
    }
    roteiro = ROTEIRO
    documentos = ()

    def regras(self, ficha, historico):
        saida = limpo(ficha.get('saida')).lower()
        if saida in SAIDAS:
            resultado, motivo, proxima = SAIDAS[saida]
            return _r(resultado, motivo, proxima, urgente=saida == 'golpe')
        if _area(ficha, historico):
            return _r(EM_TRIAGEM, 'área identificada: %s' % _area(ficha, historico),
                      'Passar para o agente da área')
        if perguntas_feitas(historico) >= MAX_PERGUNTAS:
            return _r(HUMANO, MOTIVO_SEM_AREA, 'Uma pessoa da equipe assume a conversa')
        return _r(EM_TRIAGEM, 'área ainda não identificada', 'Fazer a próxima pergunta para descobrir a área')

    def responder(self, historico, pre_qualificado=False, dados_formulario=None, nome_cliente='', contexto=None):
        ultima = ultima_fala(historico)
        saida = _saida_sem_ia(ultima)
        if saida:
            d = self.decidir({'cliente': TEXTO_SAIDA[saida], 'rascunho': '', 'ficha': {'saida': saida},
                              'formato_ok': True}, historico, nome_cliente)
        else:
            d = super().responder(historico, pre_qualificado, dados_formulario, nome_cliente, contexto)
            if d['motivo'] == MOTIVO_SEM_AREA:
                d['enviar'] = TEXTO_PASSAGEM
        area = '' if saida or d['resultado'] != EM_TRIAGEM else _area(d['ficha'], historico)
        d['area'] = area
        if area:
            d['ficha']['area'] = area
            return d
        if saida in SEM_AVISO_DE_RECESSO:
            return d
        # Quem fica na recepção leva o aviso de recesso aqui; quem vai para a área, o orquestrador leva.
        return recesso.aplicar(d, recesso.chave_conversa(contexto, historico), ultima or '')


AGENTE = Recepcao()
