# -*- coding: utf-8 -*-
"""Renata, atendimento da área trabalhista (polo do trabalhador). Escopo A3.

A decisão de negócio fica em `regras()`, em Python testável:
  - já tem advogado ou processo contra a empresa: desqualifica;
  - saiu da empresa há tempo demais: uma pessoa confere já (sem falar em prazo ao cliente);
  - 6 meses de trabalho (com ou sem registro) qualifica; acidente ou doença do trabalho qualifica com qualquer tempo;
  - ainda trabalhando na empresa não desqualifica;
  - valor desconhecido (None) nunca desqualifica: fica em triagem até a pergunta ser respondida.
"""
import re

from .. import nucleos as N
from ..whatsapp import guarda_juridica as G
from .base import (AgenteSetor, DESQUALIFICADO, EM_TRIAGEM, HUMANO, QUALIFICADO, limpo, numero, sim)

MESES_MINIMOS = 6            # exatamente 6 meses qualifica
SAIDA_CONFERIR_MESES = 18    # limite interno de conferência, a confirmar com a Dra. Elaine

PROX_QUALIFICADO = 'Oferecer horários da agenda da Dra. Elaine para reunião (a equipe confirma o horário)'
PROX_DESQUALIFICADO = 'Não oferecer reunião. Encerrar com gentileza; o motivo fica registrado para a equipe conferir'
PROX_CONFERIR_SAIDA = 'Uma pessoa da equipe confere a data da saída antes de qualquer retorno ao cliente'

# Pergunta de triagem, na ordem em que o roteiro conduz.
PERGUNTAS = (
    ('problema', 'o que aconteceu'),
    ('tempo_meses', 'quanto tempo trabalhou na empresa'),
    ('ainda_na_empresa', 'se ainda trabalha na empresa'),
    ('acidente_ou_doenca', 'se houve acidente ou doença do trabalho'),
    ('advogado_ou_processo', 'se já tem advogado ou ação contra a empresa'),
    ('provas', 'se tem prova (testemunha, documento, áudio)'),
)

# Fala proibida ao cliente que a instrução no prompt pode não segurar: vira fila, não sai.
PROIBIDO_EXTRA = re.compile(
    r'outr[oa]s? (advogad|escritorio|profissional)'
    r'|procur\w* (um |uma |outro |outra )?(advogad|escritorio|profissional)'
    r'|(vou|vamos|vai|irei) (te |lhe )?ligar|(ligo|ligamos) (pra|para) (voce|vc|a senhora|o senhor)')

ROTEIRO = """\
PERSONA: você é a Renata, do atendimento da área trabalhista. Quem chega aqui geralmente trabalhou, não recebeu
direitos e está cansado, com raiva ou com medo. Acolha antes de perguntar. Trate por "você".

ABERTURA (primeira mensagem): diga que é a Renata, do escritório, que vai entender o caso e passar para a equipe
da Dra. Elaine. Faça uma pergunta aberta: o que aconteceu no trabalho.
Se a pessoa já respondeu o formulário (ver "Já respondeu no formulário"), NÃO pergunte de novo: diga que viu o que
ela preencheu e pergunte só o que falta.

ORDEM DAS PERGUNTAS (uma por vez, puxando o gancho do que a pessoa acabou de contar; sem interrogatório):
1. o problema, com as palavras da pessoa (horas extras, rescisão, assédio, FGTS, sem registro, acidente...);
2. se ainda trabalha na empresa ou se já saiu; se saiu, há quantos meses;
3. quanto tempo trabalhou nela no total; se a pessoa disser em anos, converse para chegar em meses;
4. se houve acidente ou doença causada pelo trabalho; sem pedir laudo nesta fase;
5. se tem prova: testemunha, documento, mensagem ou áudio;
6. se já tem advogado ou ação contra essa empresa.
Pegue o nome e chame a pessoa pelo nome.

CUIDADO COM QUEM ESTÁ DOENTE: se a pessoa está doente, afastada ou sofrendo, acolha antes de qualquer pergunta,
não pressione e diga que a equipe vai com calma com ela.

FECHAMENTO: quando já tiver o necessário, diga que a equipe da Dra. Elaine vai analisar o caso e que retorna por
aqui. Se o caso seguir para reunião, diga que a equipe manda as opções de horário por aqui. Você NÃO escolhe nem
confirma horário.

SE A PESSOA PERGUNTAR SOBRE O CASO (se tem direito, quanto recebe, chance, prazo, o que fazer, se vale a pena):
acolha, diga que a equipe responde essa dúvida por aqui e ponha a sugestão para a advogada em <rascunho>.
Não responda a dúvida.

SE NÃO SE SABE AINDA: nunca diga se o caso serve, se procede ou se há direito. Não comente se a pessoa se
encaixa ou não. Você só conduz a conversa e registra o que foi dito.

SE JÁ SAIU HÁ MUITO TEMPO: não fale de prazo, de data limite nem de "não dá mais tempo". Diga só que a equipe
vai olhar o caso com cuidado e retornar por aqui.

LANDING PAGE (cálculo de rescisão ou quiz de assédio moral): se a pessoa veio de lá, não comente o resultado da
calculadora nem do quiz. Diga que a equipe vai conversar sobre isso com ela.

PROIBIDO, ALÉM DO QUE JÁ ESTÁ NAS REGRAS COMUNS: falar de valores ou do que a pessoa vai receber; dizer que a
pessoa deve ou não entrar com ação; mandar procurar outro advogado ou outro escritório; dizer que vai ligar.

DOCUMENTOS: só peça depois que a equipe confirmar o caso. Nunca peça documento na triagem.
"""

DOCUMENTOS = (
    'carteira de trabalho (CTPS), foto da página do registro',
    'últimos holerites',
    'comunicado de demissão ou TRCT, se houver',
    'extrato do FGTS, se tiver',
    'conversas, áudios, testemunhas ou qualquer prova do que aconteceu',
)


def _r(resultado, motivo, proxima, urgente=False):
    return {'resultado': resultado, 'motivo': motivo, 'urgente': urgente, 'proxima_acao': proxima}


def _decimal(txt):
    return float(txt.replace(',', '.'))


def meses(v):
    """'14' -> 14 ; '1 ano e 2 meses' -> 14 ; '180 dias' -> 6 ; '5 meses e 20 dias' -> 5.67 ; vazio -> None."""
    t = G._sa(limpo(v))
    anos = re.search(r'(\d+(?:[.,]\d+)?)\s*anos?\b', t)
    mes = re.search(r'(\d+(?:[.,]\d+)?)\s*mes', t)
    dias = re.search(r'(\d+(?:[.,]\d+)?)\s*dias?\b', t)
    if not (anos or mes or dias):
        return numero(v)
    total = 0.0
    if anos:
        total += _decimal(anos.group(1)) * 12
    if mes:
        total += _decimal(mes.group(1))
    if dias:
        total += _decimal(dias.group(1)) / 30
    return total


def faltando(ficha):
    """Rótulos do que ainda não foi respondido, na ordem da conversa."""
    out = [rot for campo, rot in PERGUNTAS if not limpo(ficha.get(campo))]
    if sim(ficha.get('ainda_na_empresa')) is False and not limpo(ficha.get('saiu_ha_meses')):
        out.append('há quantos meses saiu')
    return out


class Trabalhista(AgenteSetor):
    chave = N.TRABALHISTA
    nome = 'Renata'
    campos = {
        'empresa': 'nome da empresa reclamada (a firma), como a pessoa falou',
        'problema': 'o que aconteceu, em poucas palavras (horas extras, rescisão, assédio, FGTS, sem registro, acidente...)',
        'tempo_meses': 'tempo total de trabalho na empresa em MESES, número inteiro (1 ano e 2 meses = 14; 180 dias = 6)',
        'ainda_na_empresa': 'sim ou não: ainda trabalha na empresa (vazio se não se sabe)',
        'saiu_ha_meses': 'se já saiu: há quantos meses saiu, em número (vazio se ainda trabalha)',
        'acidente_ou_doenca': 'sim ou não: houve acidente ou doença DO trabalho (ligada ao serviço). Doença comum não conta',
        'saude_afetada': 'sim ou não: a pessoa está doente, afastada ou sofrendo agora',
        'provas': 'testemunha, documento, áudio ou mensagem, como a pessoa descreveu (vazio se não falou)',
        'advogado_ou_processo': 'sim ou não: já tem advogado ou ação contra essa empresa',
        'origem': 'de onde veio o contato: landing_rescisao, landing_assedio, whatsapp ou outra',
    }
    roteiro = ROTEIRO
    documentos = DOCUMENTOS

    exige_nome = True

    def regras(self, ficha, historico):
        adv = sim(ficha.get('advogado_ou_processo'))
        ainda = sim(ficha.get('ainda_na_empresa'))
        acidente = sim(ficha.get('acidente_ou_doenca'))
        tempo = meses(ficha.get('tempo_meses'))
        saiu_ha = meses(ficha.get('saiu_ha_meses')) if ainda is not True else None
        falta = faltando(ficha)
        cuidado = sim(ficha.get('saude_afetada')) is True
        pendente = (' Antes, confirmar: ' + ', '.join(falta)) if falta else ''

        if adv is True:
            return _r(DESQUALIFICADO, 'já tem advogado ou processo contra esta empresa', PROX_DESQUALIFICADO)
        if saiu_ha is not None and saiu_ha >= SAIDA_CONFERIR_MESES:
            return _r(HUMANO, 'saiu há cerca de %d meses (limite de conferência: %d meses): conferir a data já'
                      % (saiu_ha, SAIDA_CONFERIR_MESES), PROX_CONFERIR_SAIDA, urgente=True)
        if tempo is not None and tempo >= MESES_MINIMOS:
            return _r(QUALIFICADO, 'tempo de trabalho chega ao mínimo de %d meses' % MESES_MINIMOS,
                      PROX_QUALIFICADO + pendente, urgente=cuidado)
        if acidente is True:
            return _r(QUALIFICADO, 'acidente ou doença do trabalho qualifica com qualquer tempo',
                      PROX_QUALIFICADO + pendente, urgente=cuidado)
        if ainda is True:
            return _r(EM_TRIAGEM, 'ainda trabalha na empresa: não desqualifica, a triagem segue',
                      'Seguir a triagem e reavaliar quando completar 6 meses de empresa ou quando sair')
        if tempo is None:
            return _r(EM_TRIAGEM, 'falta o tempo de trabalho', 'Seguir a triagem, perguntando o tempo de empresa')
        if ainda is None:
            return _r(EM_TRIAGEM, 'falta saber se ainda trabalha na empresa',
                      'Seguir a triagem, perguntando se ainda trabalha na empresa')
        if acidente is None:
            return _r(EM_TRIAGEM, 'falta saber se houve acidente ou doença do trabalho',
                      'Seguir a triagem, perguntando sobre acidente ou doença do trabalho')
        return _r(DESQUALIFICADO, 'menos de 6 meses de trabalho e sem acidente ou doença do trabalho',
                  PROX_DESQUALIFICADO)

    def responder(self, historico, pre_qualificado=False, dados_formulario=None, nome_cliente='', contexto=None):
        """Lead de landing page chega com o formulário preenchido: o formulário vence e não se pergunta de novo."""
        ctx = dict(contexto or {})
        chaves = set(self.campos) | {'nome'}
        dados = {}
        for k, v in (dados_formulario or {}).items():
            k = str(k).strip().lower()
            if k in chaves and limpo(v):
                dados[k] = limpo(v)
        if pre_qualificado:
            ctx['Origem'] = 'landing page, lead pré-qualificado'
        if dados:
            ctx['Já respondeu no formulário (não pergunte de novo)'] = '; '.join('%s: %s' % kv for kv in dados.items())
        try:
            bruto = self.chamar(historico, ctx)
        except Exception as e:
            print('[agente %s] IA indisponivel: %s' % (self.chave, e), flush=True)
            bruto = ''
        resultado = self.interpretar(bruto)
        resultado['ficha'].update(dados)
        return self.decidir(resultado, historico, nome_cliente)

    def decidir(self, resultado, historico, nome_cliente=''):
        out = super().decidir(resultado, historico, nome_cliente)
        if out['enviar'] and PROIBIDO_EXTRA.search(G._sa(out['enviar'])):
            out['segurar'].append({'texto': out['enviar'], 'motivo': 'fala proibida: outro advogado ou ligação',
                                   'tipo': 'resposta'})
            out['enviar'] = 'Essa parte quem te responde é %s, por aqui mesmo. Já deixei anotado.' % self.equipe
        return out

    def briefing(self, ficha, historico=None):
        """Nota interna para quem vai assumir: o que foi dito, o que falta confirmar e o que é urgente."""
        r = self.regras(ficha, historico or [])
        ultima = next((h.get('content', '') for h in reversed(historico or []) if h.get('role') == 'user'), '')
        tempo = meses(ficha.get('tempo_meses'))

        def campo(k):
            return limpo(ficha.get(k)) or 'CONFIRMAR'

        linhas = [
            'BRIEFING TRABALHISTA: %s' % (limpo(ficha.get('nome')) or 'nome a confirmar'),
            ('URGENTE. ' if r['urgente'] else '') + 'Resultado do robô: %s. %s' % (r['resultado'], r['motivo']),
            'Empresa: %s' % campo('empresa'),
            'Problema: %s' % campo('problema'),
            'Tempo de trabalho: %s' % ('%g meses' % tempo if tempo is not None else 'CONFIRMAR'),
            'Ainda na empresa: %s' % campo('ainda_na_empresa'),
            'Saiu há (meses): %s' % campo('saiu_ha_meses'),
            'Acidente ou doença do trabalho: %s' % campo('acidente_ou_doenca'),
            'Provas: %s' % campo('provas'),
            'Já tem advogado ou processo: %s' % campo('advogado_ou_processo'),
            'Origem: %s' % campo('origem'),
        ]
        if sim(ficha.get('saude_afetada')) is True:
            linhas.append('CUIDADO ESPECIAL: está doente, afastado ou sofrendo')
        falta = faltando(ficha)
        if falta:
            linhas.append('Falta confirmar: ' + '; '.join(falta))
        if ultima:
            linhas.append('Última fala do cliente: ' + ultima[:200])
        linhas.append('Próxima ação: ' + r['proxima_acao'])
        return '\n'.join(linhas)


AGENTE = Trabalhista()
