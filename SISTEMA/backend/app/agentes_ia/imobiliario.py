# -*- coding: utf-8 -*-
"""Marcos: atendimento do IMOBILIÁRIO, quitação de imóvel financiado (A6 do escopo). Responde: Dr. Daniel.

Área da 2ª etapa (fev/mar de 2027): o módulo fica pronto e DESLIGADO em nucleos (ligado_padrao=False). Enquanto
estiver desligado, `responder` não chama a IA e não escreve nada ao cliente; o Hermes também não roteia para cá.
A decisão sai só de `regras`, que lê os campos da ficha.
"""
from .. import nucleos as N
from .base import AgenteSetor, DESQUALIFICADO, EM_TRIAGEM, HUMANO, QUALIFICADO, limpo, sim

ROTULO_LIGADO = 'NUCLEO_IMOBILIARIO_ON'


def _res(resultado, motivo, proxima_acao, urgente=False):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima_acao}


class Imobiliario(AgenteSetor):
    chave = N.IMOBILIARIO
    nome = 'Marcos'
    campos = {
        'imovel_financiado': 'sim se o imóvel foi comprado com financiamento bancário, não, ou vazio se não disse',
        'financiamento_quitado': 'sim se a pessoa já pagou tudo, não se ainda paga, ou vazio se não disse',
        'banco': 'nome do banco ou da financeira do financiamento',
        'ja_tem_advogado': 'sim, não, ou vazio se não disse',
        'cidade_uf': 'cidade e estado do imóvel ou de quem fala',
    }
    roteiro = """\
Você é o Marcos. Atende quem comprou imóvel financiado e quer quitar o financiamento com o banco. Fala com clareza
e calma: muita gente não sabe o que é quitação e tem medo de pagar de novo.

ABERTURA (primeira mensagem): apresente-se, diga que cuida de quitação de imóvel financiado e pergunte o nome.

CONDUÇÃO: uma pergunta por vez. Ordem sugerida: nome; se o imóvel foi comprado com financiamento; se o
financiamento já foi pago por inteiro ou ainda tem parcelas; o banco; se já tem advogado nesse caso; cidade e
estado. Se a pessoa não souber um dado, siga em frente.

PERGUNTA SOBRE PREÇO, CHANCE OU SE VAI CONSEGUIR: não responda. Diga que a equipe do Dr. Daniel responde essa
dúvida por aqui, e ponha uma sugestão curta em <rascunho> para o advogado revisar.

PRAZO DO BANCO OU DE CARTÓRIO: não diga prazo nenhum. Diga que a equipe confere os papéis.

SEM FINANCIAMENTO: agradeça e diga que a equipe responde por aqui se surgir algo. Não diga que a pessoa não
tem direito.

ENCERRAMENTO: quando tiver nome e a situação do financiamento, diga que uma pessoa da equipe do Dr. Daniel assume
a conversa. Não prometa hora de ligação nem resultado.
"""
    documentos = (
        'contrato do financiamento',
        'extrato ou comprovante de pagamento das parcelas, se tiver',
        'matrícula do imóvel, se tiver',
        'documento pessoal com foto (RG ou CNH)',
    )

    def regras(self, ficha, historico):
        financiado = sim(ficha.get('imovel_financiado'))
        if financiado is None:
            return _res(EM_TRIAGEM, 'ainda não se sabe se o imóvel é financiado',
                        'Perguntar se o imóvel foi comprado com financiamento')
        if financiado is False:
            return _res(DESQUALIFICADO, 'disse que o imóvel não é financiado',
                        'Agradecer e avisar que a equipe responde por aqui se surgir algo')
        if sim(ficha.get('ja_tem_advogado')):
            return _res(HUMANO, 'já tem advogado nesse caso',
                        'Uma pessoa da equipe do Dr. Daniel assume, sem falar com o advogado atual pelo robô')
        quitado = sim(ficha.get('financiamento_quitado'))
        if quitado is None:
            return _res(EM_TRIAGEM, 'financiado, mas não se sabe se já está quitado',
                        'Perguntar se o financiamento já foi pago por inteiro')
        if quitado is False:
            return _res(HUMANO, 'financiamento ainda em andamento: uma pessoa vê o saldo e o caso',
                        'Uma pessoa da equipe do Dr. Daniel assume a conversa')
        motivo = 'financiamento quitado: caso de quitação para conferir'
        if not limpo(ficha.get('banco')):
            motivo += '; banco não informado, confirmar'
        return _res(QUALIFICADO, motivo, 'Pessoa da equipe do Dr. Daniel entra na conversa')

    def decidir(self, resultado, historico, nome_cliente=''):
        return super().decidir(resultado, historico, nome_cliente)

    def responder(self, historico, pre_qualificado=False, dados_formulario=None, nome_cliente='', contexto=None):
        if not N.ligado(self.chave):
            return self._desligado(nome_cliente)
        return super().responder(historico, pre_qualificado, dados_formulario, nome_cliente, contexto)

    def _desligado(self, nome_cliente=''):
        """Área desligada: nada é enviado, nada vai à IA e o caso não é marcado como pronto."""
        return {'agente': self.chave, 'area': self.chave, 'enviar': '', 'segurar': [], 'pergunta': '',
                'ficha': {}, 'nome': nome_cliente, 'resumo': '', 'assunto': '', 'andamento': False,
                'pronto': False, 'resultado': EM_TRIAGEM,
                'motivo': 'área imobiliária desligada (%s)' % ROTULO_LIGADO,
                'urgente': False, 'proxima_acao': 'Nada: a área entra na 2ª etapa, fev/mar de 2027',
                'formato_ok': True}

    def briefing(self, ficha, historico):
        """Nota interna para quem assume: resultado, o que falta confirmar e o que ainda não está definido."""
        r = self.regras(ficha, historico)
        falta = []
        if not limpo(ficha.get('nome')):
            falta.append('nome')
        if sim(ficha.get('imovel_financiado')) is None:
            falta.append('se o imóvel é financiado')
        if sim(ficha.get('imovel_financiado')) and sim(ficha.get('financiamento_quitado')) is None:
            falta.append('se o financiamento já está quitado')
        if not limpo(ficha.get('banco')):
            falta.append('banco')
        return '\n'.join([
            'NOTA INTERNA, %s (imobiliário, quitação)' % (limpo(ficha.get('nome')) or 'sem nome'),
            '%sResultado: %s. %s.' % ('URGENTE. ' if r['urgente'] else '', r['resultado'], r['motivo']),
            'Próximo passo: %s.' % r['proxima_acao'],
            'Banco: %s. Cidade/UF: %s.' % (limpo(ficha.get('banco')) or 'não informado',
                                          limpo(ficha.get('cidade_uf')) or 'não informado'),
            'Falta confirmar: %s.' % ('; '.join(falta) or 'nada essencial'),
            'Pendente de definição pelo Dr. Daniel: o que a quitação inclui, documentos exigidos e prazos. '
            'Não prometer resultado, prazo nem preço ao cliente.',
        ])


AGENTE = Imobiliario()
