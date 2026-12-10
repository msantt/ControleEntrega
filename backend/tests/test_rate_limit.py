"""Limite de tentativas de acesso: por email E por IP.

Prova o que o rate limit promete, sem depender de implementação interna:
só o comportamento observável na API (401, 429, 200 e emails enviados).
Por que o IP importa: sem ele, um atacante trava uma conta errando 5 vezes
e testa milhares de emails do mesmo lugar sem nunca ser parado.

Detalhe de teste: o TestClient usa sempre o mesmo IP ("testclient") para
todos os pedidos, então o limite por IP vale para todos os testes deste
arquivo — e o conftest limpa os 4 limiters antes de cada teste, para um
teste não travar o IP do teste seguinte.
"""
from app.core.email import outbox
from tests.conftest import SENHA, mk_user


def _login(client, email, senha):
    return client.post("/auth/login", data={"username": email, "password": senha})


# (a) Prova que 5 senhas erradas no mesmo email bloqueiam a 6ª com 429,
# mesmo com a senha certa — ou seja, é bloqueio, não é só "senha errada".
def test_5_falhas_no_mesmo_email_bloqueiam_a_6a(client):
    mk_user("alvo@t.com", ["paletes:ver"])
    for _ in range(5):
        assert _login(client, "alvo@t.com", "errada123").status_code == 401
    # A 6ª tentativa é 429, mesmo com a senha certa: a conta está travada.
    assert _login(client, "alvo@t.com", SENHA).status_code == 429


# (b) Prova que o limite é por IP também: 20 falhas com emails DIFERENTES,
# todas do mesmo IP, bloqueiam a 21ª — mesmo que seja um usuário válido
# com a senha certa e que nunca errou antes. Sem o limite por IP, um
# atacante poderia varrer milhares de contas sem ser parado.
def test_20_falhas_de_ips_iguais_com_emails_diferentes_bloqueiam_por_ip(client):
    mk_user("vitima@t.com", ["paletes:ver"])
    for i in range(20):
        # Cada email só erra 1 vez, então o limite por email (5) nunca estoura.
        # Se a 21ª for 429, só pode ser o limite por IP.
        assert _login(client, f"alvo{i}@t.com", "errada123").status_code == 401
    assert _login(client, "vitima@t.com", SENHA).status_code == 429


# (c) Prova que o login certo reseta o contador DO EMAIL: 4 erros, acerto,
# e depois dá para errar 5 vezes de novo antes de travar. Sem o reset,
# o acerto no meio não adiantaria e a conta travaria já no 1º erro seguinte.
def test_login_certo_reseta_o_contador_do_email(client):
    mk_user("alvo@t.com", ["paletes:ver"])
    for _ in range(4):
        assert _login(client, "alvo@t.com", "errada123").status_code == 401
    assert _login(client, "alvo@t.com", SENHA).status_code == 200
    # Contador zerado: mais 5 erros são 401, só o 6º é 429.
    for _ in range(5):
        assert _login(client, "alvo@t.com", "errada123").status_code == 401
    assert _login(client, "alvo@t.com", SENHA).status_code == 429


# (d) Prova que o reset de senha é limitado por IP: 10 pedidos de 10 emails
# diferentes enviam 10 emails, o 11º não envia nada — mas a resposta continua
# 200 com a mesma mensagem, para não revelar que o IP foi bloqueado.
# Cada email pede só 1 vez, então o limite por email (3) nunca estoura;
# se o 11º email não sair, só pode ser o limite por IP (10).
def test_reset_de_senha_limitado_por_ip(client):
    for i in range(11):
        mk_user(f"reset{i}@t.com", ["paletes:ver"])
    for i in range(10):
        r = client.post("/auth/esqueci-senha", json={"email": f"reset{i}@t.com"})
        assert r.status_code == 200
    assert len(outbox) == 10
    # 11º pedido: mesma resposta 200, mas nenhum email novo é enviado.
    r = client.post("/auth/esqueci-senha", json={"email": "reset10@t.com"})
    assert r.status_code == 200
    assert len(outbox) == 10
