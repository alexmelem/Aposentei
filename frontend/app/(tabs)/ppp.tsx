import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { AiNotice } from "@/src/components/AiNotice";
import { PreviewNotice, DOCS_DECLARATION } from "@/src/components/PreviewNotice";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

type Order = { ppp_id: string; status: "aguardando_pagamento" | "pago" | "liberado"; status_label: string; value: number; invoice_url?: string | null; files?: string[]; created_at: string; released_at?: string | null; parecer?: string | null };
type PppDoc = { doc_id: string; filename: string; created_at: string };

const ERR: Record<string, string> = {
  cpf_obrigatorio: "Cadastre seu CPF no Perfil antes de pedir a análise.",
  ppp_obrigatorio: "Envie o seu PPP antes de pedir a análise.",
  declaracao_obrigatoria: "Marque a declaração para continuar.",
};
const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Aba "Análise PPP": o cliente envia o PPP, paga (boleto, PIX ou cartão) e recebe um parecer revisado por advogado. */
export default function Ppp() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [data, setData] = useState<{ price: number; orders: Order[]; documents: PppDoc[] } | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [declared, setDeclared] = useState(false);
  const [busy, setBusy] = useState<"up" | "order" | "load" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [again, setAgain] = useState(false);

  const load = useCallback(async () => {
    setBusy((b) => b ?? "load");
    try { setData(await api<any>("/ppp")); } catch { setErr("Não foi possível carregar. Puxe a tela para baixo para tentar de novo."); }
    finally { setBusy((b) => (b === "load" ? null : b)); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const price = brl(data?.price ?? 300);
  const open = data?.orders.find((o) => o.status !== "liberado");
  const released = (data?.orders || []).filter((o) => o.status === "liberado");
  const showForm = !!data && !open && (released.length === 0 || again);

  const upload = async () => {
    setErr(null);
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const f = r.assets[0];
    setBusy("up");
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${t}` }, fields: { kind: "ppp" }, files: { file: { uri: f.uri, name: f.name || "ppp.pdf", mimeType: f.mimeType || "application/pdf" } } });
      const doc = await res.json();
      if (!res.ok) throw new Error();
      setSelected((s) => [...s, doc.doc_id]);
      await load();
    } catch { setErr("Não foi possível enviar o arquivo. Tente de novo."); }
    finally { setBusy(null); }
  };

  const order = async () => {
    setErr(null);
    if (selected.length === 0) return setErr(ERR.ppp_obrigatorio);
    if (!declared) return setErr(ERR.declaracao_obrigatoria);
    setBusy("order");
    try {
      const o = await api<Order>("/ppp", { method: "POST", body: JSON.stringify({ doc_ids: selected, declared: true }) });
      setAgain(false); setSelected([]); setDeclared(false);
      await load();
      if (o.invoice_url) Linking.openURL(o.invoice_url);
    } catch (e: any) { setErr(ERR[e.message] || "Não foi possível registrar o pedido agora. Tente de novo."); }
    finally { setBusy(null); }
  };

  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <View style={styles.root} testID="ppp-screen">
      <ScrollView contentContainerStyle={{ padding: spacing.md, paddingTop: insets.top + spacing.lg, gap: spacing.md, paddingBottom: spacing.xxl }}
        refreshControl={<RefreshControl refreshing={busy === "load"} onRefresh={load} tintColor={colors.brandPrimary} />}>
        <Text style={styles.title}>Análise do PPP</Text>
        <Text style={styles.lead}>O PPP é o documento que a empresa entrega mostrando se você trabalhou com barulho, calor, produtos químicos ou outros riscos. Com ele, esse tempo pode valer mais para a sua aposentadoria.</Text>

        <View style={styles.price} testID="ppp-price">
          <MaterialCommunityIcons name="file-certificate" size={40} color={colors.onBrandPrimary} />
          <View style={{ flex: 1 }}>
            <Text style={styles.priceT}>Parecer por escrito: {price}</Text>
            <Text style={styles.priceS}>Revisado por advogado. Pague por boleto, PIX ou cartão.</Text>
          </View>
        </View>

        {!data && busy === "load" ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : null}

        {open?.status === "aguardando_pagamento" ? (
          <View style={styles.card} testID="ppp-waiting-payment">
            <Text style={styles.h}>Falta o pagamento</Text>
            <Text style={styles.t}>Recebemos o seu PPP{open.files?.length ? ` (${open.files.length} arquivo${open.files.length > 1 ? "s" : ""})` : ""}. O parecer começa a ser feito assim que o pagamento de {brl(open.value)} for confirmado.</Text>
            {open.invoice_url ? (
              <PrimaryButton testID="ppp-pay" title={`Pagar ${brl(open.value)} (boleto, PIX ou cartão)`} onPress={() => Linking.openURL(open.invoice_url!)}
                icon={<MaterialCommunityIcons name="cash-multiple" size={26} color={colors.onBrandPrimary} />} />
            ) : (
              <Text style={styles.warn} testID="ppp-pay-offline">O pagamento on-line não está disponível agora. Nossa equipe vai entrar em contato para combinar o pagamento.</Text>
            )}
            <PrimaryButton testID="ppp-refresh" title="Já paguei — atualizar" variant="outline" onPress={load} loading={busy === "load"} />
          </View>
        ) : null}

        {open?.status === "pago" ? (
          <View style={[styles.card, { borderColor: colors.success }]} testID="ppp-in-progress">
            <MaterialCommunityIcons name="progress-clock" size={36} color={colors.success} />
            <Text style={styles.h}>Pagamento recebido. Parecer em elaboração</Text>
            <Text style={styles.t}>Seu PPP está sendo analisado e o parecer será revisado por um advogado. Avisaremos aqui no app e por e-mail quando estiver pronto.</Text>
          </View>
        ) : null}

        {showForm ? (
          <View style={styles.card} testID="ppp-form">
            <Text style={styles.h}>1. Envie o seu PPP</Text>
            <Text style={styles.t}>Peça o PPP no RH da empresa onde trabalhou. Pode ser PDF ou foto bem nítida de todas as páginas.</Text>
            {(data?.documents || []).map((d) => (
              <Pressable key={d.doc_id} testID={`ppp-doc-${d.doc_id}`} onPress={() => toggle(d.doc_id)} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: selected.includes(d.doc_id) }}>
                <MaterialCommunityIcons name={selected.includes(d.doc_id) ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
                <Text style={styles.t} numberOfLines={2}>{d.filename} · {new Date(d.created_at).toLocaleDateString("pt-BR")}</Text>
              </Pressable>
            ))}
            <PrimaryButton testID="ppp-upload" title="Enviar arquivo (PDF ou foto)" variant="outline" loading={busy === "up"} onPress={upload}
              icon={<MaterialCommunityIcons name="file-upload" size={26} color={colors.brandPrimary} />} />
            <Pressable testID="ppp-camera" onPress={() => router.push({ pathname: "/documents", params: { kind: "ppp" } })} style={styles.link} accessibilityRole="button">
              <Text style={styles.linkT}>Prefiro tirar foto com a câmera</Text>
            </Pressable>

            <Text style={styles.h}>2. Sua declaração</Text>
            <Pressable testID="ppp-declare" onPress={() => setDeclared(!declared)} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: declared }}>
              <MaterialCommunityIcons name={declared ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
              <Text style={styles.t}>{DOCS_DECLARATION}</Text>
            </Pressable>

            <Text style={styles.h}>3. Pagamento</Text>
            <PrimaryButton testID="ppp-order" title={`Pedir análise e pagar ${price}`} loading={busy === "order"} onPress={order}
              icon={<MaterialCommunityIcons name="cash-multiple" size={26} color={colors.onBrandPrimary} />} />
          </View>
        ) : null}

        {err ? <Text style={styles.err} testID="ppp-error">{err}</Text> : null}

        {released.map((o) => (
          <View key={o.ppp_id} style={styles.card} testID={`ppp-parecer-${o.ppp_id}`}>
            <Text style={styles.h}>Parecer do seu PPP</Text>
            {o.released_at ? <Text style={styles.fine}>Liberado em {new Date(o.released_at).toLocaleDateString("pt-BR")}</Text> : null}
            <Text style={styles.t} selectable>{o.parecer}</Text>
            {o.parecer ? <ListenButton text={o.parecer} testID={`ppp-listen-${o.ppp_id}`} /> : null}
          </View>
        ))}
        {released.length > 0 && !open && !again ? (
          <PrimaryButton testID="ppp-new" title={`Pedir análise de outro PPP (${price})`} variant="outline" onPress={() => setAgain(true)} />
        ) : null}

        <PreviewNotice testID="ppp-preview-notice" />
        <AiNotice testID="ppp-ai-notice" />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  title: { fontSize: fontSize.xl, fontWeight: "900", color: colors.onSurface },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  price: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  priceT: { fontSize: fontSize.lg, fontWeight: "900", color: colors.onBrandPrimary },
  priceS: { fontSize: fontSize.sm, color: colors.onBrandPrimary, lineHeight: 22 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", minHeight: 48 },
  link: { minHeight: 48, justifyContent: "center", alignItems: "center" },
  linkT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.base, textDecorationLine: "underline" },
  warn: { fontSize: fontSize.base, color: colors.warning, fontWeight: "700", lineHeight: 26 },
  fine: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
