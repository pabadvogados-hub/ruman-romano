# -*- coding: utf-8 -*-
"""Helena: atendimento do ALVARÁ PARA MENORES (A5 do escopo). Responde: Dr. Daniel.

O produto ainda não tem escopo fechado nas transcrições (o que o alvará cobre, documentos e prazos). Por isso o
robô faz só a triagem mínima e uma pessoa conduz o caso. Nenhuma regra aqui diz se o caso tem ou não cabimento.
A decisão sai só de `regras`, que lê os campos da ficha, nunca o texto livre da conversa.
"""
import re

from .. import nucleos as N
from .base import AgenteSetor, EM_TRIAGEM, HUMANO, limpo, sim, numero

IDADE_MAXIMA_MENOR = 18          # o produto é para menor de 18 anos

# Mensagem que sugere procurar outro advogado ou escritório: nunca sai para o cliente.
_INDICA_OUTRO = re.compile(r'\b(outro|outra|outros)\s+(advogad|escritorio|profissional)'
                           r'|\bprocur\w*\s+(um|uma|outro|outra)\b|\bindic\w*\s+(um|uma|outro|outra)\b')
FRASE_SEGURA = 'Obrigado por confiar no escritório. %s vê isso com calma e te responde por aqui.'


def idade_do_menor(ficha):
    """Anos completos. 0 é válido (bebê). Vazio, negativo ou acima de 120 -> None (a triagem pergunta de novo)."""
    n = numero(ficha.get('idade_menor'))
    if n is None or n < 0 or n > 120:
        return None
    return int(n)


def _res(resultado, motivo, proxima_acao, urgente=False):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima_acao}


class Alvara(AgenteSetor):
    chave = N.ALVARA
    nome = 'Helena'
    campos = {
        'idade_menor': 'idade do menor em anos completos (0 se for bebê); vazio se a pessoa não disse',
        'finalidade': 'para que a pessoa precisa do alvará, em poucas palavras; vazio se não disse',
        'ja_tem_advogado': 'sim, não, ou vazio se não disse',
        'ja_tem_processo': 'sim se já existe processo ou pedido na Justiça, não, ou vazio se não souber',
        'cidade_uf': 'cidade e estado',
    }
    roteiro = """\
Você é a Helena. Atende famílias que precisam de alvará para menor de idade. Fala com acolhimento e objetividade:
quem chega costuma estar preocupado com a criança ou o adolescente. Acolha antes de perguntar.

ABERTURA (primeira mensagem): apresente-se, diga que cuida dos pedidos de alvará para menor e pergunte o nome.

CONDUÇÃO: uma pergunta por vez. Ordem sugerida, sem interrogatório: nome de quem fala; idade do menor em anos
completos (0 se for bebê); para que precisa do alvará; se já tem advogado nesse caso; se já existe processo na
Justiça; cidade e estado. Não pergunte o nome completo nem outros dados do menor além da idade.
Se a pessoa não souber um dado, siga em frente.

PERGUNTA SOBRE PREÇO, CHANCE OU SE VAI CONSEGUIR: não responda. Diga que a equipe do Dr. Daniel responde essa
dúvida por aqui, e ponha uma sugestão curta em <rascunho> para o advogado revisar.

PRAZO DA JUSTIÇA: não diga prazo nenhum. Diga que a equipe confere os prazos.

ENCERRAMENTO: quando tiver nome, idade do menor e para que é o alvará, diga que uma pessoa da equipe do
Dr. Daniel assume a conversa. Não prometa hora de ligação nem resultado.
"""
    documentos = (
        'documento com foto de quem fala (RG ou CNH)',
        'certidão de nascimento do menor',
        'papéis do processo, se já existir',
    )

    def regras(self, ficha, historico):
        idade = idade_do_menor(ficha)
        if idade is None:
            return _res(EM_TRIAGEM, 'ainda não se sabe a idade do menor',
                        'Perguntar a idade do menor, em anos completos')
        if idade >= IDADE_MAXIMA_MENOR:
            return _res(HUMANO, 'idade de %d anos: fora do produto de alvará para menor, uma pessoa confere' % idade,
                        'Uma pessoa da equipe do Dr. Daniel confere o caso')
        if sim(ficha.get('ja_tem_advogado')):
            return _res(HUMANO, 'já tem advogado nesse caso',
                        'Uma pessoa da equipe do Dr. Daniel assume, sem falar com o advogado atual pelo robô')
        if not limpo(ficha.get('finalidade')):
            return _res(EM_TRIAGEM, 'ainda não se sabe para que é o alvará',
                        'Perguntar para que a pessoa precisa do alvará')
        motivo = ('alvará para menor de %d anos; o escopo do produto ainda está a confirmar com o Dr. Daniel'
                  % idade)
        if sim(ficha.get('ja_tem_processo')):
            motivo += '; já existe processo, conferir'
        return _res(HUMANO, motivo, 'Uma pessoa da equipe do Dr. Daniel assume a conversa')

    def decidir(self, resultado, historico, nome_cliente=''):
        r = super().decidir(resultado, historico, nome_cliente)
        if _INDICA_OUTRO.search(r['enviar'].lower()):
            r['segurar'].append({'texto': r['enviar'], 'motivo': 'indica outro advogado ou escritorio',
                                 'tipo': 'resposta'})
            r['enviar'] = FRASE_SEGURA % self.equipe
        return r

    def briefing(self, ficha, historico):
        """Nota interna para quem assume: resultado, o que falta confirmar e o que ainda não está definido."""
        r = self.regras(ficha, historico)
        idade = idade_do_menor(ficha)
        falta = []
        if not limpo(ficha.get('nome')):
            falta.append('nome de quem fala')
        if idade is None:
            falta.append('idade do menor')
        if not limpo(ficha.get('finalidade')):
            falta.append('para que é o alvará')
        if sim(ficha.get('ja_tem_advogado')) is None:
            falta.append('se já tem advogado')
        if sim(ficha.get('ja_tem_processo')) is None:
            falta.append('se já existe processo')
        if not limpo(ficha.get('cidade_uf')):
            falta.append('cidade e estado')
        return '\n'.join([
            'NOTA INTERNA, %s (alvará para menor)' % (limpo(ficha.get('nome')) or 'sem nome'),
            '%sResultado: %s. %s.' % ('URGENTE. ' if r['urgente'] else '', r['resultado'], r['motivo']),
            'Próximo passo: %s.' % r['proxima_acao'],
            'Idade do menor: %s. Para que é o alvará: %s.' % (
                idade if idade is not None else 'não informada', limpo(ficha.get('finalidade')) or 'não informado'),
            'Falta confirmar: %s.' % ('; '.join(falta) or 'nada essencial'),
            'Pendente de definição pelo Dr. Daniel: o que o alvará cobre, documentos exigidos e prazos. '
            'Não prometer resultado, prazo nem preço ao cliente.',
        ])


AGENTE = Alvara()
