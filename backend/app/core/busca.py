"""Busca livre com LIKE/ILIKE: por que escapar `%`, `_` e `\\`.

No `LIKE`, `%` casa com qualquer sequência de caracteres e `_` casa com
qualquer UM caractere — são curingas, não letras. Se o texto digitado
pelo usuário for jogado direto no padrão (`f"%{q}%"`), buscar por `%`
vira `%%%`, que casa com tudo: a busca devolveria a tabela inteira em
vez de filtrar, e `_` sozinho casaria com qualquer nome de 1+ caracteres.
O usuário veria resultados que não pediu — e a busca deixaria de
proteger (por descuido, não por falta de login) o que deveria filtrar.

Por isso todo `ilike` do repo passa por aqui: `escapar_like` neutraliza
os três caracteres especiais (`\\` primeiro, senão o escape vira parte
do texto) e `padrao_busca` envolve o texto já escapado com `%...%`,
para continuar sendo uma busca "contém". O `escape="\\"` no `ilike` diz
ao banco que `\\` é o caractere de escape — sem ele, o `\\%` seria só
dois caracteres literais e o `%` continuaria curinga.
"""

ESCAPE = "\\"


def escapar_like(texto: str) -> str:
    """Devolve `texto` com `%`, `_` e `\\` neutralizados para uso em LIKE.

    A ordem importa: a barra é escapada primeiro, porque `%` vira `\\%`
    e `_` vira `\\_`; se a barra fosse tratada depois, ela escaparia o
    próprio escape que acabamos de colocar.
    """
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def padrao_busca(texto: str) -> str:
    """Padrão "contém" para `ilike`, com o texto do usuário já escapado.

    Espaços nas pontas são ignorados (mesmo comportamento de antes: a
    busca antiga também fazia `q.strip()`). Para texto normal, sem
    `%`/`_`/`\\`, o resultado é idêntico ao de antes (`%texto%`).
    """
    return f"%{escapar_like(texto.strip())}%"
