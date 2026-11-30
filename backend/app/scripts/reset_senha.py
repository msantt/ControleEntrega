"""Redefine a senha de um usuário direto no banco (para quem esqueceu a senha do admin e não tem email configurado).

Uso:   python -m app.scripts.reset_senha admin@controle.local
Pede a nova senha sem mostrar na tela. Também reativa o usuário e marca o email como verificado.
Rode na máquina do servidor: quem tem acesso ao banco já manda no sistema, por isso não há login aqui.
"""
import getpass
import os
import sys

import app.models  # noqa: F401  (registra todos os models)
from app.core.database import SessionLocal, utcnow
from app.core.security import hash_password
from app.core.validators import validar_senha
from app.modules.auth.models import User


def main() -> int:
    if len(sys.argv) != 2:
        print("Uso: python -m app.scripts.reset_senha EMAIL")
        return 2
    email = sys.argv[1].strip().lower()
    nova = os.getenv("NOVA_SENHA") or getpass.getpass("Nova senha: ")  # NOVA_SENHA existe só para automação/testes
    try:
        validar_senha(nova)
    except ValueError as e:
        print(f"Senha recusada: {e}")
        return 1
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).one_or_none()
        if not u:
            print(f"Nenhum usuário com o email '{email}'.")
            return 1
        u.password_hash = hash_password(nova)
        u.ativo = True
        u.email_verificado_em = u.email_verificado_em or utcnow()
        db.commit()
    print(f"Senha de {email} redefinida. Já pode entrar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
