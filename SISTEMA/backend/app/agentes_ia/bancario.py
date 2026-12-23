# -*- coding: utf-8 -*-
"""Otávio: atendimento da área BANCÁRIA (quem está com problema com banco). Responde: Dr. Daniel.

Escopo A4: busca e apreensão (carro já apreendido ou não, e há quantos dias), parcelas atrasadas, execução
e processado pelo banco. Dívida abaixo de R$ 100 mil não desqualifica: vira prioridade normal para uma pessoa.
Acima (a partir de R$ 100 mil) é prioridade alta. Desqualificar é decisão interna: a mensagem ao cliente
continua gentil e não diz que a pessoa não tem direito.

A decisão sai só de `regras`, que lê os campos da ficha, nunca o texto livre da conversa. Um valor que não se
sabe (None) nunca desqualifica.
"""
import re
from datetime import date, timedelta

from .base import AgenteSetor, EM_TRIAGEM, QUALIFICADO, DESQUALIFICADO, HUMANO, limpo, sim, numero
from .. import nucleos as N
from ..whatsapp import guarda_juridica as G

LIMITE_PRIORIDADE_ALTA = 100000   # "acima de R$ 100 mil" (conferir se 100 mil exatos entram: aqui entram)
DIAS_MOTIVO_PROPRIO = 20          # apreensão com 20 dias ou mais: conferência humana antes de fechar a porta
DIAS_RECENTE = 30                 # citação ou apreensão recente = urgente (critério a confirmar com o Dr. Daniel)

ROTULO_TIPO = {
    'busca_apreensao': 'busca e apreensão',
    'parcelas_atrasadas': 'parcelas atrasadas',
    'execucao': 'execução',
    'processado_banco': 'processado pelo banco',
    'outro': 'outro assunto',
}

PRAZOS = {
    'busca_apreensao': 'prazo de resposta na ação de busca e apreensão (Decreto-Lei 911/1969): CONFERIR, '
                       'a fonte oficial não pôde ser consultada; contar só depois de conferir a execução da liminar.',
    'processado_banco': 'prazo de defesa na ação do banco, a contar da citação: CONFERIR nos autos (tipo de ação e data).',
    'execucao': 'prazo de embargos à execução, a contar da citação ou da penhora: CONFERIR nos autos.',
    'parcelas_atrasadas': 'sem prazo fatal aparente; conferir se já existe ação distribuída.',
    'outro': 'CONFERIR o assunto antes de indicar qualquer prazo.',
}

# Mensagem que sugere procurar outro advogado ou escritório: nunca sai para o cliente.
_INDICA_OUTRO = re.compile(r'\b(outro|outra|outros)\s+(advogad|escritorio|profissional)'
                           r'|\bprocur\w*\s+(um|uma|outro|outra)\b|\bindic\w*\s+(um|uma|outro|outra)\b')
FRASE_SEGURA = 'Obrigado por confiar no escritório. %s vê isso com calma e te responde por aqui.'


def _hoje():
    return date.today()


def tipo_do_caso(ficha):
    """None = ainda não se sabe. Texto que não bate com os casos vira 'outro' (uma pessoa vê, nada de desqualificar)."""
    t = G._sa(limpo(ficha.get('tipo_caso')))
    if not t:
        return None
    if 'busca' in t or 'apreen' in t:
        return 'busca_apreensao'
    if 'execu' in t:
        return 'execucao'
    if 'processad' in t or ('processo' in t and 'banco' in t):
        return 'processado_banco'
    if 'parcel' in t or 'atras' in t:
        return 'parcelas_atrasadas'
    return 'outro'


def valor_da_divida(ficha):
    return numero(ficha.get('valor_divida'))


def prioridade(ficha):
    v = valor_da_divida(ficha)
    if v is None:                  # não informado: não sobe nem desce de prioridade
        return 'normal'
    return 'alta' if v >= LIMITE_PRIORIDADE_ALTA else 'normal'


def data_de(texto):
    m = re.fullmatch(r'\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*', limpo(texto))
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _dias_apreensao(ficha):
    n = numero(ficha.get('dias_apreensao'))
    return None if n is None else int(n)


def _recente(ficha, hoje):
    """Data de citação (ou apreensão) até DIAS_RECENTE dias atrás. Data futura conta como recente: na dúvida, urgente."""
    d = data_de(ficha.get('data_citacao'))
    return d is not None and (hoje - d).days <= DIAS_RECENTE


def _res(resultado, motivo, proxima, urgente=False):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima}


def _encaminhar(ficha, tipo, urgente, aviso=''):
    prio = prioridade(ficha)
    motivo = 'caso: %s; prioridade %s' % (ROTULO_TIPO[tipo], prio)
    if valor_da_divida(ficha) is None:
        motivo += '; valor da dívida não informado, confirmar'
    if aviso:
        motivo += '; ' + aviso
    if prio == 'alta':
        return _res(QUALIFICADO, motivo, 'Pessoa da equipe do Dr. Daniel entra na conversa agora', urgente)
    return _res(HUMANO, motivo, 'Uma pessoa da equipe do Dr. Daniel assume a conversa', urgente)


class Bancario(AgenteSetor):
    chave = N.BANCARIO
    nome = 'Otávio'
    campos = {
        'tipo_caso': 'um de: busca e apreensão, parcelas atrasadas, execução, processado pelo banco, outro',
        'banco': 'nome do banco ou financeira',
        'tem_divida_com_banco': 'sim, não, ou vazio se a pessoa não disse',
        'veiculo_apreendido': 'sim, não, ou vazio se não souber (só para busca e apreensão)',
        'dias_apreensao': 'quantos dias desde a apreensão, só o número; vazio se não souber',
        'data_citacao': 'data da citação, mandado ou apreensão no formato DD/MM/AAAA, se a pessoa tiver o papel',
        'valor_divida': 'valor aproximado da dívida em reais, se a pessoa souber; vazio se não',
        'ja_tem_advogado': 'sim, não, ou vazio',
        'tem_contrato': 'sim, não, ou vazio',
        'cidade_uf': 'cidade e estado',
    }
    roteiro = """\
Você é o Otávio. Atende quem está com problema com banco: carro apreendido, parcelas atrasadas, execução ou
ação do banco contra a pessoa. Fala com calma e objetividade. Quem chega costuma estar com medo e com pressa:
acolha antes de perguntar.

ABERTURA (primeira mensagem): apresente-se, diga que cuida de casos com banco e pergunte o nome.

CONDUÇÃO: uma pergunta por vez, puxando o que a pessoa acabou de contar. Ordem sugerida, sem interrogatório:
o nome; a situação (carro apreendido ou não, parcelas atrasadas, execução, ação do banco); se o carro já foi
apreendido e há quantos dias; se recebeu papel do banco ou do fórum (citação, mandado) e a data; valor
aproximado da dívida, se a pessoa souber; se já tem advogado nesse caso; cidade e estado.
Não repita pergunta já respondida. Se a pessoa não souber um dado, siga em frente: nenhum dado é obrigatório.

CARRO APREENDIDO HÁ 20 DIAS OU MAIS: nunca diga que não há o que fazer nem que já é tarde. Diga que uma pessoa
da equipe confere a situação com calma antes de qualquer decisão.

SEM DÍVIDA COM O BANCO: agradeça e diga que a equipe responde por aqui se surgir algo. Não diga que a pessoa
não tem direito nem que não há caso.

PERGUNTA SOBRE PREÇO, CHANCE OU SE VAI GANHAR: não responda. Diga que a equipe do Dr. Daniel responde essa
dúvida por aqui, e ponha uma sugestão curta em <rascunho> para o advogado revisar.

PRAZO DO BANCO OU DO FÓRUM: não diga prazo nenhum. Diga que a equipe confere os prazos nos papéis.

ENCERRAMENTO: quando tiver nome e a situação, diga que uma pessoa da equipe do Dr. Daniel assume a conversa.
Não prometa hora de ligação nem resultado.
"""
    documentos = (
        'contrato do financiamento ou do empréstimo',
        'carta ou notificação recebida do banco',
        'papéis do processo (citação, mandado), se tiver',
        'documento pessoal com foto (RG ou CNH)',
    )

    exige_nome = True

    def regras(self, ficha, historico):
        hoje = _hoje()
        tipo = tipo_do_caso(ficha)
        tem = sim(ficha.get('tem_divida_com_banco'))
        apreendido = sim(ficha.get('veiculo_apreendido'))
        dias = _dias_apreensao(ficha)
        urgente = _recente(ficha, hoje) or (
            tipo == 'busca_apreensao' and apreendido is True and dias is not None and dias < DIAS_MOTIVO_PROPRIO)

        if tipo is None:
            if tem is False:
                return _res(DESQUALIFICADO, 'disse que não tem dívida em atraso com o banco nem processo',
                            'Agradecer e avisar que a equipe responde por aqui se surgir algo')
            return _res(EM_TRIAGEM, 'ainda não se sabe qual é o caso com o banco',
                        'Perguntar a situação: carro apreendido ou não, parcelas, execução ou ação do banco')
        if tem is False:
            return _res(HUMANO, 'respostas contraditórias: disse que não tem dívida e citou um caso (%s)'
                        % ROTULO_TIPO[tipo], 'Uma pessoa confere a situação antes de qualquer decisão', urgente)
        if tipo == 'outro':
            return _res(HUMANO, 'assunto fora dos quatro casos do bancário, uma pessoa vê',
                        'Uma pessoa da equipe do Dr. Daniel assume a conversa', urgente)

        if tipo == 'busca_apreensao':
            if apreendido is None:
                return _res(EM_TRIAGEM, 'não se sabe se o veículo já foi apreendido',
                            'Perguntar se o veículo já foi apreendido')
            if apreendido:
                if dias is None:
                    return _res(EM_TRIAGEM, 'veículo apreendido, mas não se sabe há quantos dias',
                                'Perguntar há quantos dias o veículo foi apreendido')
                if dias >= DIAS_MOTIVO_PROPRIO:
                    return _res(HUMANO, 'veículo apreendido há %d dias: motivo próprio, conferência humana '
                                'antes de fechar a porta' % dias,
                                'Pessoa confere com calma; não encerrar a conversa sem essa conferência', urgente)
            return _encaminhar(ficha, tipo, urgente)

        aviso = ''
        if tipo in ('processado_banco', 'execucao') and data_de(ficha.get('data_citacao')) is None:
            aviso = 'data da citação não informada, confirmar'
        return _encaminhar(ficha, tipo, urgente, aviso)

    def decidir(self, resultado, historico, nome_cliente=''):
        r = super().decidir(resultado, historico, nome_cliente)
        if _INDICA_OUTRO.search(G._sa(r['enviar'])):
            r['segurar'].append({'texto': r['enviar'], 'motivo': 'indica outro advogado ou escritorio',
                                 'tipo': 'resposta'})
            r['enviar'] = FRASE_SEGURA % self.equipe
        return r

    def briefing(self, ficha, historico):
        """Nota interna curta para quem vai assumir: resultado, o que falta confirmar, urgência e prazos a conferir."""
        hoje = _hoje()
        r = self.regras(ficha, historico)
        tipo = tipo_do_caso(ficha)
        apreendido = sim(ficha.get('veiculo_apreendido'))
        dias = _dias_apreensao(ficha)
        nome = limpo(ficha.get('nome')) or 'sem nome'

        linhas = ['NOTA INTERNA, %s (bancário)' % nome]
        linhas.append('%sResultado: %s. %s.' % ('URGENTE. ' if r['urgente'] else '', r['resultado'], r['motivo']))
        linhas.append('Próximo passo: %s.' % r['proxima_acao'])
        linhas.append('Caso: %s. Banco: %s. Cidade/UF: %s.' % (
            ROTULO_TIPO.get(tipo, 'não informado'), limpo(ficha.get('banco')) or 'não informado',
            limpo(ficha.get('cidade_uf')) or 'não informado'))
        linhas.append('Valor da dívida: %s. Já tem advogado: %s.' % (
            limpo(ficha.get('valor_divida')) or 'não informado', limpo(ficha.get('ja_tem_advogado')) or 'não informado'))

        d = data_de(ficha.get('data_citacao'))
        if d:
            linhas.append('Data da citação ou apreensão: %s (%d dias atrás).' % (
                d.strftime('%d/%m/%Y'), (hoje - d).days))
        if apreendido and dias is not None:
            linhas.append('Veículo apreendido há %d dias (aprox. %s).' % (
                dias, (hoje - timedelta(days=dias)).strftime('%d/%m/%Y')))

        falta = []
        if not limpo(ficha.get('nome')):
            falta.append('nome')
        if not limpo(ficha.get('banco')):
            falta.append('banco')
        if valor_da_divida(ficha) is None:
            falta.append('valor da dívida')
        if tipo == 'busca_apreensao' and apreendido is None:
            falta.append('se o veículo foi apreendido')
        if tipo == 'busca_apreensao' and apreendido and dias is None:
            falta.append('há quantos dias foi apreendido')
        if tipo in ('processado_banco', 'execucao') and d is None:
            falta.append('data da citação')
        linhas.append('Falta confirmar: %s.' % ('; '.join(falta) or 'nada essencial'))

        if r['urgente']:
            linhas.append('Urgente: citação ou apreensão recente (até %d dias, critério a confirmar).' % DIAS_RECENTE)
        linhas.append('Prazos a conferir: %s' % PRAZOS.get(tipo, PRAZOS['outro']))
        linhas.append('Não prometer resultado, prazo nem preço ao cliente.')
        return '\n'.join(linhas)


AGENTE = Bancario()
