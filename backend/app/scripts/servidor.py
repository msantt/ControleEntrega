"""Sobe o uvicorn do jeito que o launcher do Windows precisa.

Uso: python -m app.scripts.servidor app.main:app --host ... [--workers N]
(os mesmos argumentos do comando `uvicorn`).

Por que nao chamar `-m uvicorn` direto: com --workers > 1, o uvicorn passa o numero
do stdin do processo-pai para cada filho e o filho reabre com os.fdopen(). Sob o
pythonw.exe (launcher sem janela), o pai tem um stdin "de enfeite" que o filho,
criado sem herdar handles, nao enxerga -> OSError [WinError 6] e o filho morre antes
de escrever qualquer log, em loop. O servidor nao precisa de stdin para nada, entao
zeramos ele aqui: o uvicorn ve stdin None e nao tenta repassar.
(Achado pelo teste do instalador no Windows - .github/workflows/instalador-windows.yml.)
"""

import sys


def main() -> None:
    sys.stdin = None
    from uvicorn.main import main as uvicorn_main

    uvicorn_main(prog_name="uvicorn")


if __name__ == "__main__":
    main()
