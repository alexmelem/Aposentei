import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",")}`;
const FORMAS: [string, string][] = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];

/** Créditos do mês acabando: aviso com o pacote adicional pronto para comprar, sem sair da página. */
export function CreditosAviso(p: { uso: any; pacotes: any[]; onDone: () => void }) {
  return compraNoApp() ? <CreditosAvisoCompra {...p} /> : null;  // iPhone: sem compra de créditos no app
}

function CreditosAvisoCompra({ uso, pacotes, onDone }: { uso: any; pacotes: any[]; onDone: () => void }) {
  const [pac, setPac] = useState<number>(pacotes?.[0]?.creditos || 0);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const comprar = async (forma: string) => {
    setBusy(forma); setMsg(null);
    try {
      const r = await api<any>("/consumidor/ilimitado/creditos", { method: "POST", body: JSON.stringify({ creditos: pac, forma }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: r.status === "pago" ? "Créditos adicionados." : "Abrimos o pagamento. Os créditos entram assim que for confirmado." });
      setTimeout(onDone, 2000);
    } catch (e: any) {
      let t = "Não foi possível comprar agora.";
      try { t = JSON.parse(e.message).texto || t; } catch {}
      setMsg({ ok: false, t: String(e?.message) === "cpf_obrigatorio" ? "Cadastre seu CPF em Conta para comprar." : t });
    } finally { setBusy(""); }
  };
  return (
    <View style={s.card} testID="creditos-aviso">
      <Text style={s.t}>Seus créditos estão acabando</Text>
      <Text style={s.p}>Restam {uso.restante} de {uso.limite} créditos neste mês. Os créditos renovam no próximo mês; para continuar agora, compre um pacote.</Text>
      <View style={s.row}>
        {pacotes.map((p) => (
          <Pressable key={p.creditos} testID={`creditos-aviso-pacote-${p.creditos}`} onPress={() => setPac(p.creditos)} style={[s.chip, pac === p.creditos && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: pac === p.creditos }}>
            <Text style={[s.chipT, pac === p.creditos && { color: colors.onBrandPrimary }]}>+{p.creditos} · {brl(p.valor)}</Text>
          </Pressable>
        ))}
      </View>
      <View style={s.row}>
        {FORMAS.map(([f, t]) => (
          <Pressable key={f} testID={`creditos-aviso-forma-${f}`} disabled={!!busy || !pac} onPress={() => comprar(f)} style={s.btn} accessibilityRole="button">
            {busy === f ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{t}</Text>}
          </Pressable>
        ))}
      </View>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="creditos-aviso-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: spacing.md, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { flex: 1, minWidth: 90, maxWidth: 220, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
