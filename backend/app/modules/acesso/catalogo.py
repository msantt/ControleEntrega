"""Catálogo de permissões. Mora no CÓDIGO (não no banco) de propósito: cada chave aqui
corresponde a uma checagem real no código; permissão no banco sem código por trás não protegeria nada.
O banco guarda apenas QUEM tem QUAL chave (cargo_permissoes / usuario_permissoes)."""

# (chave, descrição, nível mínimo do cargo para exercer — 0 = sem exigência)
GRUPOS: list[tuple[str, list[tuple[str, str, int]]]] = [
    ("Cadastros", [
        ("clientes:ver", "Ver clientes", 0),
        ("clientes:editar", "Criar/editar/excluir clientes", 0),
        ("entregadores:ver", "Ver entregadores", 0),
        ("entregadores:editar", "Criar/editar/excluir entregadores", 0),
        ("materiais:ver", "Ver materiais", 0),
        ("materiais:editar", "Criar/editar/excluir materiais", 0),
    ]),
    ("Pedidos e faturamento", [
        ("pedidos:ver", "Ver pedidos e NFs", 0),
        ("pedidos:criar", "Criar/editar pedidos", 0),
        ("pedidos:excluir", "Excluir pedidos", 3),
        ("nf:criar", "Registrar NF (faturamento)", 0),
        ("nf:excluir", "Excluir NF", 3),
    ]),
    ("Paletes e bipagem", [
        ("paletes:ver", "Ver/consultar paletes", 0),
        ("paletes:gerar", "Gerar paletes e etiquetas", 0),
        ("paletes:separar", "Bipar: separar", 0),
        ("paletes:carregar", "Bipar: carregar no veículo", 0),
        ("paletes:despachar", "Bipar: saída em trânsito", 0),
        ("paletes:entregar", "Bipar: entregue ao cliente", 0),
        ("paletes:recusar", "Bipar: recusa do cliente", 0),
        ("paletes:devolver", "Bipar: devolvido à fábrica", 0),
        ("paletes:reabrir", "Bipar: reabrir/voltar etapa", 0),
        ("paletes:cancelar", "Cancelar palete", 3),
    ]),
    ("Despacho", [
        ("despacho:ver", "Ver dashboard e mapa de despacho", 0),
    ]),
    ("Relatórios", [
        # Os relatórios de faturamento/entregas/paletes parados usam a mesma
        # permissão de LEITURA do dado de origem (pedidos:ver, paletes:ver):
        # não mostram nada que a pessoa já não veja nas listagens.
        # Produtividade por PESSOA é diferente: expõe desempenho individual
        # de colegas — por isso tem chave própria e exige nível 3.
        ("relatorios:equipe", "Ver produtividade da equipe (bipagens por pessoa)", 3),
    ]),
    ("Acesso", [
        ("usuarios:gerenciar", "Convidar e gerenciar usuários e permissões individuais", 3),
        ("cargos:gerenciar", "Gerenciar setores, cargos e permissões dos cargos", 4),
        ("dispositivos:gerenciar", "Cadastrar e bloquear dispositivos de bipagem (coletores/app Android)", 3),
    ]),
]

TODAS: dict[str, str] = {k: d for _, itens in GRUPOS for k, d, _ in itens}
NIVEL_MINIMO: dict[str, int] = {k: n for _, itens in GRUPOS for k, _, n in itens if n}

# bipar para o status X exige a permissão Y
PERM_POR_STATUS: dict[str, str] = {
    "SEPARADO": "paletes:separar",
    "CARREGADO": "paletes:carregar",
    "EM_TRANSITO": "paletes:despachar",
    "ENTREGUE": "paletes:entregar",
    "RECUSADO": "paletes:recusar",
    "DEVOLVIDO": "paletes:devolver",
    "AGUARDANDO": "paletes:reabrir",
    "CANCELADO": "paletes:cancelar",
}

NIVEL_ADMIN = 99
