/** Número com DDI 55 para o link wa.me (aceita 10 ou 11 dígitos, com ou sem 55). */
export const waDigits = (phone?: string | null) => {
  const d = (phone || "").replace(/\D/g, "").replace(/^55(?=\d{10,11}$)/, "");
  return d.length === 10 || d.length === 11 ? `55${d}` : "";
};
export const waLink = (phone: string | null | undefined, text: string) => `https://wa.me/${waDigits(phone)}?text=${encodeURIComponent(text)}`;
