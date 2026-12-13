"""app.scripts.servidor: o uvicorn tem que rodar SEM stdin.

Com --workers > 1 o uvicorn repassa o numero do stdin do pai para cada filho, que o
reabre. Sob o pythonw.exe esse stdin nao existe no filho -> WinError 6 e o filho morre
em loop. Zerando o stdin no pai, o uvicorn nao repassa nada.
"""

import sys

import uvicorn.main
from uvicorn import _subprocess

from app.scripts import servidor


def test_zera_stdin_antes_de_chamar_o_uvicorn(monkeypatch):
    visto = {}

    def falso_main(prog_name=None):
        visto["stdin"] = sys.stdin
        # o que o uvicorn faz ao criar cada filho: sem stdin, nada a repassar
        processo = _subprocess.get_subprocess(config=None, target=print, sockets=[])
        visto["stdin_fileno"] = processo._kwargs["stdin_fileno"]
        visto["prog_name"] = prog_name

    monkeypatch.setattr(sys, "stdin", sys.stdin)  # restaura o stdin real no fim do teste
    monkeypatch.setattr(uvicorn.main, "main", falso_main)
    servidor.main()

    assert visto == {"stdin": None, "stdin_fileno": None, "prog_name": "uvicorn"}
