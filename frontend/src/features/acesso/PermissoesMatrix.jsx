// Matrizes de permissão. Duas visões do mesmo catálogo:
//  - PermissoesPorUsuario: cada linha = Herdar do cargo | Liberar | Negar, com o resultado efetivo ao lado
//  - PermissoesChecklist:  caixinhas simples (permissões PADRÃO de um cargo)

export function efetiva(chave, estado, cargoPerms, nivel, nivelMinimo) {
  const base = estado === 'negar' ? false : estado === 'liberar' ? true : cargoPerms.has(chave)
  if (!base) return 'nao'
  return nivel < nivelMinimo ? 'nivel' : 'sim'
}

export function PermissoesPorUsuario({ catalogo, cargoPerms, estado, onChange, nivel, disabled }) {
  return (
    <div className="perm-scroll">
      {catalogo.map((g) => (
        <div className="perm-group" key={g.grupo}>
          <h5>{g.grupo}</h5>
          {g.permissoes.map((p) => {
            const e = estado[p.chave] || 'herdar'
            const r = efetiva(p.chave, e, cargoPerms, nivel, p.nivel_minimo)
            return (
              <div className="perm-row" key={p.chave}>
                <div>
                  {p.descricao}
                  <br />
                  <small>
                    cargo: {cargoPerms.has(p.chave) ? 'tem' : 'não tem'}
                    {p.nivel_minimo ? ` • exige nível ${p.nivel_minimo}+` : ''}
                  </small>
                </div>
                <select value={e} disabled={disabled} onChange={(ev) => onChange(p.chave, ev.target.value)}>
                  <option value="herdar">Herdar do cargo</option>
                  <option value="liberar">Liberar</option>
                  <option value="negar">Negar</option>
                </select>
                <span className={`perm-eff ${r === 'sim' ? 'eff-on' : r === 'nivel' ? 'eff-lvl' : 'eff-off'}`}
                  title={r === 'nivel' ? `Liberada, mas o nível do cargo (${nivel}) é menor que ${p.nivel_minimo}` : ''}>
                  {r === 'sim' ? '✔ pode' : r === 'nivel' ? '⚠ nível' : '✖ não'}
                </span>
              </div>
            )
          })}
        </div>
      ))}
    </div>
  )
}

export function PermissoesChecklist({ catalogo, value, onToggle, disabled }) {
  return (
    <div className="perm-scroll">
      {catalogo.map((g) => (
        <div className="perm-group" key={g.grupo}>
          <h5>{g.grupo}</h5>
          {g.permissoes.map((p) => (
            <label className="perm-check" key={p.chave}>
              <input type="checkbox" checked={value.has(p.chave)} disabled={disabled} onChange={() => onToggle(p.chave)} />
              <span>{p.descricao}{p.nivel_minimo ? <small className="muted"> — exige nível {p.nivel_minimo}+</small> : null}</span>
            </label>
          ))}
        </div>
      ))}
    </div>
  )
}
