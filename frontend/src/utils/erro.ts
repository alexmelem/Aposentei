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
  if (m === "conta_bloqueada") return "Sua conta está bloqueada. Fale com a equipe pelo e-mail de suporte.";
  if (m === "crm_teste_usado") return "O teste grátis do CRM já foi usado neste espaço.";
  if (m === "crm_inativo" || m === "crm_plano") return "O CRM vem incluído nos planos Intermediário, Pró e Volume. Mude de plano em Planos para usar.";
  if (m === "whatsapp_nao_conectado") return "Conecte o WhatsApp do espaço primeiro.";
  if (m === "whatsapp_indisponivel") return "O WhatsApp não respondeu agora. Tente de novo em instantes.";
  if (m === "area_invalida") return "Escolha uma das áreas da lista.";
  if (m === "ai_failed") return "A IA não conseguiu responder agora. Tente de novo em instantes.";
  if (m === "disparo_em_andamento") return "Já há um disparo em andamento. Espere terminar ou pare o envio.";
  if (m === "sem_destinatarios") return "Ninguém nas etapas escolhidas tem WhatsApp válido.";
  if (m === "sem_conta_aberta") return "Ninguém nas etapas escolhidas tem conta a receber em aberto no Financeiro.";
  if (m === "disparo_grande") return "Máximo de 300 pessoas por disparo. Escolha menos etapas.";
  if (m === "conversa_vazia") return "Esta conversa ainda não tem mensagens.";
  if (m === "so_proprietario") return "Só o proprietário pode fazer isso.";
  if (m === "responsavel_invalido") return "Escolha alguém da equipe ativa.";
  if (m === "servico_nao_pago") return "Este serviço ainda não foi pago.";
  if (!m || /^HTTP \d/.test(m) || /^[a-z_]+$/.test(m)) return padrao;
  return m;
}
