"""Validadores puros (sem banco, sem framework)."""
import re


def only_digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def is_valid_cpf(cpf: str) -> bool:
    d = only_digits(cpf)
    if len(d) != 11 or d == d[0] * 11:
        return False
    for n in (9, 10):
        s = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        if int(d[n]) != (s * 10 % 11) % 10:
            return False
    return True


def is_valid_cnpj(cnpj: str) -> bool:
    d = only_digits(cnpj)
    if len(d) != 14 or d == d[0] * 14:
        return False
    for n in (12, 13):
        pesos = ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if n == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
        s = sum(int(d[i]) * pesos[i] for i in range(n))
        r = s % 11
        if int(d[n]) != (0 if r < 2 else 11 - r):
            return False
    return True


def is_valid_cpf_or_cnpj(value: str) -> bool:
    d = only_digits(value)
    return is_valid_cpf(d) if len(d) == 11 else is_valid_cnpj(d)


def validar_senha(v: str) -> str:
    """Política mínima: 8+ caracteres com pelo menos uma letra e um número."""
    if len(v) < 8:
        raise ValueError("A senha precisa ter pelo menos 8 caracteres")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("A senha precisa ter letras e números")
    return v


_NOME = re.compile(r"^[^\W\d_]+(?:[ '.\-][^\W\d_]+)+$", re.UNICODE)


def validar_nome_pessoa(v: str) -> str:
    """Nome completo: pelo menos nome + sobrenome, só letras (aceita acento, hífen, apóstrofo e ponto)."""
    v = re.sub(r"\s+", " ", (v or "").strip())
    if not _NOME.match(v):
        raise ValueError("Informe nome e sobrenome (só letras, sem números ou símbolos)")
    return v


def validar_email(v: str) -> str:
    v = (v or "").strip().lower()
    if not re.match(r"^[a-z0-9._%+\-]+@[a-z0-9\-]+(\.[a-z0-9\-]+)+$", v):
        raise ValueError("Email inválido")
    return v
