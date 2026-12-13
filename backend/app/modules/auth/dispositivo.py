"""Nome amigável do PC/navegador de uma sessão, a partir do User-Agent.

Não é para segurança (User-Agent qualquer um inventa): é só para a pessoa
reconhecer a sessão na lista ("Edge no Windows" — ah, é o PC da expedição).
Se o próprio PC informou um nome (campo `client_id` do login, que o front
preenche com o "nome deste computador"), esse nome vence.
"""
import re

# Ordem importa: o UA do Edge também contém "Chrome", e o do Chrome contém "Safari".
_NAVEGADORES = [("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari")]
_SISTEMAS = [("Windows", "Windows"), ("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"),
             ("Mac OS X", "macOS"), ("Linux", "Linux")]
_NOME_LIVRE = re.compile(r"[^\w .\-()#/]", re.UNICODE)


def descrever(user_agent: str | None, nome_informado: str | None = None) -> str:
    if nome_informado:
        limpo = _NOME_LIVRE.sub("", nome_informado).strip()[:80]
        if limpo:
            return limpo
    ua = user_agent or ""
    nav = next((n for chave, n in _NAVEGADORES if chave in ua), None)
    so = next((n for chave, n in _SISTEMAS if chave in ua), None)
    if nav and so:
        return f"{nav} no {so}"
    return nav or so or "Dispositivo desconhecido"
