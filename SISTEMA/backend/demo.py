# -*- coding: utf-8 -*-
"""Dados ficticios para testar o sistema inteiro num banco TEMPORARIO.

Uso (banco novo e vazio, fora da pasta do projeto):
    set DATABASE_URL=sqlite+aiosqlite:///C:/caminho/teste/demo.db
    python demo.py

O que cria: equipe fictícia (ids 1, 2 e 3 como no seed_equipe, e 4 de equipe comum), os numeros e
quadros do CRM, conversas em cada area com mensagens, processos do radar bancario e publicacoes.
Todo nome, telefone, numero de processo e e-mail aqui e inventado. Nada vem de cliente real.

Recusa rodar:
- se DATABASE_URL nao for SQLite;
- se o arquivo for o banco padrao do projeto (SISTEMA/backend/sistema_esc.db);
- se o banco ja tiver usuarios, conversas ou processos do radar (nunca mistura com dados).

Nao le config/.env: rode a partir de uma copia sem essa pasta (ver docs do teste de ponta a ponta).
"""
import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

RAIZ_BACK = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ_BACK))

SENHA_DEMO = 'DemoRuman-2026'
EQUIPE = [
    ('Dra. Exemplo Elaine', 'elaine@exemplo.com.br', 'admin', True),
    ('Dr. Exemplo Daniel', 'daniel@exemplo.com.br', 'admin', True),
    ('Automacao do sistema', 'automacao@exemplo.com.br', 'usuario', False),
    ('Equipe Exemplo', 'equipe@exemplo.com.br', 'usuario', False),
]

# (nome, telefone ficticio, area, etapa, origem, texto da ultima mensagem)
CONVERSAS = [
    ('Ana Exemplo Souza', '5511900000001', 'trabalhista', 'Em Triagem', 'Campanha', 'Fui demitida sem receber as ferias.'),
    ('Bruno Teste Lima', '5511900000002', 'trabalhista', 'Aguardando a equipe', 'Indicacao', 'Tenho testemunha e os holerites.'),
    ('Carla Modelo Reis', '5511900000003', 'previdenciario', 'Em Triagem', 'Conteudo', 'O INSS negou o auxilio por doenca.'),
    ('Diego Fictício Nunes', '5511900000004', 'previdenciario', 'Aguardando a equipe', 'WhatsApp', 'Mando os laudos amanha.'),
    ('Eliane Demo Ramos', '5511900000005', 'maternidade', 'Em Triagem', 'Campanha', 'Estou gravida e trabalhava de carteira assinada.'),
    ('Fabio Exemplo Prado', '5511900000006', 'bancario', 'Em Triagem', 'Campanha', 'Recebi uma busca e apreensao do carro.'),
    ('Gisele Teste Matos', '5511900000007', 'bancario', 'Aguardando a equipe', 'Indicacao', 'O banco cobra parcelas atrasadas do financiamento.'),
    ('Hugo Modelo Freitas', '5511900000008', 'alvara', 'Em Triagem', 'WhatsApp', 'Preciso de alvara para viajar com meu filho menor.'),
    ('Ivone Fictícia Costa', '5511900000009', 'imobiliario', 'Em Triagem', 'Conteudo', 'Quero quitar o financiamento do apartamento.'),
    ('Joao Demo Pacheco', '5511900000010', 'trabalhista', 'Aguardando a equipe', 'Campanha', 'Trabalhei 8 meses sem registro.'),
]
CLIENTE_EXISTENTE = ('Karina Exemplo Gomes', '5511900000011', 'trabalhista', 'Cliente em acompanhamento')

PROCESSOS_RADAR = [
    ('0001111-22.2026.8.26.0001', 'TJSP', 'Sao Paulo', 'Busca e apreensao', 'Banco Exemplo S.A.', 'Maria Teste',
     'Liminar concedida', 1, 150000.0, 'novo'),
    ('0002222-33.2026.8.26.0100', 'TJSP', 'Santos', 'Execucao de titulo extrajudicial', 'Financeira Modelo',
     'Jose Demo', 'Citacao pendente', 0, 120000.0, 'novo'),
    ('0003333-44.2026.8.26.0200', 'TJSP', 'Campinas', 'Busca e apreensao', 'Banco Teste Ltda', 'Paulo Fictício',
     'Contestacao', 0, 40000.0, 'em_analise'),
]

PUBLICACOES = [
    ('0004444-55.2026.5.02.0001', 'TRT2', 'Vara do Trabalho exemplo', 'trabalhista', 'elaine', 'Ana Exemplo Souza',
     'Sentenca de procedencia parcial.', 'Sentenca: resultado parcial. A equipe esta analisando.'),
    ('0005555-66.2026.8.26.0100', 'TJSP', 'Foro exemplo', 'bancario', 'daniel', 'Fabio Exemplo Prado',
     'Intimacao para audiencia de conciliacao.', ''),
    ('0006666-77.2026.4.03.6100', 'TRF3', 'Vara federal exemplo', 'previdenciario', 'elaine', 'Carla Modelo Reis',
     'Pericia medica designada.', ''),
]


def _garantir_banco_de_teste():
    url = os.getenv('DATABASE_URL', '')
    if not url.startswith('sqlite'):
        sys.exit('demo.py so roda com DATABASE_URL em SQLite de teste.')
    caminho = url.split('///', 1)[-1]
    # Dentro do repositório (pasta com .git) o banco padrao do projeto e proibido. Em copia de teste
    # (sem .git) o banco fica ao lado do backend, que e onde os modulos com caminho fixo o procuram.
    dentro_do_repo = (RAIZ_BACK.parent.parent / '.git').exists()
    try:
        if dentro_do_repo and Path(caminho).resolve() == (RAIZ_BACK / 'sistema_esc.db').resolve():
            sys.exit('demo.py recusa o banco padrao do projeto. Rode em uma copia de teste.')
    except OSError:
        pass


async def _banco_tem_dados():
    from sqlalchemy import text
    from app.database import engine
    async with engine.connect() as conn:
        for tabela in ('usuarios', 'wa_conversas', 'radar_processos'):
            try:
                n = (await conn.execute(text('SELECT COUNT(*) FROM %s' % tabela))).scalar()
            except Exception:
                n = 0
            if n:
                return '%s tem %s registro(s)' % (tabela, n)
    return ''


async def _popular():
    from sqlalchemy import select
    from app.database import AsyncSessionLocal, init_db, Usuario
    from app.routers.atendimento import seed_pipelines
    from app.whatsapp.models import NumeroWhatsapp, Conversa, Mensagem, Pipeline, Stage
    from app.whatsapp import funis
    from app.radar.modelos import RadarProcesso
    from app.publicacoes.modelo import PublicacaoCliente
    from seed_admin import criar_ou_atualizar

    await init_db()
    for nome, email, papel, fin in EQUIPE:
        await criar_ou_atualizar(nome, email, SENHA_DEMO, papel=papel, financeiro=fin)
    await seed_pipelines()

    agora = datetime.utcnow()
    async with AsyncSessionLocal() as db:
        numeros = (await db.execute(select(NumeroWhatsapp))).scalars().all()
        numero_comercial = next((n.id for n in numeros if n.socio == 'elaine' and n.papel == 'comercial'),
                                numeros[0].id if numeros else None)
        if numero_comercial is None:
            numero = NumeroWhatsapp(nome='Comercial Elaine (teste)', telefone='5511900009999', socio='elaine',
                                    papel='comercial', atende_ia=True, agente='atendimento')
            db.add(numero)
            await db.flush()
            numero_comercial = numero.id

        for i, (nome, tel, area, etapa, origem, ultima) in enumerate(CONVERSAS):
            quadro = funis.QUADRO_DA_AREA[area]
            conv = Conversa(numero_id=numero_comercial, pipeline_id=quadro, contato_telefone=tel,
                            contato_nome=nome, produto=area, etapa=etapa, origem=origem,
                            ultima_mensagem=ultima, nao_lidas=1 if i % 3 == 0 else 0,
                            tag=area, status='aberto', ia_ativa=True, e_reclamante=True,
                            criado_em=agora - timedelta(hours=i * 7 + 2),
                            atualizado_em=agora - timedelta(hours=i * 7 + 2))
            db.add(conv)
            await db.flush()
            db.add(Mensagem(conversa_id=conv.id, origem='contato', tipo='texto', conteudo=ultima,
                            criado_em=conv.criado_em))
            db.add(Mensagem(conversa_id=conv.id, origem='ia', tipo='texto',
                            conteudo='Obrigada pelo contato. Pode me contar um pouco mais?',
                            criado_em=conv.criado_em + timedelta(minutes=2)))
        nome, tel, area, etapa = CLIENTE_EXISTENTE
        cliente = Conversa(numero_id=numero_comercial, pipeline_id=funis.CLIENTES, contato_telefone=tel,
                           contato_nome=nome, produto=area, etapa=etapa, origem='Indicacao', status='aberto',
                           ia_ativa=True, ultima_mensagem='Quando sai a audiencia?', criado_em=agora,
                           atualizado_em=agora)
        db.add(cliente)
        await db.flush()
        db.add(Mensagem(conversa_id=cliente.id, origem='contato', tipo='texto',
                        conteudo='Quando sai a audiencia?', criado_em=agora))

        for proc, trib, comarca, tipo, credor, devedor, fase, urg, valor, status in PROCESSOS_RADAR:
            db.add(RadarProcesso(numero_processo=proc, numero_mascara=proc, tribunal=trib, comarca=comarca,
                                 orgao='Vara civel exemplo', classe=tipo, tipo='busca_apreensao'
                                 if 'Busca' in tipo else 'execucao', pessoa='fisica', devedor=devedor,
                                 credor=credor, fase=fase, urgencia=urg, valor_causa=valor,
                                 sem_advogado=(urg == 1), trecho='Trecho ficticio para teste.',
                                 ultima_publicacao='2026-12-22', publicacoes=1, status=status,
                                 historico=[], atualizado_em=agora, atualizado_por='demo.py'))

        for proc, tribunal, orgao, area, socio, cliente_nome, texto, aviso in PUBLICACOES:
            db.add(PublicacaoCliente(chave='demo-%s' % proc, processo=proc, tribunal=tribunal, orgao=orgao,
                                     area=area, socio=socio, cliente_nome=cliente_nome, texto=texto,
                                     disponibilizacao='2026-12-22', tipo='andamento', confianca='alta',
                                     proximo_passo='Conferir a publicacao e agendar a providencia.',
                                     vencimento_interno='2027-01-12', fundamento='Texto ficticio do demo.',
                                     aviso_cliente=aviso, status='aguardando_revisao', criado_em=agora))
        await db.commit()


def main():
    _garantir_banco_de_teste()

    async def _principal():
        from app.database import init_db
        await init_db()
        motivo = await _banco_tem_dados()
        if motivo:
            sys.exit('Banco ja tem dados (%s). demo.py so popula banco vazio.' % motivo)
        await _popular()

    asyncio.run(_principal())
    print('Dados ficticios criados.')
    print('Logins (todos com a mesma senha de teste):')
    for nome, email, papel, _fin in EQUIPE:
        print('  %-24s %-28s %s' % (nome, email, papel))
    print('Senha:', SENHA_DEMO)


if __name__ == '__main__':
    main()
