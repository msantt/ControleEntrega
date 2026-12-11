// "Este computador": configuração da MÁQUINA, não da pessoa.
//
// Preferência de usuário (tema, página inicial...) mora no SERVIDOR e segue
// a pessoa em qualquer PC. Já o nome do PC é do aparelho: o João e a Maria
// usando o mesmo PC da expedição querem ver "PC Expedição 01" nas sessões.
// Por isso fica no localStorage do navegador e vai junto no login (client_id).
const KEY = 'ce_nome_pc'

export const estePc = {
  nome: () => localStorage.getItem(KEY) || '',
  definir: (nome) => {
    const limpo = (nome || '').trim().slice(0, 80)
    if (limpo) localStorage.setItem(KEY, limpo)
    else localStorage.removeItem(KEY)
  },
}
