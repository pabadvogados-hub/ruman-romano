"""Seed da equipe inicial do escritorio. Ruman & Romano Advogados: a Dra. Elaine Ruman (id 1) e o
Dr. Daniel Romano (id 2), os dois admin e financeiro, e a automacao (id 3), usuario de sistema.

Os ids sao FIXOS e o motor de tarefas conta com eles: rode este seed com o banco VAZIO.
Nenhuma senha fica no codigo: cada uma e gerada na hora e impressa UMA vez.
Os e-mails de login vem do config/.env (EQUIPE_EMAIL_ELAINE / EQUIPE_EMAIL_DANIEL /
EQUIPE_EMAIL_AUTOMACAO) ou dos argumentos:

    python seed_equipe.py elaine@dominio daniel@dominio [automacao@dominio]
"""
import asyncio
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.config import ENV_CENTRAL, ENV_LOCAL  # noqa: E402
from app.database import AsyncSessionLocal, Usuario  # noqa: E402
from seed_admin import criar_ou_atualizar  # noqa: E402

for _env in (ENV_CENTRAL, ENV_LOCAL):
    if _env.exists():
        load_dotenv(_env, override=False)

# id esperado de cada login: o seed avisa se o banco nao estava vazio
IDS_ESPERADOS = {'elaine': 1, 'daniel': 2, 'automacao': 3}


async def id_do_email(email):
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(Usuario.id).where(Usuario.email == email.lower()))).scalar_one_or_none()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    email_elaine = args[0] if len(args) > 0 else os.getenv('EQUIPE_EMAIL_ELAINE', '')
    email_daniel = args[1] if len(args) > 1 else os.getenv('EQUIPE_EMAIL_DANIEL', '')
    email_auto = args[2] if len(args) > 2 else os.getenv('EQUIPE_EMAIL_AUTOMACAO', 'automacao@sistema.local')
    if not email_elaine or not email_daniel:
        print('Informe os e-mails da Dra. Elaine e do Dr. Daniel (argumentos ou EQUIPE_EMAIL_ELAINE / '
              'EQUIPE_EMAIL_DANIEL no config/.env).')
        sys.exit(1)
    equipe = [
        ('elaine', 'Dra. Elaine Ruman', email_elaine, 'admin', True),
        ('daniel', 'Dr. Daniel Romano', email_daniel, 'admin', True),
        ('automacao', 'Automacao do sistema', email_auto, 'usuario', False),
    ]
    # Rodar de novo trocaria a senha dos sócios sem ninguém pedir.
    existentes = [e for _, _, e, _, _ in equipe if asyncio.run(id_do_email(e))]
    if existentes and '--redefinir-senhas' not in sys.argv:
        print('A equipe já existe no banco (%s). Nada foi alterado. Para gerar senhas novas para todos, rode de '
              'novo com --redefinir-senhas.' % ', '.join(existentes))
        sys.exit(1)
    print('Guarde as senhas abaixo. Elas NAO ficam salvas em lugar nenhum.\n')
    for chave, nome, email, papel, fin in equipe:
        senha = secrets.token_urlsafe(12)
        acao = asyncio.run(criar_ou_atualizar(nome, email, senha, papel=papel, financeiro=fin))
        uid = asyncio.run(id_do_email(email))
        aviso = '' if uid == IDS_ESPERADOS[chave] else \
            '  ATENCAO: id %s (esperado %s). Banco nao estava vazio.' % (uid, IDS_ESPERADOS[chave])
        print(f'{acao:10} id {uid} {papel:9} {email:40} senha: {senha}{aviso}')


if __name__ == '__main__':
    main()
