import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, RefreshControl, ScrollView, Share, StyleSheet, Text, TextInput, View } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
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
import { SpecialWorkQuestion, SpecialWork } from "@/src/components/SpecialWorkQuestion";
import { ReportAnswer } from "@/src/components/ReportAnswer";

type Order = { ppp_id: string; status: "aguardando_pagamento" | "pago" | "liberado"; status_label: string; value: number; invoice_url?: string | null; files?: string[]; created_at: string; released_at?: string | null; parecer?: string | null; pdf_url?: string | null; lawyer_name?: string | null; lawyer_oab?: string | null };
type PppDoc = { doc_id: string; filename: string; created_at: string };

const ERR: Record<string, string> = {
  cpf_obrigatorio: "Cadastre seu CPF no Perfil antes de pedir a análise.",
  ppp_obrigatorio: "Envie o seu PPP antes de pedir a análise.",
  declaracao_obrigatoria: "Marque a declaração para continuar.",
};
const GUIDE = [
  { t: "Peça no RH da empresa", d: "Ligue, mande e-mail ou vá ao setor de Recursos Humanos (ou Departamento Pessoal) de cada empresa onde trabalhou com risco e peça o seu PPP. A empresa é obrigada a entregar, sem cobrar nada." },
  { t: "Trabalhou depois de 2023?", d: "Para períodos a partir de janeiro de 2023 o PPP é eletrônico: entre no Meu INSS, procure por “PPP Eletrônico” e baixe o PDF." },
  { t: "A empresa fechou?", d: "Procure o sindicato da sua categoria, o antigo dono, o contador ou o administrador da falência. Guarde também carteira de trabalho, holerites e laudos que tiver." },
  { t: "Confira antes de enviar", d: "O PPP precisa ter seu nome, os períodos, a função, os riscos (barulho, calor, químicos), o nome do responsável técnico e a assinatura da empresa." },
  { t: "Envie aqui", d: "Mande o PDF ou uma foto bem nítida de todas as páginas. Você pode pedir a análise quando quiser." },
];
const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Aba "Análise PPP": o cliente envia o PPP, paga (boleto, PIX ou cartão) e recebe a análise técnica gerada por software. */
export default function Ppp({ embedded = false }: { embedded?: boolean }) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [data, setData] = useState<{ price: number; orders: Order[]; documents: PppDoc[]; special_work?: SpecialWork | null } | null>(null);
  const [editSw, setEditSw] = useState(false);
  const [guide, setGuide] = useState(false);
  const [letter, setLetter] = useState({ empresa: "", funcao: "", periodo: "", empregado_atual: false });
  const [letterBusy, setLetterBusy] = useState(false);
  const [letterErr, setLetterErr] = useState<string | null>(null);
  const [letterUrl, setLetterUrl] = useState<string | null>(null);
  const makeLetter = async () => {
    if (letter.empresa.trim().length < 3) return setLetterErr("Escreva o nome da empresa.");
    setLetterErr(null); setLetterBusy(true);
    try {
      const r = await api<any>("/ppp/letter", { method: "POST", body: JSON.stringify(letter) });
      const url = r.url.startsWith("/") ? `${API_URL}${r.url}` : r.url;
      setLetterUrl(url); Linking.openURL(url);
    } catch { setLetterErr("Não foi possível gerar a carta agora. Tente de novo."); }
    finally { setLetterBusy(false); }
  };
  const shareLetter = async () => { try { await Share.share({ message: `Solicitação do meu PPP — ${letter.empresa.trim()}\n${letterUrl}` }); } catch {} };
  const [selected, setSelected] = useState<string[]>([]);
  const [declared, setDeclared] = useState(false);
  const [busy, setBusy] = useState<"up" | "order" | "load" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [again, setAgain] = useState(false);

  const load = useCallback(async () => {
    setBusy((b) => b ?? "load");
    try {
      const r = await api<any>("/ppp");
      r.orders = r.orders.map((o: Order) => ({ ...o, pdf_url: o.pdf_url?.startsWith("/") ? `${API_URL}${o.pdf_url}` : o.pdf_url }));
      setData(r);
    } catch { setErr("Não foi possível carregar. Puxe a tela para baixo para tentar de novo."); }
    finally { setBusy((b) => (b === "load" ? null : b)); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const price = brl(data?.price ?? 300);
  const open = data?.orders.find((o) => o.status !== "liberado");
  const released = (data?.orders || []).filter((o) => o.status === "liberado");
  const sw = data?.special_work;
  const eligible = !!sw?.has || (data?.orders.length ?? 0) > 0; // só oferece a análise a quem informou trabalho com risco (ou já pediu antes)
  const asking = !!data && (!sw || editSw);
  const showForm = !!data && !asking && eligible && !open && (released.length === 0 || again);
  const saveSw = async (v: SpecialWork) => {
    setErr(null);
    try { await api("/special-work", { method: "POST", body: JSON.stringify(v) }); setEditSw(false); await load(); }
    catch { setErr("Não foi possível salvar a resposta. Tente de novo."); }
  };
  const sharePdf = async (o: Order) => {
    if (!o.pdf_url) return;
    try { await Share.share({ message: `Análise do meu PPP — Aposentei!\n${o.pdf_url}` }); } catch {}
  };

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
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: spacing.md, paddingTop: embedded ? spacing.md : insets.top + spacing.lg, gap: spacing.md, paddingBottom: spacing.xxl }}
        refreshControl={<RefreshControl refreshing={busy === "load"} onRefresh={load} tintColor={colors.brandPrimary} />}>
        {embedded ? null : <Text style={styles.title}>Análise do PPP</Text>}
        <Text style={styles.lead}>O PPP é o documento que a empresa entrega mostrando se você trabalhou com barulho, calor, produtos químicos ou outros riscos. Com ele, esse tempo pode valer mais para a sua aposentadoria.</Text>

        <Pressable testID="ppp-guide-toggle" onPress={() => setGuide(!guide)} style={styles.guideHead} accessibilityRole="button" accessibilityState={{ expanded: guide }}>
          <MaterialCommunityIcons name="map-marker-path" size={28} color={colors.brandPrimary} />
          <Text style={[styles.h, { flex: 1 }]}>Como conseguir o seu PPP</Text>
          <MaterialCommunityIcons name={guide ? "chevron-up" : "chevron-down"} size={30} color={colors.muted} />
        </Pressable>
        {guide ? (
          <View style={styles.card} testID="ppp-guide">
            {GUIDE.map((g, i) => (
              <View key={i} style={styles.step}>
                <View style={styles.num}><Text style={styles.numT}>{i + 1}</Text></View>
                <View style={{ flex: 1 }}><Text style={styles.stepT}>{g.t}</Text><Text style={styles.t}>{g.d}</Text></View>
              </View>
            ))}
            <PrimaryButton testID="ppp-open-meuinss" title="Abrir Meu INSS (PPP eletrônico)" variant="outline" onPress={() => Linking.openURL("https://meu.inss.gov.br")} />
          </View>
        ) : null}

        {guide ? (
          <View style={styles.card} testID="ppp-letter">
            <Text style={styles.h}>Carta pronta para a empresa</Text>
            <Text style={styles.t}>Preencha e nós montamos a carta pedindo o PPP. Imprima e entregue no RH (peça para assinarem o recebido) ou envie por e-mail ou WhatsApp.</Text>
            <TextInput testID="ppp-letter-empresa" style={styles.input} value={letter.empresa} onChangeText={(v) => { setLetter({ ...letter, empresa: v }); setLetterUrl(null); }} placeholder="Nome da empresa" placeholderTextColor={colors.muted} />
            <TextInput testID="ppp-letter-funcao" style={styles.input} value={letter.funcao} onChangeText={(v) => { setLetter({ ...letter, funcao: v }); setLetterUrl(null); }} placeholder="Sua função (ex.: soldador)" placeholderTextColor={colors.muted} />
            <TextInput testID="ppp-letter-periodo" style={styles.input} value={letter.periodo} onChangeText={(v) => { setLetter({ ...letter, periodo: v }); setLetterUrl(null); }} placeholder="Período (ex.: 03/1990 a 06/2004)" placeholderTextColor={colors.muted} />
            <Pressable testID="ppp-letter-atual" onPress={() => { setLetter({ ...letter, empregado_atual: !letter.empregado_atual }); setLetterUrl(null); }} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: letter.empregado_atual }}>
              <MaterialCommunityIcons name={letter.empregado_atual ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
              <Text style={styles.t}>Ainda trabalho nesta empresa</Text>
            </Pressable>
            {letterErr ? <Text style={styles.err} testID="ppp-letter-error">{letterErr}</Text> : null}
            <PrimaryButton testID="ppp-letter-make" title={letterUrl ? "Abrir a carta de novo" : "Gerar carta em PDF"} loading={letterBusy} onPress={() => (letterUrl ? Linking.openURL(letterUrl) : makeLetter())}
              icon={<MaterialCommunityIcons name="email-edit-outline" size={26} color={colors.onBrandPrimary} />} />
            {letterUrl ? <PrimaryButton testID="ppp-letter-share" title="Enviar por WhatsApp ou e-mail" variant="outline" onPress={shareLetter} icon={<MaterialCommunityIcons name="share-variant" size={24} color={colors.brandPrimary} />} /> : null}
            <Text style={styles.fine}>A carta usa seu nome, CPF e contatos do cadastro e fica guardada nos seus documentos.</Text>
          </View>
        ) : null}

        {asking ? <SpecialWorkQuestion testID="ppp-special" initial={sw} onDone={saveSw} /> : null}

        {!asking && !eligible ? (
          <View style={styles.card} testID="ppp-not-needed">
            <MaterialCommunityIcons name="check-circle-outline" size={36} color={colors.success} />
            <Text style={styles.h}>Você não precisa do PPP agora</Text>
            <Text style={styles.t}>Você informou que não trabalhou com risco à saúde. Nesse caso, a análise do PPP não muda a sua aposentadoria.</Text>
            <PrimaryButton testID="ppp-reanswer" title="Lembrei de um trabalho com risco" variant="outline" onPress={() => setEditSw(true)} />
          </View>
        ) : null}

        {!asking && eligible ? (<>
        <View style={styles.price} testID="ppp-price">
          <MaterialCommunityIcons name="file-certificate" size={40} color={colors.onBrandPrimary} />
          <View style={{ flex: 1 }}>
            <Text style={styles.priceT}>Análise por escrito: {price}</Text>
            <Text style={styles.priceS}>Análise técnica por software. Pague por boleto, PIX ou cartão.</Text>
          </View>
        </View>

        {sw?.has && !open ? (
          <Pressable testID="ppp-change-answer" onPress={() => setEditSw(true)} style={styles.link} accessibilityRole="button">
            <Text style={styles.linkT}>Mudar minha resposta sobre o trabalho</Text>
          </Pressable>
        ) : null}
        </>) : null}

        {!data && busy === "load" ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : null}

        {open?.status === "aguardando_pagamento" ? (
          <View style={styles.card} testID="ppp-waiting-payment">
            <Text style={styles.h}>Falta o pagamento</Text>
            <Text style={styles.t}>Recebemos o seu PPP{open.files?.length ? ` (${open.files.length} arquivo${open.files.length > 1 ? "s" : ""})` : ""}. A análise começa a ser feita assim que o pagamento de {brl(open.value)} for confirmado.</Text>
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
            <Text style={styles.h}>Pagamento recebido. Análise em andamento</Text>
            <Text style={styles.t}>Seu PPP está sendo analisado. Avisaremos aqui no app e por e-mail quando estiver pronto.</Text>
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
            <Text style={styles.h}>Análise do seu PPP</Text>
            {o.released_at ? <Text style={styles.fine}>Liberado em {new Date(o.released_at).toLocaleDateString("pt-BR")}</Text> : null}
            <Text style={styles.t} selectable>{o.parecer}</Text>
            {o.parecer ? <ListenButton text={o.parecer} testID={`ppp-listen-${o.ppp_id}`} /> : null}
            {o.parecer ? <ReportAnswer screen="Análise do PPP" content={o.parecer} testID={`ppp-report-${o.ppp_id}`} /> : null}
            {o.pdf_url ? (
              <>
                <PrimaryButton testID={`ppp-pdf-${o.ppp_id}`} title="Baixar parecer em PDF" onPress={() => Linking.openURL(o.pdf_url!)} icon={<MaterialCommunityIcons name="file-pdf-box" size={26} color={colors.onBrandPrimary} />} />
                <PrimaryButton testID={`ppp-share-${o.ppp_id}`} title="Compartilhar parecer" variant="outline" onPress={() => sharePdf(o)} icon={<MaterialCommunityIcons name="share-variant" size={24} color={colors.brandPrimary} />} />
                {(o as any).tem_conferencia ? <PrimaryButton testID={`ppp-carta-${o.ppp_id}`} title="Carta à empresa pedindo o PPP corrigido" variant="outline" onPress={async () => Linking.openURL(`${API_URL}/api/ppp/carta-correcao?ppp_id=${o.ppp_id}&token=${encodeURIComponent((await getToken()) || "")}`)} icon={<MaterialCommunityIcons name="email-edit-outline" size={24} color={colors.brandPrimary} />} /> : null}
              </>
            ) : null}
          </View>
        ))}
        {released.length > 0 && !open && !again && !asking ? (
          <PrimaryButton testID="ppp-new" title={`Pedir análise de outro PPP (${price})`} variant="outline" onPress={() => setAgain(true)} />
        ) : null}

        <PreviewNotice testID="ppp-preview-notice" />
        <AiNotice testID="ppp-ai-notice" />
      </ScrollView>
      </KeyboardAvoidingView>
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
  t: { flexShrink: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", minHeight: 48 },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  guideHead: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 56, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  step: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  num: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { color: colors.onBrandPrimary, fontWeight: "800" },
  stepT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  link: { minHeight: 48, justifyContent: "center", alignItems: "center" },
  linkT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.base, textDecorationLine: "underline" },
  warn: { fontSize: fontSize.base, color: colors.warning, fontWeight: "700", lineHeight: 26 },
  fine: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
