import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",")}`;
const FORMAS: [string, string][] = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];

/** Serviços aguardando pagamento: o cliente marca quais quer juntar e paga tudo numa cobrança só. */
export function PagarJuntos(p: { itens: any[]; onDone: () => void }) {
  return compraNoApp() ? <PagarJuntosCompra {...p} /> : null;  // iPhone: sem pagamento no app
}

function PagarJuntosCompra({ itens, onDone }: { itens: any[]; onDone: () => void }) {
  const pend = itens.filter((f) => f.pendente_centavos && f.pedido_id);
  const chave = pend.map((f) => f.pedido_id).join(",");
  const [sel, setSel] = useState<string[]>(pend.map((f) => f.pedido_id));
  useEffect(() => { setSel(chave ? chave.split(",") : []); }, [chave]);  // lista recarregada: marca de novo o que está pendente
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  if (pend.length < 2) return null;
  const total = pend.filter((f) => sel.includes(f.pedido_id)).reduce((a, f) => a + f.pendente_centavos, 0);
  const toggle = (id: string) => setSel(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  const pagar = async (forma: string) => {
    setBusy(forma); setMsg(null);
    try {
      const r = await api<any>("/servicos/pagar-juntos", { method: "POST", body: JSON.stringify({ pedido_ids: sel, forma }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: `Cobrança única de ${brl(r.centavos)} criada para ${r.servicos.length} serviços. As cobranças separadas foram canceladas.` });
      setTimeout(onDone, 2500);
    } catch (e: any) {
      let t = "Não foi possível juntar agora. Tente de novo.";
      try { t = JSON.parse(e.message).texto || t; } catch {}
      if (String(e?.message) === "cpf_obrigatorio") t = "Para pagar, precisamos do seu CPF. Complete em Perfil > Dados pessoais.";
      setMsg({ ok: false, t });
    } finally { setBusy(""); }
  };
  return (
    <View style={s.card} testID="pagar-juntos">
      <Text style={s.t}>Pagar tudo numa cobrança só</Text>
      <Text style={s.p}>Marque os serviços que quer pagar juntos.</Text>
      {pend.map((f) => {
        const on = sel.includes(f.pedido_id);
        return (
          <Pressable key={f.pedido_id} testID={`pagar-juntos-${f.slug}`} onPress={() => toggle(f.pedido_id)} style={s.linha} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
            <View style={[s.box, on && s.boxOn]}>{on ? <Text style={s.check}>✓</Text> : null}</View>
            <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>{f.nome.split(" — ")[0]}</Text>
            <Text style={s.v}>{brl(f.pendente_centavos)}</Text>
          </Pressable>
        );
      })}
      <Text style={s.total} testID="pagar-juntos-total">Total: {brl(total)}</Text>
      {sel.length >= 2 ? (
        <View style={s.row}>
          {FORMAS.map(([f, t]) => (
            <Pressable key={f} testID={`pagar-juntos-forma-${f}`} disabled={!!busy} onPress={() => pagar(f)} style={s.btn} accessibilityRole="button">
              {busy === f ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{t}</Text>}
            </Pressable>
          ))}
        </View>
      ) : <Text style={s.p}>Marque pelo menos dois serviços para juntar.</Text>}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="pagar-juntos-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  v: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  total: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, textAlign: "right" },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  box: { width: 24, height: 24, borderRadius: 6, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  check: { color: colors.onBrandPrimary, fontWeight: "900", fontSize: 14 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  btn: { flex: 1, minWidth: 90, maxWidth: 220, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
