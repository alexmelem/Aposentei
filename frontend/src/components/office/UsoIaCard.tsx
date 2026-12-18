import { useCallback, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Uso com IA no mês (limite da assinatura por uso de dados), compra de pacote de usos adicionais e acesso ao assistente de IA. */
export function UsoIaCard() {
  const router = useRouter();
  const [u, setU] = useState<any>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useFocusEffect(useCallback(() => { api<any>("/office/uso").then(setU).catch(() => setU(null)); }, []));
  if (!u?.plano) return null;
  const comprar = async (n: number) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/billing/orders", { method: "POST", body: JSON.stringify({ pacote_usos: n, periodicidade: "mensal", forma: "UNDEFINED" }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg(r.status === "pago" ? "Créditos adicionais liberados." : r.invoice_url ? "Abrimos a página de pagamento. Os créditos entram quando o pagamento cair." : "Pedido criado. A equipe envia o link de pagamento.");
      api<any>("/office/uso").then(setU).catch(() => {});
    } catch { setMsg("Não foi possível criar o pedido agora."); } finally { setBusy(false); }
  };
  const avulsos = (u.extras || 0) + (u.pacote || 0);  // créditos avulsos comprados (valem 12 meses) entram depois dos do mês
  const fim = u.usados >= u.limite && !avulsos;
  return (
    <View style={[s.card, fim && { borderColor: colors.error }]} testID="painel-uso-ia">
      <Text style={s.h}>Créditos de IA neste mês</Text>
      <Text style={s.big} testID="painel-uso-n">{Math.min(u.usados, u.limite)} de {u.limite}{avulsos ? ` · ${avulsos} avulsos` : ""}</Text>
      <Text style={s.small}>A assinatura libera qualquer serviço do seu perfil, sem cobrar por serviço. Cada serviço usa os créditos dele; são {u.limite} créditos por mês, renovados todo mês.</Text>
      {!fim && u.limite && u.usados >= Math.ceil(u.limite * 0.8) ? <Text style={[s.small, { color: colors.warning, fontWeight: "700" }]} testID="painel-uso-80">Você já usou mais de 80% dos créditos do mês. Compre um pacote para não parar antes do próximo mês.</Text> : null}
      {fim ? <Text style={[s.small, { color: colors.error, fontWeight: "700" }]} testID="painel-uso-fim">Limite do mês atingido. Compre um pacote para continuar agora.</Text> : null}
      <Text style={s.lbl}>Créditos avulsos · R$ 5,00 cada · valem 12 meses</Text>
      <View style={s.row}>
        {u.pacotes.map((p: any) => (
          <Pressable key={p.usos} testID={`painel-pacote-${p.usos}`} disabled={busy} onPress={() => comprar(p.usos)} accessibilityRole="button" style={({ pressed }) => [s.pk, pressed && { opacity: 0.8 }]}>
            <Text style={s.pkN}>+{p.usos}</Text><Text style={s.small}>{brl(p.valor)}</Text>{p.desconto_pct ? <Text style={[s.small, { color: colors.success, fontWeight: "800" }]} testID={`painel-pacote-desc-${p.usos}`}>−{p.desconto_pct}%</Text> : null}
          </Pressable>
        ))}
      </View>
      {msg ? <Text style={s.small} testID="painel-uso-msg">{msg}</Text> : null}
      <Pressable testID="painel-extrato" onPress={() => router.push("/creditos-extrato" as any)} style={s.ghost} accessibilityRole="button">
        <Text style={s.ghostT}>Ver extrato de créditos: compras, gastos e vencimentos</Text>
      </Pressable>
      {u.ia.ativa ? (
        <Pressable testID="painel-assistente" onPress={() => router.push("/assistente-ia" as any)} style={s.cta} accessibilityRole="button">
          <Text style={s.ctaT}>{u.ia.restante != null ? `Conversar com a IA (${u.ia.restante} conversas restantes)` : "Conversar com a IA (1 crédito por pergunta)"}</Text>
        </Pressable>
      ) : !compraNoApp() ? null : (
        <Pressable testID="painel-ia-contratar" onPress={() => router.push("/planos" as any)} style={s.ghost} accessibilityRole="button">
          <Text style={s.ghostT}>Escolha um plano para conversar com a IA (incluída em todos os planos)</Text>
        </Pressable>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  big: { fontSize: 24, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  pk: { flexGrow: 1, flexBasis: "30%", minWidth: 96, minHeight: 64, paddingHorizontal: spacing.xs, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  pkN: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  cta: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  ghost: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ghostT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
