import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirPagamento } from "@/src/utils/pagamento";

const brl = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const CAMPO: Record<string, any> = { ia: { ia: true }, folha: { folha: true }, peca: { peca: true }, marca_propria: { marca_propria: true }, assento: { assentos_extra: 1 } };

/** Cada serviço adicional à venda isoladamente, com preço mensal, situação e observação de uso. */
export function AdicionaisLista() {
  const router = useRouter();
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/office/adicionais").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!d) return <Text style={s.p}>Abra o Escritório para ver os adicionais.</Text>;
  const comprar = async (k: string) => {
    setBusy(k); setMsg(null);
    try {
      const r = await api<any>("/office/billing/orders", { method: "POST", body: JSON.stringify({ ...CAMPO[k], periodicidade: "mensal", forma: "UNDEFINED" }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: r.status === "pago" ? "Adicional liberado." : r.invoice_url ? "Abrimos o pagamento. O adicional entra quando o pagamento cair." : "Pedido criado. A equipe envia o link de pagamento." });
      load();
    } catch (e: any) { setMsg({ ok: false, t: /exige_recorrente/.test(String(e?.message)) ? "Este adicional precisa de uma assinatura ativa. Escolha um plano primeiro." : "Não foi possível criar o pedido agora." }); }
    finally { setBusy(null); }
  };
  return (
    <View style={{ gap: spacing.sm }} testID="adicionais-lista">
      {d.itens.map((x: any) => (
        <View key={x.chave} style={s.card} testID={`adicional-${x.chave}`}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
            <Text style={[s.t, { flex: 1 }]}>{x.nome}</Text>
            <Text style={s.preco}>{brl(x.preco)}/mês</Text>
          </View>
          <Text style={s.p}>{x.descricao}</Text>
          {x.obs ? <Text style={[s.p, { color: colors.warning }]} testID={`adicional-${x.chave}-obs`}>{x.obs}</Text> : null}
          {x.ativo ? <Text style={[s.p, { color: colors.success, fontWeight: "800" }]}>{x.incluso ? "Incluso no seu plano" : "Ativo"}</Text>
            : x.precisa_assinatura ? (
              <Pressable onPress={() => router.push("/planos" as any)} style={s.btnO} testID={`adicional-${x.chave}-plano`} accessibilityRole="button"><Text style={s.btnOT}>Precisa de assinatura · ver planos</Text></Pressable>
            ) : (
              <Pressable onPress={() => comprar(x.chave)} disabled={!!busy} style={[s.btn, busy === x.chave && { opacity: 0.6 }]} testID={`adicional-${x.chave}-comprar`} accessibilityRole="button">
                {busy === x.chave ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Contratar</Text>}
              </Pressable>
            )}
        </View>
      ))}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="adicionais-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  preco: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  btn: { minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1.5, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnOT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
