# -*- coding: utf-8 -*-
"""Biblioteca de técnicas de conteúdo e a matriz de cada área (dor, objeção, tema, prova).

Trilho de toda peça: dor (gancho) -> objeção -> tema que explica -> prova a guardar -> convite sóbrio.
A matriz traz TEMAS, não afirmação de direito: quem confere a parte jurídica é o sócio, na aprovação.
"""
from datetime import date, timedelta

from .. import nucleos as N

# chave -> (nome, quando usar, como escrever, formatos em que funciona)
TECNICAS = {
    'quem_esta_certo': ('Quem está certo?', 'Conflito do dia a dia que divide opiniões.',
                        'Abra com uma cena curta de conflito, claramente fictícia, nos 2 primeiros segundos. Mostre a pergunta '
                        '"Quem está certo?". Explique o tema em 1 ou 2 frases e feche perguntando a opinião de quem assiste.',
                        ('video', 'carrossel')),
    'pergunta_direta': ('Pergunta direta', 'Dúvida que a pessoa já se fez e nunca perguntou.',
                        'A primeira frase é a pergunta, do jeito que a pessoa falaria. Responda em seguida, sem introdução.',
                        ('video', 'carrossel', 'estatico')),
    'mito_verdade': ('Mito ou verdade', 'Crença errada muito repetida.',
                     'Mostre a crença comum, diga o que muda na prática e por quê. Uma crença por peça.',
                     ('video', 'carrossel', 'estatico')),
    'lista_provas': ('O que guardar', 'Quando a objeção é "não tenho prova". Costuma ser o conteúdo mais salvo.',
                     'Lista curta do que guardar e de como organizar. Um item por slide ou por cena. Feche pedindo para salvar.',
                     ('carrossel', 'video', 'estatico')),
    'erro_comum': ('Antes de assinar', 'Decisão que a pessoa toma com pressa.',
                   'Mostre o momento da decisão, o que costuma passar despercebido e o que conferir antes. Sem alarmismo.',
                   ('video', 'carrossel')),
    'lei_traduzida': ('A regra em português claro', 'Tema com nome difícil ou regra nova.',
                      'Diga o nome técnico uma vez e traduza na mesma frase. Depois, o que isso muda no dia a dia. '
                      'Número de lei ou prazo só se estiver no pedido da equipe; senão escreva [CONFERIR].',
                      ('carrossel', 'video')),
    'passo_a_passo': ('Como funciona', 'Medo do processo ou da demora.',
                      'Explique as etapas em ordem, com frases curtas, sem prometer prazo nem resultado.',
                      ('carrossel', 'video')),
    'novela': ('Novela curta', 'Série com personagens fixos, para criar lembrança.',
               'Três cenas de 5 a 7 segundos: a personagem traz a dor, outra explica o tema, a primeira decide o próximo passo. '
               'Fala natural, até 2,5 palavras por segundo. Personagens fictícios.', ('video',)),
}

# área -> dores, objeções, temas e provas. Mesmo índice = mesma linha de raciocínio.
MATRIZ = {
    N.MATERNIDADE: (
        ('Não sabe se quem está sem carteira pode pedir', 'Acha que só vale para quem está empregada',
         'quem pode pedir o salário-maternidade', 'carteira de trabalho e extrato do CNIS'),
        ('O pedido foi negado e a carta não explica direito', 'Acha que a negativa encerra o assunto',
         'o que fazer quando o INSS nega', 'carta de indeferimento e número do pedido'),
        ('O bebê já nasceu e ninguém pediu nada', 'Acha que perdeu a chance',
         'o pedido depois do nascimento', 'certidão de nascimento e histórico de trabalho'),
        ('Trabalha por conta e não sabe onde se encaixa', 'Acha que MEI não entra',
         'maternidade para quem contribui por conta própria', 'comprovantes de contribuição'),
        ('Saiu do emprego durante a gestação', 'Não sabe a quem perguntar',
         'gestação e fim do contrato de trabalho', 'exames com data, rescisão e mensagens da empresa'),
    ),
    N.PREVIDENCIARIO: (
        ('Está sem condição de trabalhar e o pedido foi negado', 'Acha que não adianta insistir',
         'negativa de benefício por incapacidade', 'laudos, receitas e exames com data'),
        ('Falta tempo no extrato do INSS', 'Acha que o sistema está sempre certo',
         'erros no CNIS e como conferir', 'carteiras antigas, holerites e carnês'),
        ('A família vive com pouco e tem pessoa com deficiência ou idosa em casa', 'Acha que precisa ter contribuído',
         'a diferença entre benefício assistencial e aposentadoria', 'CadÚnico atualizado e laudos'),
        ('Vai passar por perícia e não sabe o que levar', 'Acha que basta contar o que sente',
         'como organizar os documentos da perícia', 'laudo recente, exames e lista de remédios'),
        ('Trabalhou exposto a ruído ou produto químico', 'Acha que a empresa não tem mais os papéis',
         'documentos do trabalho em condição especial', 'PPP e carteira de trabalho'),
    ),
    N.TRABALHISTA: (
        ('A doença apareceu ou piorou por causa do trabalho', 'Acha que não consegue mostrar a ligação',
         'doença relacionada ao trabalho', 'laudos, CAT, descrição das tarefas e colegas que viram'),
        ('Faz hora a mais e isso não aparece no holerite', 'Acha que sem ponto não há como mostrar',
         'horas extras e controle de ponto', 'fotos do ponto, mensagens e escala'),
        ('É humilhado ou perseguido no trabalho', 'Tem medo de não acreditarem',
         'assédio no trabalho', 'mensagens, datas anotadas e nome de quem viu'),
        ('Foi demitido e a conta parece errada', 'Acha que assinar encerra tudo',
         'o que conferir na rescisão', 'termo de rescisão, extrato do FGTS e holerites'),
        ('Trabalha sem registro', 'Acha que sem carteira não existe vínculo',
         'trabalho sem carteira assinada', 'mensagens, pagamentos e fotos no local'),
    ),
    N.BANCARIO: (
        ('Atrasou o financiamento do veículo e está com medo', 'Acha que só resta entregar',
         'como funciona a busca e apreensão de veículo', 'contrato, boletos e notificações recebidas'),
        ('Recebeu uma citação de execução do banco', 'Deixa na gaveta porque não entende',
         'o que é uma execução e por que o prazo importa', 'mandado, data do recebimento e contrato'),
        ('A dívida cresce e ninguém explica a conta', 'Acha que todo contrato é intocável',
         'o que olhar em um contrato bancário', 'contrato, extratos e planilha da dívida'),
        ('Recebe proposta de acordo por telefone', 'Tem pressa de se livrar',
         'o que conferir antes de aceitar um acordo', 'proposta por escrito e saldo atualizado'),
        ('A conta foi bloqueada', 'Não sabe de onde veio',
         'bloqueio judicial de conta', 'extrato do bloqueio e origem do dinheiro'),
    ),
    N.ALVARA: (
        ('A pessoa faleceu e deixou valores no banco', 'Acha que precisa de inventário para tudo',
         'quando se fala em alvará judicial', 'certidão de óbito e documentos dos herdeiros'),
        ('O banco não libera FGTS ou PIS de quem faleceu', 'Desiste depois da primeira negativa',
         'valores de FGTS e PIS de pessoa falecida', 'protocolo do banco e certidões'),
        ('A família não sabe se existe dinheiro parado', 'Não sabe por onde começar',
         'como procurar valores deixados', 'CPF da pessoa falecida e extratos antigos'),
    ),
    N.IMOBILIARIO: (
        ('Comprou o imóvel e não consegue registrar', 'Acha que contrato de gaveta resolve',
         'a diferença entre contrato e registro', 'contrato, recibos e matrícula'),
        ('A entrega do imóvel atrasou', 'Acha que só resta esperar',
         'atraso na entrega de imóvel', 'contrato, prazo combinado e mensagens'),
    ),
}

ROTACAO = ('quem_esta_certo', 'lista_provas', 'pergunta_direta', 'mito_verdade', 'erro_comum', 'passo_a_passo',
           'lei_traduzida')
FORMATO_DO_DIA = ('video', 'carrossel', 'video', 'carrossel', 'video', 'estatico', 'video')


def catalogo():
    return [{'chave': k, 'nome': v[0], 'quando': v[1], 'como': v[2], 'formatos': list(v[3])} for k, v in TECNICAS.items()]


def matriz(area):
    return [dict(zip(('dor', 'objecao', 'tema', 'prova'), linha)) for linha in MATRIZ.get(area, ())]


def instrucao(chave):
    """Trecho que entra no pedido à IA. Técnica vazia ou desconhecida: nenhum trecho."""
    t = TECNICAS.get(chave or '')
    return 'Tecnica desta peca: %s. %s' % (t[0], t[2]) if t else ''


def segunda_da(data_iso):
    try:
        d = date.fromisoformat(data_iso)
    except (TypeError, ValueError):
        raise ValueError('Data no formato AAAA-MM-DD.')
    return d - timedelta(days=d.weekday())


def plano_da_semana(area, segunda, quantidade, canal):
    """Peças da semana, uma por dia, sem repetir dor nem técnica. A semana do ano gira a ordem da matriz."""
    linhas = matriz(area)
    if not linhas:
        raise ValueError('Esta área ainda não tem matriz de conteúdo.')
    giro, saida = segunda.isocalendar()[1], []
    for i in range(quantidade):
        x = linhas[(giro + i) % len(linhas)]
        formato = 'video' if canal in ('tiktok', 'youtube') else FORMATO_DO_DIA[i]
        opcoes = [t for t in ROTACAO if formato in TECNICAS[t][3]]
        usadas = {p['tecnica'] for p in saida}
        livres = [t for t in opcoes if t not in usadas] or opcoes
        tecnica = livres[(giro + i) % len(livres)]
        saida.append({
            'titulo': ('%s %s' if TECNICAS[tecnica][0].endswith('?') else '%s: %s') % (TECNICAS[tecnica][0], x['tema']), 'formato': formato, 'canal': canal, 'area': area,
            'tecnica': tecnica, 'data_prevista': (segunda + timedelta(days=i)).isoformat(),
            'briefing': 'Dor: %s.\nObjeção a responder: %s.\nTema: %s.\nO que guardar: %s.'
                        % (x['dor'], x['objecao'], x['tema'], x['prova'])})
    return saida
