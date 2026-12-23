# -*- coding: utf-8 -*-
"""Lívia, agente do salário-maternidade (A1 do escopo combinado).

É a única área que anda sem gente até a coleta de documentos. A regra de negócio fica em regras(), que lê só
os campos da ficha: o que a pessoa escreve no chat não muda a decisão.

Decisões combinadas com a Dra. Elaine:
  - gestante desempregada qualifica e segue pedindo os documentos;
  - gestante CLT só segue se também for MEI; CLT sem MEI desqualifica;
  - bebê já nascido: pede a CTPS e uma pessoa analisa (carência é análise humana);
  - adoção, perda na gestação, menor de 18 anos e o que não cabe no fluxo: uma pessoa conduz.
Nada aqui fala de prazo, valor ou carência. Dado que não se sabe (None) nunca desqualifica.
"""
import re

from .. import nucleos as N
from ..whatsapp import guarda_juridica as G
from .base import AgenteSetor, DESQUALIFICADO, EM_TRIAGEM, HUMANO, QUALIFICADO, limpo, numero

IDADE_MINIMA = 18
TIPOS = ('gravida', 'bebe_nascido', 'adocao', 'perda_gestacional', 'outro')

_INCERTO = re.compile(r'\b(nao sei|nao lembro|nao tenho certeza|nao sabe|talvez|acho que|depende|sei la)\b')
_NEGA = re.compile(r'\b(nao|nunca|nem|jamais)\b')
_AFIRMA = re.compile(r'\b(sim|sou|tenho|estou|trabalho|fui|isso|positivo|claro)\b')
_PERDA = re.compile(r'perda|aborto|natimorto|sem vida|perdi')
_ADOCAO = re.compile(r'adot|adoc|guarda')
_BEBE = re.compile(r'nasceu|nascid|pos.?parto|ja tive')
_GRAVIDA = re.compile(r'grav|gestan|barriga|para nascer|vai nascer|previs')
# o que a mensagem de desqualificação nunca pode dizer (texto sem acento, em minúsculas)
_NAO_PODE_DIZER = re.compile(r'outr[oa] advogad|nao tem direito|sem direito|nao ha direito|nao se enquadra|'
                             r'procure|vou ligar|vai ligar|ligar agora|nao e possivel|nao tem como')


def resposta(v):
    """True / False / None. Em dúvida (nao sei, talvez, vazio) é None: nunca vira sim nem não."""
    t = G._sa(limpo(v))
    if not t or _INCERTO.search(t):
        return None
    nega, afirma = _NEGA.search(t), _AFIRMA.search(t)
    if nega and (not afirma or nega.start() < afirma.start()):
        return False
    if afirma:
        return True
    return None


def idade(v):
    """'17 anos' -> 17 ; sem número, zero ou acima de 120 -> None."""
    n = numero(v)
    if n is None or n <= 0 or n > 120:
        return None
    return int(n)


def tipo(v):
    """Um dos TIPOS. Texto que não diz nada -> None (a triagem pergunta de novo)."""
    t = G._sa(limpo(v))
    if not t or _INCERTO.search(t):
        return None
    if t in TIPOS:
        return t
    if _PERDA.search(t):
        return 'perda_gestacional'
    if _ADOCAO.search(t):
        return 'adocao'
    if _BEBE.search(t):
        return 'bebe_nascido'
    if _GRAVIDA.search(t):
        return 'gravida'
    return 'outro'


def _r(resultado, motivo, proxima_acao, urgente=False):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima_acao}


DOC_RX = re.compile(r'\b(documento\w*|foto\w*|rg|cpf|cnh|ctps|carteira de trabalho|cartao|comprovante|certidao|trct)\b')
CTPS_RX = re.compile(r'\b(ctps|carteira de trabalho|carteira)\b')
PEDIDO_CTPS = ('Obrigada por me contar. Para seguir, pode me mandar a foto da sua carteira de trabalho (CTPS), '
               'nas páginas dos registros? Uma pessoa da equipe continua a conversa por aqui.')
# pergunta que a Lívia faz para cada item que falta, na ordem da conversa (começo do texto de _faltam)
PERGUNTA_POR_FALTA = (
    ('tipo do caso', 'Você está grávida ou o bebê já nasceu?'),
    ('idade', 'Quantos anos você tem?'),
    ('se está desempregada', 'Hoje você está trabalhando ou está desempregada?'),
    ('se trabalha de carteira hoje', 'Você trabalha hoje de carteira assinada?'),
    ('se é MEI', 'Você tem MEI, com CNPJ ativo?'),
    ('se já trabalhou de carteira', 'Antes do parto você trabalhou de carteira assinada?'),
    ('data do parto', 'Qual é a data prevista do parto, ou o mês aproximado?'),
)


class AgenteMaternidade(AgenteSetor):
    chave = N.MATERNIDADE
    nome = 'Lívia'
    campos = {
        'tipo_caso': 'grávida, bebe_nascido, adocao, perda_gestacional ou outro (só um destes valores)',
        'idade': 'número, em anos',
        'desempregada': 'sim, não ou vazio (não tem emprego agora)',
        'trabalha_de_carteira_hoje': 'sim, não ou vazio (trabalha agora com carteira assinada, CLT)',
        'mei': 'sim, não ou vazio (é MEI, com CNPJ ativo)',
        'ja_trabalhou_de_carteira': 'sim, não ou vazio (para bebê já nascido: já teve carteira assinada)',
        'data_parto': 'data ou mês do parto ou da previsão; só anote, nunca faça conta de prazo',
    }
    roteiro = """\
Você é a Lívia, do atendimento de salário-maternidade. Quem chega aqui pode estar grávida, ter acabado de ter
bebê, estar em processo de adoção ou ter passado por uma perda. Muitas estão cansadas e com medo: seja calma,
delicada e ágil. Pode usar o nome da pessoa assim que souber.

ABERTURA (só na primeira mensagem): "Oi, tudo bem? Aqui é a Lívia, do atendimento do escritório. Me conta: você
está grávida ou o bebê já nasceu?"

CONDUÇÃO: uma pergunta por vez, puxando o que a pessoa acabou de contar. Não repita o que já foi respondido.
Se a pessoa contar algo difícil, acolha antes de perguntar.

ORDEM DAS PERGUNTAS (só o que ainda falta). NÃO pule passo e NÃO peça documento antes de tudo isto:
1. tipo do caso: grávida, bebê já nascido, adoção ou perda na gestação;
2. idade (precisa saber se é maior de 18 anos);
3. "Hoje você está trabalhando de carteira assinada, ou está desempregada?" (pergunte exatamente assim);
4. para grávida: "Você tem MEI, com CNPJ ativo?" (só depois do passo 3 estar respondido; bebê já nascido não tem essa pergunta);
5. para bebê já nascido: "Antes do parto você trabalhou de carteira assinada?" e, depois, a data do parto (só anote);
6. data do parto ou previsão (só anote).
Documentos só entram depois da triagem completa, e um de cada vez.

ADOÇÃO OU PERDA: não faça perguntas de triagem. Acolha com palavras simples, diga que uma pessoa da equipe vai
conversar com ela por aqui, com calma, e pare de perguntar.
MENOR DE 18 ANOS: diga com carinho que a equipe precisa conversar com um responsável e passe para uma pessoa.

GRÁVIDA DESEMPREGADA, com os dados confirmados: diga que já tem o que precisa para seguir e peça os documentos
da lista DOCUMENTOS, um de cada vez.
BEBÊ JÁ NASCIDO: peça a carteira de trabalho (CTPS) e diga que uma pessoa da equipe analisa com ela.
Quando o caso for para uma pessoa, diga que ela continua a conversa por aqui.

Se o caso não seguir pelo robô, nunca diga que a pessoa não se encaixa. A mensagem é de agradecimento e que a
equipe responde por aqui.

PRAZO E VALOR: se perguntarem até quando podem pedir o benefício, quanto vão receber ou se têm direito, diga que a
equipe confere o caso de cada pessoa e responde por aqui. Não dê número de dias, data, valor nem chance.
"""
    documentos = (
        'documento com foto (RG ou CNH)',
        'CPF',
        'carteira de trabalho (CTPS), as páginas com os registros',
        'cartão do pré-natal ou exame com a data prevista do parto',
        'certidão de nascimento do bebê, se já nasceu',
        'comprovante de desligamento da última empresa (TRCT ou carta de demissão), se tiver',
        'documentos de MEI (certificado do MEI e comprovantes do DAS pagos), se for MEI',
    )

    # ---------------------------------------------------------- decisão
    def gate_nome(self, r, ficha):
        # só o caminho de triagem (gravida e bebe ja nascido) pede o nome antes; adoção, perda e menor vão na hora
        if tipo(ficha.get('tipo_caso')) in ('gravida', 'bebe_nascido'):
            return self.sem_nome_nao_passa(r, ficha)
        return r

    def regras(self, ficha, historico):
        tipo_caso = tipo(ficha.get('tipo_caso'))
        idade_ = idade(ficha.get('idade'))
        if idade_ is not None and idade_ < IDADE_MINIMA:
            return _r(HUMANO, 'menor de 18 anos: a conversa precisa de um responsável', 'Uma pessoa assume a conversa')
        if tipo_caso is None:
            return _r(EM_TRIAGEM, 'tipo do caso ainda não informado', 'Perguntar se está grávida ou se o bebê nasceu')
        if tipo_caso == 'perda_gestacional':
            return _r(HUMANO, 'perda na gestação: uma pessoa acolhe, sem triagem automática',
                      'Uma pessoa da equipe assume com cuidado', urgente=True)
        if tipo_caso == 'adocao':
            return _r(HUMANO, 'adoção: fora da triagem automática, uma pessoa conduz', 'Uma pessoa da equipe assume')
        if tipo_caso == 'outro':
            return _r(HUMANO, 'não é gravidez, bebê já nascido, adoção nem perda: uma pessoa confere',
                      'Uma pessoa da equipe assume')
        if tipo_caso == 'bebe_nascido':
            trabalhou = resposta(ficha.get('ja_trabalhou_de_carteira'))
            if trabalhou is None:
                return _r(EM_TRIAGEM, 'bebê já nascido: falta saber se já trabalhou de carteira assinada',
                          'Perguntar se já trabalhou de carteira assinada')
            if trabalhou is False:
                return _r(HUMANO, 'bebê já nascido sem carteira assinada: uma pessoa confere a situação',
                          'Uma pessoa da equipe assume a conversa')
            return _r(HUMANO, 'bebê já nascido e trabalhou de carteira: pedir a CTPS e a equipe confere o período '
                      'de contribuição', 'Pedir a CTPS; uma pessoa analisa com a cliente')
        return self._gravida(ficha, idade_)

    def _gravida(self, ficha, idade_):
        clt = resposta(ficha.get('trabalha_de_carteira_hoje'))
        mei = resposta(ficha.get('mei'))
        desemp = resposta(ficha.get('desempregada'))
        if idade_ is None:
            return _r(EM_TRIAGEM, 'idade ainda não informada', 'Perguntar a idade')
        if clt and desemp:
            return _r(HUMANO, 'as respostas se contradizem: trabalha de carteira e está desempregada',
                      'Uma pessoa confirma a situação de trabalho')
        if clt:
            if mei:
                return _r(QUALIFICADO, 'gestante CLT com MEI: segue pela regra da casa; a equipe confirma o MEI',
                          'Pedir os documentos, um de cada vez')
            if mei is False:
                return _r(DESQUALIFICADO, 'gestante CLT sem MEI', 'Registrar o motivo para a equipe')
            return _r(EM_TRIAGEM, 'gestante CLT: falta saber se também é MEI', 'Perguntar se é MEI')
        if mei:
            if clt is None and desemp is not True:
                return _r(EM_TRIAGEM, 'MEI: falta saber se também trabalha de carteira',
                          'Perguntar se trabalha de carteira')
            return _r(HUMANO, 'MEI sem carteira: a equipe confere a situação como MEI', 'Uma pessoa analisa')
        if desemp and clt is False and mei is False:
            return _r(QUALIFICADO, 'gestante desempregada, sem carteira e sem MEI', 'Pedir os documentos, um de cada vez')
        if desemp is False and clt is False and mei is False:
            return _r(HUMANO, 'trabalha por conta própria sem MEI: a equipe confere a situação',
                      'Uma pessoa analisa')
        falta = [rot for rot, v in (('se está desempregada', desemp), ('se trabalha de carteira', clt),
                                    ('se é MEI', mei)) if v is None]
        return _r(EM_TRIAGEM, 'falta confirmar: ' + ', '.join(falta), 'Perguntar ' + falta[0])

    # ---------------------------------------------------------- mensagens e nota interna
    def _msg_desqualificado(self):
        return 'Obrigada por me contar. Já deixei o seu caso anotado para %s, que confere tudo e responde por aqui.' \
            % self.equipe

    def _msg_humano(self, ficha):
        if tipo(ficha.get('tipo_caso')) == 'perda_gestacional':
            return 'Sinto muito por tudo isso. Vou passar para %s, que vai falar com você por aqui, com calma.' \
                % self.equipe
        return 'Obrigada por me contar. Já passei o seu caso para %s, que fala com você por aqui.' % self.equipe

    def decidir(self, resultado, historico, nome_cliente=''):
        d = super().decidir(resultado, historico, nome_cliente)
        if not d['formato_ok']:
            return d                      # sem IA, nada é enviado: silêncio com aviso
        if d['resultado'] == EM_TRIAGEM and d['enviar'] and DOC_RX.search(G._sa(d['enviar'])):
            # documento só depois da triagem: a fala vai para a pergunta que ainda falta (a outra fica na nota)
            pergunta = self._proxima_pergunta(d['ficha'])
            if pergunta:
                d['segurar'].append({'texto': d['enviar'], 'motivo': 'pediu documento antes da triagem',
                                     'tipo': 'rascunho'})
                d['enviar'] = pergunta
        if (d['resultado'] == HUMANO and tipo(d['ficha'].get('tipo_caso')) == 'bebe_nascido'
                and resposta(d['ficha'].get('ja_trabalhou_de_carteira')) is True
                and not CTPS_RX.search(G._sa(d['enviar'] or ''))):
            d['enviar'] = PEDIDO_CTPS
        pronta = {DESQUALIFICADO: self._msg_desqualificado(), HUMANO: self._msg_humano(d['ficha'])}.get(d['resultado'])
        if pronta is None:
            return d
        if not d['enviar']:
            d['enviar'] = pronta
        elif d['resultado'] == DESQUALIFICADO and '?' in d['enviar']:
            # desqualificada não segue perguntando: a fala de encerramento vai para a fila e sai a padrão
            d['segurar'].append({'texto': d['enviar'], 'motivo': 'desqualificada com pergunta: encerra com a padrão',
                                 'tipo': 'rascunho'})
            d['enviar'] = pronta
        elif d['resultado'] == DESQUALIFICADO and _NAO_PODE_DIZER.search(G._sa(d['enviar'])):
            d['segurar'].append({'texto': d['enviar'], 'motivo': 'mensagem de desqualificação dizia algo proibido',
                                 'tipo': 'resposta'})
            d['enviar'] = pronta
        return d

    def _proxima_pergunta(self, ficha):
        falta = self._faltam(ficha)
        for inicio, pergunta in PERGUNTA_POR_FALTA:
            if falta and falta[0].startswith(inicio):
                return pergunta
        return ''

    def _faltam(self, ficha):
        tipo_caso = tipo(ficha.get('tipo_caso'))
        falta = []
        if tipo_caso is None:
            falta.append('tipo do caso (grávida, bebê já nascido, adoção ou perda)')
        if idade(ficha.get('idade')) is None:
            falta.append('idade')
        if tipo_caso == 'gravida':
            for rot, chave in (('se está desempregada', 'desempregada'),
                               ('se trabalha de carteira hoje', 'trabalha_de_carteira_hoje'),
                               ('se é MEI', 'mei')):
                if resposta(ficha.get(chave)) is None:
                    falta.append(rot)
        if tipo_caso == 'bebe_nascido' and resposta(ficha.get('ja_trabalhou_de_carteira')) is None:
            falta.append('se já trabalhou de carteira assinada (pedir a CTPS)')
        if tipo_caso in ('gravida', 'bebe_nascido') and not limpo(ficha.get('data_parto')):
            falta.append('data do parto ou previsão')
        return falta

    def briefing(self, ficha, historico):
        """Nota interna para quem assume: situação, o que falta confirmar e o que é urgente."""
        r = self.regras(ficha, historico)
        situacao = ('URGENTE. ' if r['urgente'] else '') + r['motivo']
        falta = self._faltam(ficha)
        return '\n'.join([
            'SALÁRIO-MATERNIDADE: %s' % (ficha.get('nome') or 'nome não informado'),
            'Resultado do robô: %s' % r['resultado'],
            'Situação: %s' % situacao,
            'Falta confirmar: %s' % ('; '.join(falta) if falta else 'nada'),
            'Próximo passo: %s' % r['proxima_acao'],
        ])


AGENTE = AgenteMaternidade()
