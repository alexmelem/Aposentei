import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;
type Item = { requisito: string; situacao: string; base_legal?: string; detalhe?: string; consequencia?: string; como_corrigir?: string };
type Conf = { conf_id: string; created_at: string; result: { beneficio?: string; itens: Item[]; sintese?: { item: string; efeito: string }[]; conclusao?: string; normas?: string[] } };

/** Conferência formal por IA (créditos pré-pagos): cada requisito da lei como Cumprido / Não Cumprido + síntese matemática. Sem parecer jurídico. */
export default function Conferencia() {
  const router = useRouter();
  const [d, setD] = useState<{ balance: number; price: number; history: any[]; conferences: Conf[] } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/credits").then(setD).catch(() => setMsg({ ok: false, t: "Não foi possível carregar. Verifique a internet." })); }, []);
  useFocusEffect(load);

  const buy = async (qty: number, installments = 1) => {
    setBusy(installments > 1 ? "buy2x" : `buy${qty}`); setMsg(null);
    try { const r = await api<any>("/credits/buy", { method: "POST", body: JSON.stringify({ qty, installments }) }); if (r.invoice_url) Linking.openURL(r.invoice_url); setMsg({ ok: true, t: "Pague por PIX ou cartão. Os créditos entram sozinhos depois do pagamento." }); load(); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("cpf") ? "Complete o seu CPF no Perfil para comprar." : "Não foi possível gerar o pagamento." }); }
    finally { setBusy(null); }
  };
  const run = async () => {
    setBusy("run"); setMsg(null);
    try { await api("/conference", { method: "POST" }); load(); setMsg({ ok: true, t: "Conferência pronta. Veja abaixo." }); }
    catch (e: any) {
      const k = String(e?.message || "");
      setMsg({ ok: false, t: k.includes("sem_cnis_ppp") ? "Envie primeiro o seu CNIS ou PPP (foto ou PDF) na tela Documentos." : k.includes("sem_creditos") ? "Você não tem créditos. Compre abaixo." : "A IA não conseguiu agora. O seu crédito foi devolvido." });
    } finally { setBusy(null); }
  };
  const last = d?.conferences?.[0];
  const pending = (d?.history || []).find((h) => h.status === "aguardando_pagamento");

  return (
    <View style={styles.root}>
      <ScreenHeader title="Conferência por IA" />
      <ScrollView contentContainerStyle={styles.body} testID="conferencia-screen">
        <Text style={styles.lead}>A IA confere o seu CNIS e o seu PPP item por item, conforme a EC 103/2019, a Lei 8.213/91 e o Decreto 3.048/99. Cada requisito aparece como Cumprido ou Não Cumprido, com o efeito na simulação.</Text>
        <Text style={styles.small}>É uma conferência matemática feita por software. Não é parecer jurídico e não substitui advogado.</Text>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={styles.wallet} testID="credits-wallet">
            <MaterialCommunityIcons name="wallet" size={26} color={colors.brandPrimary} />
            <View style={{ flex: 1 }}>
              <Text style={styles.b} testID="credits-balance">{d.balance} crédito(s)</Text>
              <Text style={styles.small}>1 crédito = análise do CNIS/PPP e emissão do CNIS · {brl(d.price)} (PIX ou cartão, ou cartão em até 2x com a taxa do parcelamento)</Text>
            </View>
          </View>
          <PrimaryButton testID="conference-run" title="Conferir meu CNIS/PPP (1 crédito)" loading={busy === "run"} disabled={!!busy || d.balance < 1} onPress={run} />
          <View style={styles.row}>
            <View style={{ flex: 1 }}><PrimaryButton testID="credits-buy-1" title={`Comprar à vista (${brl(d.price)})`} variant="outline" loading={busy === "buy1"} disabled={!!busy} onPress={() => buy(1)} /></View>
            <View style={{ flex: 1 }}><PrimaryButton testID="credits-buy-2x" title="1 crédito em 2x" variant="outline" loading={busy === "buy2x"} disabled={!!busy} onPress={() => buy(1, 2)} /></View>
          </View>
          {pending?.invoice_url ? <Pressable testID="credits-pending" onPress={() => Linking.openURL(pending.invoice_url)}><Text style={styles.link}>Pagamento em aberto ({brl(pending.value)}) — toque para pagar</Text></Pressable> : null}
          {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="conference-msg">{msg.t}</Text> : null}
          {last ? (
            <View style={styles.card} testID="conference-result">
              <Text style={styles.b}>{last.result.beneficio || "Conferência"} · {new Date(last.created_at).toLocaleDateString("pt-BR")}</Text>
              {last.result.itens.map((it, i) => {
                const ok = /^cumprido/i.test(it.situacao);
                return (
                  <View key={i} style={styles.item}>
                    <MaterialCommunityIcons name={ok ? "check-circle" : "close-circle"} size={22} color={ok ? colors.success : colors.error} />
                    <View style={{ flex: 1 }}>
                      <Text style={styles.t}><Text style={{ fontWeight: "800" }}>{it.requisito}</Text> — {ok ? "Cumprido" : "Não Cumprido"}</Text>
                      {it.detalhe ? <Text style={styles.small}>{it.detalhe}</Text> : null}
                      {it.base_legal ? <Text style={styles.small}>{it.base_legal}</Text> : null}
                      {!ok && it.consequencia ? <Text style={styles.t} testID={`conf-item-consequencia-${i}`}><Text style={{ fontWeight: "800" }}>Pode resultar em: </Text>{it.consequencia}</Text> : null}
                      {!ok && it.como_corrigir ? <Text style={styles.t} testID={`conf-item-corrigir-${i}`}><Text style={{ fontWeight: "800" }}>Como corrigir: </Text>{it.como_corrigir}</Text> : null}
                    </View>
                  </View>
                );
              })}
              {last.result.sintese?.length ? (<>
                <Text style={[styles.b, { marginTop: spacing.sm }]}>Síntese matemática</Text>
                {last.result.sintese.map((s, i) => <Text key={i} style={styles.t}>• {s.item}: <Text style={{ fontWeight: "800" }}>{s.efeito}</Text></Text>)}
              </>) : null}
              {last.result.conclusao ? (
                <View style={styles.conclusion} testID="conference-conclusao">
                  <Text style={styles.b}>Conclusão</Text>
                  <Text style={styles.t}>{last.result.conclusao}</Text>
                  {last.result.normas?.length ? <Text style={styles.small}>Base: {last.result.normas.join(" · ")}</Text> : null}
                </View>
              ) : null}
              <Text style={styles.small}>Estimativas geradas por software com base na Lei 8.213/91 e na IN PRES/INSS 128/2022. Não são parecer jurídico e não substituem advogado.</Text>
            </View>
          ) : <PrimaryButton testID="conference-go-docs" title="Enviar CNIS ou PPP (foto ou PDF)" variant="secondary" onPress={() => router.push("/documents")} />}
        </>)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  wallet: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.sm },
  link: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  item: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  conclusion: { gap: spacing.xs, marginTop: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
});
