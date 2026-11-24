import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useRouter } from "expo-router";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PersonalDocsGate } from "@/src/components/PersonalDocsGate";
import { PlanQuestions } from "@/src/components/PlanQuestions";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { useAuth } from "@/src/utils/auth";

const NAMES: Record<string, string> = { procuracao: "Procuração", termo_representacao: "Termo de Representação", declaracao: "Declaração de contratação", autorizacao_desconto: "Autorização de débito (PrevSempre)", contrato_adesao: "Contrato de adesão (Termos Gerais)", termo_responsabilidade: "Termo de responsabilidade", declaracao_outro_regime: "Declaração de benefício em outro regime", autodeclaracao_rural: "Autodeclaração do segurado especial rural", declaracao_uniao_dependentes: "Declaração de casamento/união estável e dependentes", declaracao_grupo_familiar: "Declaração de grupo familiar e renda (BPC)" };

export default function Sign() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth();
  const [st, setSt] = useState<any>(null);
  const [selfie, setSelfie] = useState<{ uri: string; mime: string } | null>(null);
  const [name, setName] = useState(user?.name || "");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState<string | null>(null);
  const [camDenied, setCamDenied] = useState(false);
  const [lawyerPlan, setLawyerPlan] = useState(false);

  const load = useCallback(async () => { try { setSt(await api("/legal-docs/status")); } catch {} api<any>("/adhesion").then((a) => setLawyerPlan(!!a?.with_lawyer && !a.rescinded_at)).catch(() => {}); }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const open = async (id: string) => { const t = await getToken(); Linking.openURL(`${API_URL}/api/files/${id}?token=${encodeURIComponent(t || "")}`); };

  const takeSelfie = async () => {
    let perm = await ImagePicker.getCameraPermissionsAsync();
    if (!perm.granted && perm.canAskAgain) perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) { setCamDenied(true); return; }
    setCamDenied(false); setError(null);
    const r = await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 0.6, cameraType: ImagePicker.CameraType.front });
    if (!r.canceled && r.assets?.[0]) setSelfie({ uri: r.assets[0].uri, mime: r.assets[0].mimeType || "image/jpeg" });
  };

  const sign = async () => {
    if (!selfie) return setError("Tire uma foto do seu rosto (selfie).");
    if (name.trim().split(" ").length < 2) return setError("Digite seu nome completo.");
    if (!consent) return setError("Marque que você concorda em assinar.");
    setError(null); setBusy(true);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/legal-docs/sign`, { headers: { Authorization: `Bearer ${t}` }, fields: { full_name: name.trim(), consent: "true" }, files: { selfie: { uri: selfie.uri, name: "selfie.jpg", mimeType: selfie.mime } } });
      if (!res.ok) {
        const j = await res.json().catch(() => ({}));
        const det = String(j?.detail || "");
        if (det.startsWith("selfie_ruim:")) { setSelfie(null); return setError("Não conseguimos ver bem o seu rosto. " + det.slice(12)); }
        throw new Error();
      }
      setCode((await res.json()).code); await load();
      const a = await api<any>("/adhesion").catch(() => null);
      if (a?.with_lawyer && !a.rescinded_at) setTimeout(() => router.replace({ pathname: "/help", params: { step: "Contrato assinado — reunião com advogado" } }), 4000);
    } catch { setError("Não foi possível assinar. Tente de novo."); } finally { setBusy(false); }
  };

  const autentique = async () => {
    setBusy(true); setError(null);
    try { const r: any = await api("/legal-docs/autentique", { method: "POST" }); const l = r.documents.find((x: any) => x.link); if (l) Linking.openURL(l.link); await load(); }
    catch { setError("Não foi possível enviar ao Autentique."); } finally { setBusy(false); }
  };

  if (!st) return <View style={styles.root}><ScreenHeader title="Assinar documentos" /><ActivityIndicator style={{ marginTop: spacing.xl }} size="large" color={colors.brandPrimary} /></View>;
  const docs = st.documents || [];
  const allSigned = docs.length > 0 && docs.every((d: any) => d.signed);
  const doneText = `Pronto! Seus documentos foram assinados. Código ${code || ""}. Nossa equipe dará um retorno em até 2 dias úteis.`;

  return (
    <View style={styles.root}>
      <ScreenHeader title="Assinar documentos" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {st.blocked_missing?.length ? <PersonalDocsGate missing={st.blocked_missing} /> : docs.length === 0 ? (
            <View style={styles.card} testID="sign-empty"><Text style={styles.line}>Os documentos para assinar são criados assim que você escolhe um plano.</Text>
              <PrimaryButton testID="sign-go-adhesion" title="Escolher meu plano" onPress={() => router.push("/(onboarding)/adhesion")} /></View>
          ) : (
            <>
              <View style={styles.card}>
                <Text style={styles.h}>Seus documentos</Text>
                {docs.map((d: any) => (
                  <Pressable key={d.doc_id} testID={`sign-doc-${d.kind}`} onPress={() => open(d.doc_id)} style={styles.docRow}>
                    <MaterialCommunityIcons name={d.signed ? "file-certificate" : "file-document-outline"} size={30} color={d.signed ? colors.success : colors.brandPrimary} />
                    <View style={{ flex: 1 }}><Text style={styles.line}>{NAMES[d.kind] || d.filename}</Text><Text style={styles.muted}>{d.signed ? "Assinado" : "Falta assinar"} · toque para ler</Text></View>
                  </Pressable>
                ))}
              </View>
              {code || allSigned ? (
                <View style={styles.doneBox} testID="sign-done">
                  <MaterialCommunityIcons name="check-decagram" size={56} color={colors.success} />
                  <Text style={styles.doneText}>{code ? doneText : "Seus documentos já estão assinados. Nossa equipe dará um retorno em até 2 dias úteis."}</Text>
                  {code ? <ListenButton text={doneText} autoPlay testID="sign-done-listen" /> : null}
                  {lawyerPlan ? <PrimaryButton testID="sign-schedule" title="Escolher data da reunião com advogado" onPress={() => router.push({ pathname: "/help", params: { step: "Contrato assinado — reunião com advogado" } })}
                    icon={<MaterialCommunityIcons name="calendar-clock" size={26} color={colors.onBrandPrimary} />} /> : null}
                </View>
              ) : (
                <>
                  <Text style={styles.h}>1. Tire uma selfie</Text>
                  <Text style={styles.muted}>A foto do seu rosto confirma que é você quem está assinando.</Text>
                  {selfie ? <Image source={{ uri: selfie.uri }} style={styles.selfie} contentFit="cover" /> : null}
                  <PrimaryButton testID="sign-take-selfie" title={selfie ? "Tirar outra foto" : "Tirar selfie"} variant={selfie ? "outline" : "primary"} onPress={takeSelfie} icon={<MaterialCommunityIcons name="camera-front" size={26} color={selfie ? colors.brandPrimary : colors.onBrandPrimary} />} />
                  {camDenied ? <View style={styles.warn} testID="sign-camera-denied"><Text style={styles.line}>Precisamos da câmera para a selfie. Libere nas configurações.</Text><PrimaryButton testID="sign-open-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} /></View> : null}
                  <Text style={styles.h}>2. Seu nome completo</Text>
                  <TextInput testID="sign-name" style={styles.input} value={name} onChangeText={(v) => { setName(v); setError(null); }} placeholder="Nome completo" placeholderTextColor={colors.muted} />
                  <Pressable testID="sign-consent" onPress={() => { setConsent(!consent); setError(null); }} style={styles.check}>
                    <MaterialCommunityIcons name={consent ? "checkbox-marked" : "checkbox-blank-outline"} size={36} color={colors.brandPrimary} />
                    <Text style={styles.line}>Li os documentos e concordo em assiná-los eletronicamente.</Text>
                  </Pressable>
                  {error ? <Text style={styles.err} testID="sign-error">{error}</Text> : null}
                  <PrimaryButton testID="sign-submit" title="Assinar agora" onPress={sign} loading={busy} icon={<MaterialCommunityIcons name="draw-pen" size={26} color={colors.onBrandPrimary} />} />
                  {st.autentique_available ? <PrimaryButton testID="sign-autentique" title="Assinar pelo Autentique" variant="outline" onPress={autentique} /> : null}
                </>
              )}
            </>
          )}
          <HelpButton step="Assinar documentos" testID="sign-help" />
          <PlanQuestions testID="sign-questions" />
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  line: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  docRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 60 },
  selfie: { width: 160, height: 200, borderRadius: radius.md, alignSelf: "center", backgroundColor: colors.surfaceTertiary },
  input: { minHeight: 60, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 64 },
  warn: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, gap: spacing.sm },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  doneBox: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  doneText: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32, textAlign: "center" },
});
