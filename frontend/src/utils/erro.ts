/** Mensagem de erro em linguagem simples (nunca JSON nem código HTTP na tela). */
export function msgErro(e: any, padrao = "Não foi possível concluir agora. Tente de novo."): string {
  const m = String(e?.message || "");
  try {
    const j = JSON.parse(m);
    if (j && typeof j === "object" && !Array.isArray(j) && j.texto) return j.texto;
    if (Array.isArray(j)) return "Confira os dados digitados.";
    if (j && typeof j === "object") return padrao;
  } catch {}
  if (/^HTTP 5\d\d/.test(m) || m === "Failed to fetch" || m.includes("Network")) return "O servidor demorou para responder. Tente de novo em um minuto.";
  if (m === "saldo_insuficiente") return "Créditos insuficientes.";
  if (m === "servico_nao_pago") return "Este serviço ainda não foi pago.";
  if (!m || /^HTTP \d/.test(m) || /^[a-z_]+$/.test(m)) return padrao;
  return m;
}
