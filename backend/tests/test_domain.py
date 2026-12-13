from app.core.validators import is_valid_cnpj, is_valid_cpf
from app.modules.paletes.domain import TRANSICOES, dividir_quantidade, montar_codigo, pode_transitar
from app.modules.paletes.models import PaleteStatus as S
from app.modules.pedidos.domain import calcular_status
from app.modules.pedidos.models import PedidoStatus as P


def test_dividir_quantidade():
    assert dividir_quantidade(5000, 1200) == [1200, 1200, 1200, 1200, 200]
    assert dividir_quantidade(1000, 1000) == [1000]
    assert dividir_quantidade(10, 100) == [10]
    assert dividir_quantidade(0, 10) == []


def test_codigo():
    assert montar_codigo("45123", "9981", 3) == "45123-9981-003"


def test_cpf_cnpj():
    assert is_valid_cpf("529.982.247-25") and not is_valid_cpf("111.111.111-11") and not is_valid_cpf("123")
    assert is_valid_cnpj("11.222.333/0001-81") and not is_valid_cnpj("11.222.333/0001-82")


def test_estados_finais_nao_saem():
    assert not TRANSICOES[S.ENTREGUE] and not TRANSICOES[S.CANCELADO]
    assert pode_transitar(S.EM_TRANSITO, S.RECUSADO) and not pode_transitar(S.AGUARDANDO, S.ENTREGUE)


def test_status_pedido():
    assert calcular_status([]) == P.ABERTO
    assert calcular_status(["AGUARDANDO", "AGUARDANDO"]) == P.ABERTO
    assert calcular_status(["SEPARADO", "AGUARDANDO"]) == P.EM_SEPARACAO
    assert calcular_status(["EM_TRANSITO", "SEPARADO"]) == P.EM_TRANSITO
    assert calcular_status(["ENTREGUE", "EM_TRANSITO"]) == P.ENTREGA_PARCIAL
    assert calcular_status(["ENTREGUE", "ENTREGUE", "CANCELADO"]) == P.ENTREGUE
    assert calcular_status(["ENTREGUE", "RECUSADO"]) == P.COM_RECUSA
    # Todos os paletes cancelados NÃO cancelam o pedido: ele volta a ABERTO.
    # Cancelar o pedido é ação explícita (exige NF cancelada antes).
    assert calcular_status(["CANCELADO", "CANCELADO"]) == P.ABERTO
