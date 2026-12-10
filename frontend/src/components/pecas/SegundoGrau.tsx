import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { PecaGuiada } from "@/src/components/pecas/PecaGuiada";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const FORMAS = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];

/** Segundo grau (ICR-10/11): nova contratação, pelo mesmo preço, liberada quando a decisão da Junta que manteve a negativa foi enviada. */
export function SegundoGrau(p: { sg: any; slug: string; onMudou: () => void; centavos?: number }) {
  return compraNoApp() || p.sg?.pedido?.status === "pago" ? <SegundoGrauTela {...p} /> : null;  // iPhone: sem contratação no app
}

function SegundoGrauTela({ sg, slug, onMudou, centavos }: { sg: any; slug: string; onMudou: () => void; centavos?: number }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const ped = sg.pedido;
  const contratar = async (forma: string) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/servicos/${slug}/pedido`, { method: "POST", body: JSON.stringify({ forma, grau: "segundo_grau" }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: r.status === "pago" ? "Segundo grau liberado." : r.invoice_url ? "Abrimos a página de pagamento." : "Pedido registrado. A equipe envia o link de pagamento." });
      onMudou();
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg({ ok: false, t: m.includes("GR-02") ? "Envie antes a decisão da Junta de Recursos." : m === "cpf_obrigatorio" ? "Para pagar, complete o CPF em Conta > Dados pessoais." : "Não foi possível contratar agora." });
    } finally { setBusy(false); }
  };
  if (sg.liberado) return (
    <View style={s.card} testID="segundo-grau">
      <Text style={s.h}>Recurso de segundo grau</Text>
      <PecaGuiada slug={slug} gerar="/pecas" listar="/pecas" arquivo={(id) => `/pecas/${id}/arquivo`} guiada grau="segundo_grau" testID="servico-peca2" />
    </View>
  );
  return (
    <View style={s.card} testID="segundo-grau">
      <Text style={s.h}>A Junta de Recursos manteve a negativa?</Text>
      <Text style={s.p}>Você pode recorrer de novo, ao segundo grau. É uma nova contratação, pelo mesmo preço do primeiro grau{centavos ? `: ${(centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}` : ""}.</Text>
      <Text style={[s.p, { color: sg.tem_decisao ? colors.success : colors.onSurface }]} testID="segundo-grau-passo1">
        1. {sg.tem_decisao ? "Decisão da Junta enviada." : "Envie a decisão da Junta de Recursos que manteve a negativa."}
      </Text>
      {!sg.tem_decisao ? (
        <Pressable testID="segundo-grau-enviar" onPress={() => router.push({ pathname: "/documents", params: { kind: "decisao_junta" } } as any)} style={s.btnO} accessibilityRole="button">
          <Text style={s.btnOT}>Enviar a decisão da Junta</Text>
        </Pressable>
      ) : ped && ["aguardando_pagamento", "aguardando_link"].includes(ped.status) ? (<>
        <Text style={s.p}>2. Pagamento do segundo grau aguardando confirmação.</Text>
        {ped.invoice_url ? <Pressable testID="segundo-grau-abrir" onPress={() => abrirPagamento(ped.invoice_url)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Abrir a página de pagamento</Text></Pressable> : null}
      </>) : (<>
        <Text style={s.p}>2. Contrate o segundo grau:</Text>
        <View style={s.row}>
          {FORMAS.map(([k, l]) => (
            <Pressable key={k} testID={`segundo-grau-pagar-${k}`} disabled={busy} onPress={() => contratar(k)} style={[s.btn, { flexGrow: 1 }]} accessibilityRole="button">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{l}</Text>}
            </Pressable>
          ))}
        </View>
      </>)}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="segundo-grau-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary, marginTop: spacing.md },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  btn: { minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
