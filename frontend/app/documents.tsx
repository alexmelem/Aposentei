import { useCallback, useEffect, useState } from "react";
import { AiNotice } from "@/src/components/AiNotice";
import { DiyHelpReminder } from "@/src/components/DiyHelpReminder";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { LegalOfferBubble } from "@/src/components/LegalOfferBubble";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { DocsResponsibility } from "@/src/components/PreviewNotice";
import { ReportAnswer } from "@/src/components/ReportAnswer";

const KINDS = [
  { key: "laudo", label: "Laudo médico" },
  { key: "rg", label: "RG ou CNH" },
  { key: "cpf", label: "CPF" },
  { key: "ctps", label: "Carteira de trabalho" },
  { key: "cnis", label: "CNIS (extrato INSS)" },
  { key: "ppp", label: "PPP (da empresa)" },
  { key: "contrato_trabalho", label: "Contrato de trabalho (prefeitura, órgão público)" },
  { key: "certidao_casamento", label: "Certidão de casamento" },
  { key: "comprovante", label: "Comprovante" },
  { key: "cadunico", label: "CadÚnico (Folha Resumo)" },
  { key: "outros", label: "Outro" },
];
// Salário-Maternidade: documentos certos para o pedido.
const MAT_KINDS = [
  { key: "certidao_nascimento", label: "Certidão de nascimento (ou termo de guarda/adoção)" },
  { key: "rg", label: "RG ou CNH" },
  { key: "cpf", label: "CPF" },
  { key: "ctps", label: "Carteira de trabalho" },
  { key: "cnis", label: "CNIS (extrato INSS)" },
  { key: "comprovante", label: "Comprovante de residência" },
  { key: "atestado", label: "Atestado médico (se afastou antes do parto)" },
  { key: "outros", label: "Outro" },
];
const GENERATED: Record<string, string> = { procuracao: "Procuração (gerada)", termo_representacao: "Termo de Representação (gerado)", declaracao: "Declaração de contratação (gerada)", autorizacao_desconto: "Autorização de débito PrevSempre (gerada)", contrato_adesao: "Contrato de adesão — Termos Gerais (gerado)" };

type Doc = { doc_id: string; kind: string; filename: string; created_at: string; analysis?: string | null; detected_type?: string | null; content_type: string };

export default function Documents() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { kind: qKind } = useLocalSearchParams<{ kind?: string }>();
  const [kind, setKind] = useState(qKind || "laudo");
  const [maternity, setMaternity] = useState(false);
  useEffect(() => { api<any>("/triage/latest").then((t) => { if (t?.recommended_benefit === "salario_maternidade") { setMaternity(true); setKind(qKind || "certidao_nascimento"); } }).catch(() => {}); }, [qKind]);
  const kinds = maternity ? MAT_KINDS : KINDS;
  const [docs, setDocs] = useState<Doc[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [camDenied, setCamDenied] = useState(false);

  const load = useCallback(async () => { try { setDocs(await api<Doc[]>("/documents")); } catch {} }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const sendFile = async (uri: string, name: string, mimeType: string) => {
    setError(null); setBusy("Enviando documento...");
    try {
      const token = await getToken();
      const res = await uploadForm(`${API_URL}/api/upload`, {
        headers: { Authorization: `Bearer ${token}` },
        fields: { kind },
        files: { file: { uri, name, mimeType } },
      });
      if (!res.ok) throw new Error(String(res.status));
      const doc = await res.json();
      if (mimeType.startsWith("image/") || mimeType === "application/pdf") {
        setBusy("A IA está lendo o documento...");
        try { await api(`/documents/${doc.doc_id}/analyze`, { method: "POST" }); } catch { setError("Documento salvo, mas a leitura automática falhou."); }
      }
      await load();
    } catch { setError("Não foi possível enviar. Tente de novo."); }
    finally { setBusy(null); }
  };

  const takePhoto = async () => {
    let perm = await ImagePicker.getCameraPermissionsAsync();
    if (!perm.granted && perm.canAskAgain) perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) { setCamDenied(true); return; }
    setCamDenied(false);
    const r = await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    await sendFile(a.uri, a.fileName || "foto.jpg", a.mimeType || "image/jpeg");
  };

  const pickGallery = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    await sendFile(a.uri, a.fileName || "foto.jpg", a.mimeType || "image/jpeg");
  };

  const pickPdf = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    await sendFile(a.uri, a.name || "documento.pdf", a.mimeType || "application/pdf");
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Meus documentos" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <DiyHelpReminder />
        <AiNotice />
        <DocsResponsibility testID="documents-responsibility" />
        <Text style={styles.label}>1. Que documento é?</Text>
        <View style={styles.kinds}>
          {kinds.map((k) => (
            <Pressable key={k.key} testID={`doc-kind-${k.key}`} onPress={() => setKind(k.key)} style={[styles.kind, kind === k.key && styles.kindOn]}>
              <Text style={[styles.kindText, kind === k.key && styles.kindTextOn]}>{k.label}</Text>
            </Pressable>
          ))}
        </View>
        <Text style={styles.label}>2. Envie o documento</Text>
        {busy ? (
          <View style={styles.busy} testID="doc-busy"><ActivityIndicator size="large" color={colors.brandPrimary} /><Text style={styles.busyText}>{busy}</Text></View>
        ) : (
          <>
            <PrimaryButton testID="doc-take-photo" title="Tirar foto" onPress={takePhoto} icon={<MaterialCommunityIcons name="camera" size={28} color="#FFFFFF" />} />
            <PrimaryButton testID="doc-pick-gallery" title="Escolher da galeria" variant="secondary" onPress={pickGallery} icon={<MaterialCommunityIcons name="image" size={28} color="#FFFFFF" />} />
            <PrimaryButton testID="doc-pick-file" title="Enviar arquivo PDF" variant="outline" onPress={pickPdf} icon={<MaterialCommunityIcons name="file-pdf-box" size={28} color={colors.brandPrimary} />} />
          </>
        )}
        {camDenied ? (
          <View style={styles.permBox} testID="camera-denied">
            <Text style={styles.permText}>Precisamos da câmera para fotografar seus documentos. Libere nas configurações do celular.</Text>
            <PrimaryButton testID="open-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} />
          </View>
        ) : null}
        {error ? <Text style={styles.err} testID="doc-error">{error}</Text> : null}
        <HelpButton step="Anexar documentos" testID="documents-help" />

        <Text style={styles.label}>Documentos enviados ({docs.length})</Text>
        {docs.length === 0 ? <Text style={styles.empty} testID="docs-empty">Nenhum documento ainda.</Text> : null}
        {docs.some((d) => GENERATED[d.kind]) ? (
          <PrimaryButton testID="docs-go-sign" title="Ler e assinar procuração e documentos" variant="secondary" onPress={() => router.push("/sign")}
            icon={<MaterialCommunityIcons name="draw-pen" size={26} color={colors.onBrandSecondary} />} />
        ) : null}
        {docs.map((d) => <DocCard key={d.doc_id} d={d} />)}
      </ScrollView>
      <LegalOfferBubble />
    </View>
  );
}

function DocCard({ d }: { d: Doc }) {
  const label = GENERATED[d.kind] || [...KINDS, ...MAT_KINDS].find((k) => k.key === d.kind)?.label || d.kind;
  const analysis = (d.analysis || "").replace(/\*\*/g, "");
  const resumo = analysis.match(/RESUMO:\s*([\s\S]*?)(\n[A-Z]+:|$)/)?.[1]?.trim();
  const beneficio = analysis.match(/BENEFICIO:\s*(.*)/)?.[1]?.trim();
  const qualidade = analysis.match(/QUALIDADE:\s*(.*)/)?.[1]?.trim();
  const bad = qualidade?.toLowerCase().startsWith("ruim");
  return (
    <View style={styles.doc} testID={`doc-${d.doc_id}`}>
      <View style={styles.docHead}>
        <MaterialCommunityIcons name={d.content_type.startsWith("image/") ? "file-image" : "file-document"} size={32} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={styles.docTitle}>{label}</Text>
          <Text style={styles.docDate}>{new Date(d.created_at).toLocaleDateString("pt-BR")}</Text>
        </View>
        {analysis ? <MaterialCommunityIcons name={bad ? "alert-circle" : "check-circle"} size={30} color={bad ? colors.warning : colors.success} /> : null}
      </View>
      {resumo ? <Text style={styles.docText}>{resumo}</Text> : analysis ? <Text style={styles.docText}>{analysis}</Text> : null}
      {resumo || analysis ? <ReportAnswer screen="Análise de documento" content={resumo || analysis} testID={`doc-report-${d.doc_id}`} /> : null}
      {beneficio ? <Text style={styles.docBen}>Ajuda no pedido de: {beneficio}</Text> : null}
      {bad ? <Text style={styles.docBad}>A foto não ficou boa. Tire outra com mais luz.</Text> : null}
      {resumo ? <ListenButton text={`${resumo}. ${beneficio ? "Ajuda no pedido de " + beneficio : ""}`} testID={`doc-listen-${d.doc_id}`} /> : null}
      <Pressable testID={`doc-open-${d.doc_id}`} onPress={async () => { const t = await getToken(); Linking.openURL(`${API_URL}/api/files/${d.doc_id}?token=${encodeURIComponent(t || "")}`); }} style={styles.openBtn}>
        <MaterialCommunityIcons name="eye" size={22} color={colors.brandPrimary} /><Text style={styles.openText}>Abrir</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  label: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  kinds: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kind: { minHeight: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, justifyContent: "center" },
  kindOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  kindText: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  kindTextOn: { color: colors.onBrandPrimary },
  busy: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, backgroundColor: colors.surfaceSecondary, borderRadius: radius.md },
  busyText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  permBox: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, gap: spacing.sm },
  permText: { fontSize: fontSize.base, color: colors.onSurface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  empty: { fontSize: fontSize.base, color: colors.muted },
  doc: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "flex-start" },
  docHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm, alignSelf: "stretch" },
  docTitle: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  docDate: { fontSize: fontSize.sm, color: colors.muted },
  docText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  docBen: { fontSize: fontSize.base, color: colors.brandPrimary, fontWeight: "700" },
  docBad: { fontSize: fontSize.base, color: colors.warning, fontWeight: "700" },
  openBtn: { flexDirection: "row", gap: 6, alignItems: "center", minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 2, borderColor: colors.brandPrimary },
  openText: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
