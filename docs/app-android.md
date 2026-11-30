# Contrato do app Android de bipagem

A bipagem **só** é aceita de um aparelho cadastrado. O navegador não registra leituras (o servidor responde `403`).
Quem cadastra o aparelho: Administração → **Dispositivos de bipagem** (nível 3+, permissão `dispositivos:gerenciar`).
O token (`dsp_…`) aparece **uma vez**; o app guarda no armazenamento seguro (EncryptedSharedPreferences/Keystore).

Cada leitura leva **duas credenciais**: o token do aparelho (quem lê) e o login do operador (quem está usando).
Assim o histórico do palete mostra *quem* bipou e em *qual aparelho*.

## Fluxo do app
1. **Login do operador** — `POST /auth/login` (form `username=<email>&password=<senha>`) → `{ "access_token": "…" }`.
2. `GET /auth/me` → `permissoes` do operador (o app só mostra as ações que ele pode fazer: `paletes:separar`, `paletes:carregar`, …).
3. Para "Carregar": `GET /entregadores/?limit=200` (lista de entregadores ativos).
4. **Leitura** (câmera ou leitor do coletor lê o QR/código `PEDIDO-NF-SEQ`, ex.: `45123-9981-001`):

```bash
curl -X POST https://SEU_SERVIDOR/paletes/scan \
  -H "Authorization: Bearer <access_token do operador>" \
  -H "X-Device-Token: dsp_xxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{"codigo":"45123-9981-001","para":"SEPARADO"}'
```
`para`: `SEPARADO | CARREGADO | EM_TRANSITO | ENTREGUE | RECUSADO | DEVOLVIDO | AGUARDANDO | CANCELADO`
- `CARREGADO` exige `"entregador_codigo":"ENT0001"`; `RECUSADO` exige `"motivo":"…"` (mín. 3 letras).
- Sucesso `200` → palete atualizado (status, quantidade, cliente, `proximos`…). O painel web atualiza ao vivo.

## Erros que o app deve tratar
| HTTP | Quando | O que mostrar |
|---|---|---|
| 401 | login expirou / usuário desativado | voltar ao login |
| 403 | token do aparelho ausente, inválido ou bloqueado; ou operador sem permissão para essa ação | mostrar `detail` |
| 404 | código não existe | "Etiqueta não encontrada" |
| 409 | transição inválida / já estava nesse status | mostrar `detail` (ex.: "já está em SEPARADO") |
| 422 | corpo inválido | bug do app |

O `detail` já vem em português, pronto para exibir. Bipar duas vezes o mesmo palete dá `409` (seguro repetir).
**Offline:** o servidor não guarda fila; se o app quiser trabalhar sem rede, ele enfileira localmente e reenvia na ordem (um `409` no reenvio significa "já foi registrado").
Use sempre **HTTPS** em produção (o token do aparelho trafega no cabeçalho).
