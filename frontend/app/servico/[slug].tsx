import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { DESTINO } from "@/src/components/home/Vitrine";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (c?: number | null) => (c == null ? "" : `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`);
const FORMAS = [["PIX", "Pix", "Confirmação em minutos"], ["BOLETO", "Boleto", "Compensa em até 3 dias úteis"], ["CREDIT_CARD", "Cartão de crédito", "Confirmação imediata"]];

/** Link de serviço leva ao pagamento: o que é, quanto custa (em real) e a forma de pagamento. Gratuito segue direto para o fluxo. */
export default function Servico() {
  const router = useRouter();
  const { slug = "" } = useLocalSearchParams<{ slug: string }>();
  const [item, setItem] = useState<any>(null);
  const [per, setPer] = useState<"mensal" | "anual">("mensal");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useEffect(() => { api<any>("/catalogo?perfil=consumidor").then((r) => setItem((r.itens || []).find((i: any) => i.slug === slug) || false)).catch(() => setItem(false)); }, [slug]);

  const seguir = () => router.replace((DESTINO[slug] || { pathname: "/(tabs)" }) as any);
  const pagar = async (forma: string) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/servicos/${slug}/pedido`, { method: "POST", body: JSON.stringify({ forma, periodicidade: per }) });
      if (r.status === "pago") { setMsg({ ok: true, t: r.isento ? "Liberado sem custo (conta interna)." : "Serviço liberado." }); return; }
      if (r.invoice_url) Linking.openURL(r.invoice_url);
      setMsg({ ok: true, t: r.invoice_url ? "Abrimos a página de pagamento. O serviço começa quando o pagamento for confirmado." : "Pedido registrado. A equipe envia o link de pagamento." });
    } catch (e: any) {
      if (String(e?.message) === "cpf_obrigatorio") { setMsg({ ok: false, t: "Para pagar, precisamos do seu CPF. Complete em Conta > Dados pessoais." }); return; }
      setMsg({ ok: false, t: "Não foi possível criar o pagamento agora. Tente de novo." });
    } finally { setBusy(false); }
  };

  const assin = item?.modelo === "assinatura";
  const preco = assin ? (per === "anual" ? item?.preco_anual_centavos : item?.preco_mensal_centavos) : item?.preco_centavos;
  return (
    <View style={s.root}>
      <ScreenHeader title="Contratar serviço" />
      <ScrollView contentContainerStyle={s.scroll}>
        {item === null ? <ActivityIndicator color={colors.brandPrimary} /> : item === false ? <Text style={s.lead}>Serviço não encontrado.</Text> : (<>
          <View style={s.card} testID="servico-resumo">
            <Text style={s.ato}>{item.ato}</Text>
            <Text style={s.h1}>{item.nome}</Text>
            <Text style={s.preco} testID="servico-preco">{preco ? `${brl(preco)}${assin ? (per === "anual" ? " por ano" : " por mês") : ""}` : "Gratuito"}</Text>
          </View>
          {assin ? (
            <View style={s.toggle}>
              {(["mensal", "anual"] as const).map((p) => (
                <Pressable key={p} testID={`servico-${p}`} onPress={() => setPer(p)} accessibilityRole="radio" accessibilityState={{ selected: per === p }} style={[s.tg, per === p && s.tgOn]}>
                  <Text style={[s.tgT, per === p && { color: colors.onBrandPrimary }]}>{p === "mensal" ? "Mensal" : "Anual"}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}
          {msg?.ok ? (<>
            <Text style={[s.lead, { color: colors.success }]} testID="servico-msg">{msg.t}</Text>
            <Pressable testID="servico-seguir" onPress={seguir} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Continuar</Text></Pressable>
          </>) : !preco ? (
            <Pressable testID="servico-seguir" onPress={seguir} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Começar agora</Text></Pressable>
          ) : (<>
            <Text style={s.h2}>Como você quer pagar?</Text>
            {FORMAS.map(([f, t, d]) => (
              <Pressable key={f} testID={`servico-forma-${f}`} disabled={busy} onPress={() => pagar(f)} accessibilityRole="button" style={({ pressed }) => [s.forma, pressed && { borderColor: colors.brandPrimary }]}>
                <View style={{ flex: 1 }}><Text style={s.formaT}>{t}</Text><Text style={s.small}>{d}</Text></View>
                <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
              </Pressable>
            ))}
            {busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
            {msg && !msg.ok ? <Text style={[s.lead, { color: colors.error }]} testID="servico-msg">{msg.t}</Text> : null}
          </>)}
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 640, alignSelf: "center" },
  card: { padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, gap: spacing.xs },
  ato: { fontSize: fontSize.sm, fontWeight: "600", color: colors.brandPrimary },
  h1: { fontSize: 26, lineHeight: 32, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  preco: { fontSize: 28, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
  toggle: { flexDirection: "row", borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: "hidden" },
  tg: { flex: 1, minHeight: 52, alignItems: "center", justifyContent: "center" },
  tgOn: { backgroundColor: colors.brandPrimary },
  tgT: { fontSize: fontSize.base, fontWeight: "700", color: colors.muted },
  forma: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 72, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  formaT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
