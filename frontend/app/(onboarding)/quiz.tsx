import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { LegalOfferBubble } from "@/src/components/LegalOfferBubble";
import { UnderstandTools } from "@/src/components/UnderstandTools";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

type Step =
  | { tipo: "pergunta"; texto: string; ajuda?: string }
  | { tipo: "foto"; texto: string; documento?: string }
  | { tipo: "resultado"; benefit_key: string; benefit_name: string; explicacao: string; documentos: string[]; proximos_passos: string[] };

export default function Quiz() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [quizId, setQuizId] = useState<string | null>(null);
  const [step, setStep] = useState<Step | null>(null);
  const [count, setCount] = useState(0);
  const [busy, setBusy] = useState<string | null>("Preparando as perguntas...");
  const [error, setError] = useState<string | null>(null);
  const [camDenied, setCamDenied] = useState(false);
  const [govStep, setGovStep] = useState<"ask" | "skipped" | "done">("done");
  useEffect(() => {
    if (step?.tipo === "resultado") api<any>("/gov-credentials").then((g) => setGovStep((s) => (g?.saved ? "done" : s === "skipped" ? "skipped" : "ask"))).catch(() => {});
  }, [step?.tipo]);
  useFocusEffect(useCallback(() => {
    api<any>("/gov-credentials").then((g) => { if (g?.saved) setGovStep("done"); }).catch(() => {});
  }, []));

  const start = useCallback(async () => {
    setError(null); setBusy("Preparando as perguntas...");
    try {
      const r = await api<{ quiz_id: string; step: Step; count: number }>("/ai/quiz/start", { method: "POST" });
      setQuizId(r.quiz_id); setStep(r.step); setCount(r.count);
    } catch { setError("Não foi possível começar. Tente de novo."); } finally { setBusy(null); }
  }, []);
  useEffect(() => { start(); }, [start]);

  const answer = async (a: string, docId?: string) => {
    if (!quizId) return;
    setError(null); setBusy("Pensando na próxima pergunta...");
    try {
      const r = await api<{ step: Step; count: number }>(`/ai/quiz/${quizId}/answer`, { method: "POST", body: JSON.stringify({ answer: a, doc_id: docId }) });
      setStep(r.step); setCount(r.count);
    } catch { setError("Não foi possível continuar. Tente de novo."); } finally { setBusy(null); }
  };

  const sendPhoto = async (fromCamera: boolean) => {
    if (fromCamera) {
      let perm = await ImagePicker.getCameraPermissionsAsync();
      if (!perm.granted && perm.canAskAgain) perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) { setCamDenied(true); return; }
    }
    setCamDenied(false);
    const r = fromCamera
      ? await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 0.6 })
      : await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy("Enviando e lendo a foto...");
    try {
      const token = await getToken();
      const kind = step && step.tipo === "foto" && step.documento ? step.documento : "outros";
      const res = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${token}` }, fields: { kind }, files: { file: { uri: a.uri, name: a.fileName || "foto.jpg", mimeType: a.mimeType || "image/jpeg" } } });
      if (!res.ok) throw new Error();
      const doc = await res.json();
      await api(`/documents/${doc.doc_id}/analyze`, { method: "POST" }).catch(() => null);
      await answer("foto", doc.doc_id);
    } catch { setBusy(null); setError("Não foi possível enviar a foto. Tente de novo."); }
  };

  const helpStep = step?.tipo === "resultado" ? "Resultado da triagem" : "Identificar o pedido";

  return (
    <View style={styles.root}>
      <ScreenHeader title={step?.tipo === "resultado" ? "Seu resultado" : "Descobrir meu pedido"} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl, flexGrow: 1 }}>
        {step && step.tipo !== "resultado" ? <Text style={styles.counter} testID="quiz-counter">Pergunta {count + 1}</Text> : null}

        {busy ? (
          <View style={styles.busy} testID="quiz-busy"><ActivityIndicator size="large" color={colors.brandPrimary} /><Text style={styles.busyText}>{busy}</Text></View>
        ) : step?.tipo === "pergunta" ? (
          <View style={{ gap: spacing.md }}>
            <Text style={styles.question} testID="quiz-question" accessibilityRole="header">{step.texto}</Text>
            {step.ajuda ? <Text style={styles.help}>{step.ajuda}</Text> : null}
            <Pressable testID="quiz-yes" accessibilityRole="button" accessibilityLabel="Responder sim" style={[styles.bigBtn, { backgroundColor: colors.brandSecondary }]} onPress={() => answer("sim")}>
              <MaterialCommunityIcons name="check-bold" size={36} color={colors.onBrandSecondary} /><Text style={styles.bigText}>Sim</Text>
            </Pressable>
            <Pressable testID="quiz-no" accessibilityRole="button" accessibilityLabel="Responder não" style={[styles.bigBtn, { backgroundColor: colors.brandPrimary }]} onPress={() => answer("nao")}>
              <MaterialCommunityIcons name="close-thick" size={36} color={colors.onBrandPrimary} /><Text style={styles.bigText}>Não</Text>
            </Pressable>
            <Pressable testID="quiz-dont-know" accessibilityRole="button" style={styles.smallBtn} onPress={() => answer("nao_sei")}><Text style={styles.smallText}>Não sei</Text></Pressable>
            <UnderstandTools key={step.texto} text={step.texto} extra={step.ajuda} helpStep={step.texto} testID="quiz-understand" />
          </View>
        ) : step?.tipo === "foto" ? (
          <View style={{ gap: spacing.md }}>
            <View style={styles.photoHead}><MaterialCommunityIcons name="camera-document" size={48} color={colors.brandPrimary} /><Text style={styles.question} testID="quiz-photo-request">{step.texto}</Text></View>
            <ListenButton text={step.texto} testID="quiz-photo-listen" />
            <PrimaryButton testID="quiz-take-photo" title="Tirar foto" onPress={() => sendPhoto(true)} icon={<MaterialCommunityIcons name="camera" size={28} color={colors.onBrandPrimary} />} />
            <PrimaryButton testID="quiz-pick-photo" title="Escolher da galeria" variant="secondary" onPress={() => sendPhoto(false)} icon={<MaterialCommunityIcons name="image" size={28} color={colors.onBrandSecondary} />} />
            <Pressable testID="quiz-skip-photo" style={styles.smallBtn} onPress={() => answer("pular_foto")}><Text style={styles.smallText}>Não tenho esse documento agora</Text></Pressable>
            <UnderstandTools key={step.texto} text={step.texto} helpStep={step.texto} testID="quiz-photo-understand" />
            {camDenied ? (
              <View style={styles.perm} testID="quiz-camera-denied">
                <Text style={styles.permText}>Precisamos da câmera para fotografar o documento. Libere nas configurações ou escolha da galeria.</Text>
                <PrimaryButton testID="quiz-open-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} />
              </View>
            ) : null}
          </View>
        ) : step?.tipo === "resultado" ? (
          <View style={{ gap: spacing.md }} testID="quiz-result">
            <View style={styles.benefit}>
              <MaterialCommunityIcons name="star-circle" size={40} color={colors.onBrandPrimary} />
              <View style={{ flex: 1 }}>
                <Text style={styles.benefitLabel}>O pedido que você deve fazer</Text>
                <Text style={styles.benefitName} testID="quiz-benefit">{step.benefit_name}</Text>
              </View>
            </View>
            <View style={styles.card}>
              <Text style={styles.body}>{step.explicacao}</Text>
              <ListenButton text={`${step.benefit_name}. ${step.explicacao}`} autoPlay testID="quiz-result-listen" />
            </View>
            {step.documentos?.length ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Documentos que você vai precisar</Text>
                {step.documentos.map((d, i) => <View key={i} style={styles.row}><MaterialCommunityIcons name="file-document-outline" size={24} color={colors.brandSecondary} /><Text style={styles.rowText}>{d}</Text></View>)}
              </View>
            ) : null}
            {step.proximos_passos?.length ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Próximos passos</Text>
                {step.proximos_passos.map((p, i) => <Text key={i} style={styles.rowText}>{i + 1}. {p}</Text>)}
              </View>
            ) : null}
            <Text style={styles.note}>É uma orientação. Quem decide é o INSS.</Text>
            <View style={styles.card} testID="quiz-feedback-note"><Text style={styles.rowText}>Pronto! Nossa equipe vai analisar suas respostas e dará um retorno em até 2 dias úteis.</Text></View>
            {govStep === "ask" ? (
              <View style={styles.govCard} testID="quiz-gov-ask">
                <View style={styles.row}><MaterialCommunityIcons name="shield-account" size={32} color={colors.brandPrimary} /><Text style={styles.cardTitle}>Login do Meu INSS (gov.br)</Text></View>
                <Text style={styles.rowText}>Para acompanharmos seu pedido no Meu INSS, informe seu login do gov.br. Fica guardado com segurança.</Text>
                <PrimaryButton testID="quiz-gov-provide" title="Informar meu login agora" onPress={() => router.push("/govbr-account")} />
                <Pressable testID="quiz-gov-skip" style={styles.smallBtn} onPress={() => setGovStep("skipped")}><Text style={styles.smallText}>Pular por agora</Text></Pressable>
              </View>
            ) : govStep === "skipped" ? (
              <Pressable testID="quiz-gov-pending" style={styles.pending} onPress={() => router.push("/govbr-account")}>
                <MaterialCommunityIcons name="alert-circle" size={26} color={colors.warning} />
                <Text style={styles.rowText}>Pendente: login do Meu INSS. Toque para informar quando puder.</Text>
              </Pressable>
            ) : null}
            <View style={styles.legal} testID="quiz-path-choice">
              <Text style={styles.cardTitle}>Como você quer continuar?</Text>
              <PrimaryButton testID="quiz-path-app" title="Continuar com a ajuda do App" onPress={() => { api("/path-choice", { method: "POST", body: JSON.stringify({ path: "app" }) }).catch(() => {}); router.push("/(onboarding)/how-it-works"); }}
                icon={<MaterialCommunityIcons name="hand-heart" size={26} color={colors.onBrandPrimary} />} />
              <Text style={styles.note}>Mostramos como funciona e os valores, com e sem advogado.</Text>
              <PrimaryButton testID="quiz-path-self" title="Continuar sozinho no Meu INSS" variant="outline" onPress={() => { api("/path-choice", { method: "POST", body: JSON.stringify({ path: "sozinho" }) }).catch(() => {}); router.push("/govbr"); }} />
              <Text style={styles.note}>Grátis. Você faz o pedido direto no Meu INSS com nosso passo a passo.</Text>
            </View>
            <PrimaryButton testID="quiz-go-docs" title="Enviar documentos" variant="secondary" onPress={() => router.push("/documents")} />
            <PrimaryButton testID="quiz-go-govbr" title="Como fazer no Meu INSS" variant="outline" onPress={() => router.push("/govbr")} />
          </View>
        ) : null}

        {error ? (
          <View style={{ gap: spacing.sm }}>
            <Text style={styles.err} testID="quiz-error">{error}</Text>
            <PrimaryButton testID="quiz-retry" title="Tentar de novo" variant="outline" onPress={() => (quizId && step ? setError(null) : start())} />
          </View>
        ) : null}
        <View style={{ flex: 1 }} />
        <HelpButton step={helpStep} testID="quiz-help" />
      </ScrollView>
      {step?.tipo !== "resultado" ? <LegalOfferBubble /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  counter: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  busy: { alignItems: "center", gap: spacing.md, padding: spacing.xl, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  busyText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  question: { flex: 1, fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface, lineHeight: 42 },
  help: { fontSize: fontSize.lg, color: colors.muted, lineHeight: 30 },
  bigBtn: { minHeight: 88, borderRadius: radius.lg, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.sm },
  bigText: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  smallBtn: { minHeight: 56, alignItems: "center", justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  smallText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  photoHead: { flexDirection: "row", gap: spacing.md, alignItems: "center" },
  perm: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, gap: spacing.sm },
  permText: { fontSize: fontSize.base, color: colors.onSurface },
  benefit: { flexDirection: "row", gap: spacing.md, alignItems: "center", backgroundColor: colors.brandPrimary, padding: spacing.lg, borderRadius: radius.lg },
  benefitLabel: { color: colors.brandTertiary, fontSize: fontSize.sm, fontWeight: "600" },
  benefitName: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "stretch" },
  cardTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32 },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  rowText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  note: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  govCard: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, gap: spacing.sm },
  pending: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, minHeight: 56, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  legal: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary, gap: spacing.sm },
});
