# -*- coding: utf-8 -*-
"""Pós-venda (A8): atende quem já é cliente, só com o que já foi dito a ele.

Contexto que o orquestrador passa (chaves do dict `contexto`):
  - ultima_informacao: o que a equipe já disse ao cliente sobre o caso (única base da resposta);
  - data: data dessa informação;
  - processo: número do processo, se houver.

Regras de código, antes e depois da IA:
  - sem ultima_informacao: não chama a IA; diz que a equipe responde em até 24 h e chama gente;
  - pergunta sobre decisão, valor, prazo ou o que fazer: não chama a IA; vai para a equipe;
  - golpe (pedido de código ou pagamento): alerta e vai para a equipe como urgente;
  - a IA marcar que precisa da equipe, ou não marcar: a resposta da IA não sai, vai o texto da equipe.
"""
import re
import sqlite3

from ..whatsapp import guarda_juridica as G
from .base import AgenteSetor, EM_TRIAGEM, HUMANO, limpo, sim
from . import recesso
from .recepcao import ALERTA_GOLPE, e_golpe, ultima_fala

TEXTO_SEM_INFO = ('Essa informação ainda não está comigo. A equipe do escritório responde em até 24 horas, '
                  'por aqui mesmo.')
TEXTO_EQUIPE = 'Essa parte quem responde é a equipe do escritório, em até 24 horas, por aqui mesmo.'

# Perguntas que pedem interpretação: decisão, valor, prazo, o que fazer. Não passam pela IA.
SENSIVEL = re.compile(
    r'\b(decid\w*|decis\w*|sentenc\w*|juiz\w*|julg\w*|acordo|recurs\w*|ganh\w*|perd\w*|chance\w*|quanto|valor\w*|'
    r'receb\w*|devo|posso|honorari\w*|pagar|pagamento|boleto|multa\w*|indeniz\w*|vale a pena|'
    r'o que (eu )?(faco|devo|fazer)|prazo\w*|procedente|improcedente)\b')

ROTEIRO = """\
PERSONA: você atende quem JÁ É cliente do escritório. Tom acolhedor, rápido e simples.

BASE DA RESPOSTA: só a informação do CONTEXTO INTERNO "ultima_informacao" (é o que a equipe já disse ao cliente).
Não use outra fonte, não complete com o que você acha que acontece.

COMO RESPONDER:
- responda SÓ o que a pessoa perguntou, em uma ou duas frases simples;
- se a pergunta não está coberta pela ultima_informacao, precisa_equipe = sim e diga que a equipe responde em até 24 horas.

NUNCA:
- interpretar decisão, sentença, despacho, andamento novo ou o que ele significa;
- falar de valor, prazo, chance, o que a pessoa deve fazer, se deve pagar ou aceitar acordo;
- dizer que a equipe "vai ligar" (você não faz ligação).

Ao final de toda resposta, se a pessoa pedir código, senha ou pagamento, lembre que o escritório não pede isso por mensagem.
"""


class Clientes(AgenteSetor):
    chave = 'clientes'
    nome = 'Assistente de clientes'
    campos = {
        'precisa_equipe': 'sim se a pergunta pede interpretação, decisão, valor, prazo, o que fazer, ou se a resposta '
                          'não está na ultima_informacao; não se a resposta está nela',
        'motivo_equipe': 'uma frase curta do motivo, se precisa da equipe (vazio se não precisa)',
    }
    roteiro = ROTEIRO
    documentos = ()

    def regras(self, ficha, historico):
        if sim(ficha.get('precisa_equipe')) is not False:
            urgente = sim(ficha.get('urgente_equipe')) is True
            return {'resultado': HUMANO, 'motivo': limpo(ficha.get('motivo_equipe')) or 'pergunta fora da última informação',
                    'urgente': urgente, 'proxima_acao': 'Equipe responde ao cliente em até 24 horas'}
        return {'resultado': EM_TRIAGEM, 'motivo': 'respondida com a última informação já passada ao cliente',
                'urgente': False, 'proxima_acao': 'Nenhuma ação: cliente respondido'}

    def _equipe(self, texto, historico, nome_cliente, motivo, urgente=False):
        ficha = {'precisa_equipe': 'sim', 'motivo_equipe': motivo, 'urgente_equipe': 'sim' if urgente else 'nao'}
        return self.decidir({'cliente': texto, 'rascunho': '', 'ficha': ficha, 'formato_ok': True},
                            historico, nome_cliente)

    def responder(self, historico, pre_qualificado=False, dados_formulario=None, nome_cliente='', contexto=None):
        ctx = dict(contexto or {})
        fala = ultima_fala(historico) or ''
        if e_golpe(fala):
            return self._equipe(ALERTA_GOLPE, historico, nome_cliente, 'possível golpe: pedido de código ou pagamento',
                                urgente=True)
        if not limpo(ctx.get('ultima_informacao')):
            d = self._equipe(TEXTO_SEM_INFO, historico, nome_cliente, 'sem informação registrada para este cliente')
        elif SENSIVEL.search(G._sa(fala)):
            d = self._equipe(TEXTO_EQUIPE, historico, nome_cliente, 'pergunta sobre decisão, valor, prazo ou o que fazer')
        else:
            d = super().responder(historico, pre_qualificado, dados_formulario, nome_cliente, ctx)
            if d['resultado'] == HUMANO:
                d['enviar'] = TEXTO_EQUIPE
        return recesso.aplicar(d, recesso.chave_conversa(contexto, historico), fala)


SQL_SEM_RESPOSTA = """
SELECT d.conversa_ref, d.criado_em, d.motivo, d.area
FROM agentes_ia_decisoes d
JOIN (SELECT conversa_ref, MAX(id) AS ult FROM agentes_ia_decisoes
      WHERE agente = 'clientes' AND conversa_ref <> '' GROUP BY conversa_ref) u ON d.id = u.ult
WHERE d.resultado = ? AND julianday(d.criado_em) <= julianday('now', ?)
ORDER BY d.criado_em
"""


def sem_resposta(db_path, horas=24):
    """Clientes que chamaram a equipe e cuja última mensagem está sem retorno há `horas` horas ou mais.

    Lê a tabela de decisões do orquestrador (`agentes_ia_decisoes`), só leitura. Mais antigos primeiro.
    Sem a tabela (banco novo), devolve lista vazia. Não traz texto de cliente, só o id da conversa.
    """
    con = sqlite3.connect(str(db_path))
    try:
        existe = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='agentes_ia_decisoes'").fetchone()
        if not existe:
            return []
        linhas = con.execute(SQL_SEM_RESPOSTA, (HUMANO, '-%d hours' % int(horas))).fetchall()
    finally:
        con.close()
    return [{'conversa_ref': ref, 'desde': criado, 'motivo': motivo or '', 'area': area or ''}
            for ref, criado, motivo, area in linhas]


AGENTE = Clientes()
