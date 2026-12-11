import asyncio

import pytest

from conselho import Conselho, plugins
from main import config_demo


def rodar(c, pergunta, **kw):
    eventos = []
    async def ev(e): eventos.append(e)
    final = asyncio.run(c.perguntar(pergunta, ev, **kw))
    return final, eventos


def test_fluxo_completo_passa_por_todas_as_etapas():
    c = Conselho(config_demo())
    final, ev = rodar(c, "Qual a melhor linguagem para começar?")
    etapas = [e["etapa"] for e in ev if e["tipo"] == "etapa"]
    assert etapas == ["briefing", "rodada1", "debate1", "sintese"]
    quem_respondeu_r1 = {e["membro"] for e in ev if e["tipo"] == "resposta" and e["etapa"] == "rodada1"}
    assert quem_respondeu_r1 == {"otimista", "critico", "engenheiro"}  # admin não vota, só conduz
    assert final.startswith("[chefa]")
    assert len(c.historico) == 2  # pergunta + resposta da admin


def test_debate_e_anonimo():
    texto = Conselho._anonimizar({"gpt": "a", "claude": "b", "gemini": "c"}, excluir="claude")
    assert "gpt" not in texto and "gemini" not in texto
    assert "Conselheiro A" in texto and "Conselheiro B" in texto and "Conselheiro C" not in texto


def test_modo_direto_nao_convoca():
    c = Conselho(config_demo())
    _, ev = rodar(c, "oi", modo="direto")
    assert not [e for e in ev if e.get("etapa") == "rodada1"]


def test_trocar_admin_e_escolher_conselheiros():
    c = Conselho(config_demo())
    c.trocar_admin("critico")
    assert "critico" not in [m.nome for m in c.conselheiros()]
    _, ev = rodar(c, "teste", escolhidos=["otimista"])
    r1 = {e["membro"] for e in ev if e["tipo"] == "resposta" and e["etapa"] == "rodada1"}
    assert r1 == {"otimista"}
    with pytest.raises(ValueError):
        c.trocar_admin("nao-existe")


def test_ia_pode_usar_plugin():
    c = Conselho(config_demo())
    _, ev = rodar(c, "calcular algo")
    usos = [e for e in ev if e["tipo"] == "plugin"]
    assert usos and all(u["resultado"] == "1024" for u in usos)


def test_ia_que_falha_nao_derruba_a_reuniao():
    c = Conselho(config_demo())
    async def quebra(*_): raise ConnectionError("fora do ar")
    c.ativos["critico"].responder = quebra
    final, ev = rodar(c, "pergunta")
    assert any(e["tipo"] == "erro" and e["membro"] == "critico" for e in ev)
    assert final


def test_calculadora_bloqueia_codigo():
    assert plugins.executar("calculadora", "(1200*4)+200") == "5000"
    assert "ERRO" in plugins.executar("calculadora", "__import__('os').system('ls')")
    assert "ERRO" in plugins.executar("calculadora", "9**99999999")
    assert "não existe" in plugins.executar("xyz", "")


def test_extrair_chamadas():
    assert plugins.extrair_chamadas("ok [[PLUGIN data_hora: agora]] e [[PLUGIN calculadora: 1+1]]") == [
        ("data_hora", "agora"), ("calculadora", "1+1")]


def test_membro_sem_chave_fica_inativo(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = config_demo()
    cfg["membros"].append({"nome": "gpt", "provedor": "openai_compat", "modelo": "x", "chave_env": "OPENAI_API_KEY"})
    c = Conselho(cfg)
    assert "gpt" not in c.ativos and any(i["nome"] == "gpt" for i in c.status()["inativos"])
