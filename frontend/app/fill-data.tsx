import { useEffect, useRef, useState } from "react";
import { AiNotice } from "@/src/components/AiNotice";
import * as DocumentPicker from "expo-document-picker";
import { ActivityIndicator, Linking, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

type Slot = { key: string; kind: string; title: string; hint: string; multi?: boolean; pdf?: boolean; ai?: boolean; paid?: boolean };
const SLOTS: Slot[] = [
  { key: "rg", kind: "rg", title: "RG ou CNH", hint: "Como obter: pegue o documento original e fotografe a frente e o verso em local claro (ou a CNH aberta). Se perdeu, a 2ª via é feita no Poupatempo/órgão de identificação do seu estado.", multi: true, ai: true },
  { key: "cpf", kind: "cpf", title: "CPF", hint: "Como obter: fotografe o cartão do CPF. Se o número já aparece no RG ou na CNH, pode pular. Sem o cartão, emita o comprovante grátis no site da Receita Federal.", ai: true },
  { key: "comprovante", kind: "comprovante", title: "Comprovante de residência", hint: "Como obter: fotografe uma conta de luz, água, gás ou telefone dos últimos 3 meses, no seu nome ou de alguém da família.", ai: true },
  { key: "ctps", kind: "ctps", title: "Carteira de Trabalho", hint: "Como obter: fotografe TODAS as páginas anotadas — a página da foto, a qualificação civil e cada contrato de trabalho (e anotações gerais). Se tem a Carteira de Trabalho Digital, abra o app, toque em “Enviar” e salve o PDF.", multi: true, pdf: true, ai: true },
  { key: "cnis", kind: "cnis", title: "CNIS com remunerações (extrato do INSS)", hint: "Como obter: entre no app ou site Meu INSS com sua conta gov.br, toque em “Extrato de Contribuição (CNIS)” e em “Baixar PDF”. Envie o PDF aqui.", pdf: true, paid: true },
];
const SKIP = /^(rg ou cnh e cpf|rg ou cnh|cpf|comprovante de resid[eê]ncia|carteira de trabalho( \(todas as páginas anotadas\))?|carteira de trabalho ou cnis|cnis( \(extrato do meu inss\))?)$/i;
const FIELDS: { k: string; l: string; num?: boolean }[] = [
  { k: "name", l: "Nome completo" }, { k: "cpf", l: "CPF", num: true }, { k: "rg", l: "RG" }, { k: "nascimento", l: "Data de nascimento" },
  { k: "nacionalidade", l: "Nacionalidade" }, { k: "estado_civil", l: "Estado civil" }, { k: "profissao", l: "Profissão" },
  { k: "cep", l: "CEP", num: true }, { k: "logradouro", l: "Rua" }, { k: "numero", l: "Número" }, { k: "complemento", l: "Complemento" },
  { k: "bairro", l: "Bairro" }, { k: "cidade", l: "Cidade" }, { k: "uf", l: "Estado (UF)" },
];

/** Após escolher o plano: fotos dos documentos → IA preenche os dados → contratos e procuração gerados com os dados. */
export default function FillData() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [docs, setDocs] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [form, setForm] = useState<Record<string, string> | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [camDenied, setCamDenied] = useState(false);
  const [saved, setSaved] = useState(false);
  const [extras, setExtras] = useState<Slot[]>([]);
  useEffect(() => {
    api<any>("/benefit-docs").then((r) => setExtras((r.documents || []).filter((d: string) => !SKIP.test(d)).map((d: string, i: number) => ({ key: `extra${i}`, kind: "outros", title: d, hint: `Necessário para ${r.benefit_name || "o seu benefício"}.`, multi: true, pdf: true })))).catch(() => {});
  }, []);
  const all = [...SLOTS, ...extras];
  const scroll = useRef<ScrollView>(null);
  useEffect(() => { if (err) scroll.current?.scrollTo({ y: 0, animated: true }); }, [err]);

  const send = async (slot: string, a: { uri: string; name?: string | null; mimeType?: string | null }) => {
    setBusy(slot); setErr(null);
    try {
      const t = await getToken();
      const kind = all.find((x) => x.key === slot)?.kind || "outros";
      const res = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${t}` }, fields: { kind }, files: { file: { uri: a.uri, name: a.name || "foto.jpg", mimeType: a.mimeType || "image/jpeg" } } });
      if (!res.ok) throw new Error();
      const d = await res.json();
      setDocs((x) => ({ ...x, [slot]: [...(x[slot] || []), d.doc_id] }));
    } catch { setErr("Não foi possível enviar a foto. Tente de novo."); } finally { setBusy(null); }
  };

  const camera = async (slot: string) => {
    let perm = await ImagePicker.getCameraPermissionsAsync();
    if (!perm.granted && perm.canAskAgain) perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) { setCamDenied(true); return; }
    setCamDenied(false);
    const r = await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (!r.canceled && r.assets?.[0]) await send(slot, { uri: r.assets[0].uri, name: r.assets[0].fileName, mimeType: r.assets[0].mimeType });
  };
  const pdf = async (slot: string) => {
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (!r.canceled && r.assets?.[0]) await send(slot, { uri: r.assets[0].uri, name: r.assets[0].name || "documento.pdf", mimeType: "application/pdf" });
  };
  const gallery = async (slot: string) => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (!r.canceled && r.assets?.[0]) await send(slot, { uri: r.assets[0].uri, name: r.assets[0].fileName, mimeType: r.assets[0].mimeType });
  };

  const read = async () => {
    const ids = (docs.ctps || []).slice(-2).concat(["rg", "cpf", "comprovante"].flatMap((k) => docs[k] || [])).slice(0, 8);
    if (!ids.length) return setErr("Envie pelo menos a foto do RG ou da CNH.");
    setBusy("read"); setErr(null);
    try {
      const [r, me] = await Promise.all([api<any>("/profile/extract", { method: "POST", body: JSON.stringify({ doc_ids: ids }) }), api<any>("/auth/me").catch(() => ({}))]);
      const f: Record<string, string> = {};
      FIELDS.forEach(({ k }) => { f[k] = String(r.fields?.[k] || me?.[k] || ""); });
      setForm(f);
    } catch (e: any) { setErr(/MO-08/.test(String(e?.message || "")) ? "A leitura de documentos com IA faz parte da assinatura. Assine um plano em Planos ou preencha à mão." : "A IA não conseguiu ler agora. Tente de novo."); } finally { setBusy(null); }
  };

  const save = async () => {
    if (!form) return;
    if (!form.name.trim() || form.cpf.replace(/\D/g, "").length !== 11) return setErr("Confira o nome e o CPF (11 números).");
    setBusy("save"); setErr(null);
    try {
      await api("/profile", { method: "PUT", body: JSON.stringify(form) });  // o servidor já refaz os documentos ainda não assinados
      setSaved(true);
    } catch (e: any) {
      setErr(({ cpf_invalido: "CPF inválido.", cpf_em_uso: "Este CPF já está em outra conta. Fale com o suporte.", cep_invalido: "CEP inválido (8 números)." } as any)[e.message] || "Não foi possível salvar. Tente de novo.");
    } finally { setBusy(null); }
  };

  if (saved) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Meus dados" />
        <View style={[styles.done, { margin: spacing.md }]} testID="fill-done">
          <MaterialCommunityIcons name="file-sign" size={56} color={colors.success} />
          <Text style={styles.doneText}>Pronto! A procuração, o termo e o contrato já foram preenchidos com os seus dados.</Text>
          <PrimaryButton testID="fill-go-sign" title="Ver meus documentos" onPress={() => router.replace("/documents")} />
        </View>
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <ScreenHeader title="Meus documentos" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView ref={scroll} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          <Text style={styles.h} testID="fill-title">Documentos necessários para preencher o seu contrato</Text>
          <Text style={styles.lead}>Envie cada documento no espaço dele, logo abaixo do nome. Os dados são lidos e a procuração, o termo e o contrato são preenchidos para você. Depois é só conferir e assinar.</Text>
          <AiNotice />
          {err ? <Text style={styles.err} testID="fill-error">{err}</Text> : null}
          {!form ? (
            <>
              {all.map((s) => {
                const n = docs[s.key]?.length || 0;
                return (
                  <View key={s.key} style={[styles.card, n > 0 && styles.cardOk]} testID={`fill-slot-${s.key}`}>
                    <View style={styles.row}>
                      <MaterialCommunityIcons name={n ? "check-circle" : "file-document-outline"} size={30} color={n ? colors.success : colors.brandPrimary} />
                      <View style={{ flex: 1 }}><Text style={styles.h}>{s.title}</Text><Text style={styles.hint}>{s.hint}</Text></View>
                    </View>
                    {n ? <Text style={styles.ok} testID={`fill-count-${s.key}`}>{n} {n === 1 ? "arquivo enviado" : "arquivos enviados"}{s.multi ? " — envie as outras páginas, se houver" : ""}</Text> : null}
                    {busy === s.key ? <ActivityIndicator color={colors.brandPrimary} /> : (!n || s.multi) ? (
                      <>
                        <View style={styles.row}>
                          <View style={{ flex: 1 }}><PrimaryButton testID={`fill-camera-${s.key}`} title={n ? "Mais uma página" : "Tirar foto"} onPress={() => camera(s.key)} /></View>
                          <View style={{ flex: 1 }}><PrimaryButton testID={`fill-gallery-${s.key}`} title="Galeria" variant="outline" onPress={() => gallery(s.key)} /></View>
                        </View>
                        {s.pdf ? <PrimaryButton testID={`fill-pdf-${s.key}`} title="Enviar PDF" variant={s.paid ? "primary" : "outline"} onPress={() => pdf(s.key)} /> : null}
                        {s.paid ? (
                          <View style={styles.paid} testID="fill-cnis-paid">
                            <Text style={styles.hint}>Não consegue emitir o CNIS? Nossa equipe entra no seu Meu INSS e emite para você (pago).</Text>
                            <PrimaryButton testID="fill-cnis-support" title="Quero que a equipe emita" variant="secondary" onPress={() => router.push("/cnis")} />
                          </View>
                        ) : null}
                      </>
                    ) : null}
                  </View>
                );
              })}
              {camDenied ? (
                <View style={styles.card} testID="fill-camera-denied">
                  <Text style={styles.hint}>Precisamos da câmera para fotografar seus documentos. Libere nas configurações ou use a galeria.</Text>
                  <PrimaryButton testID="fill-open-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} />
                </View>
              ) : null}
              <PrimaryButton testID="fill-read" title="Ler meus dados com IA" loading={busy === "read"} onPress={read}
                icon={<MaterialCommunityIcons name="robot" size={26} color={colors.onBrandPrimary} />} />
              {busy === "read" ? <Text style={styles.hint}>Lendo os documentos... pode levar alguns segundos.</Text> : null}
            </>
          ) : (
            <View style={styles.card} testID="fill-form">
              <Text style={styles.h}>Confira seus dados</Text>
              <Text style={styles.hint}>Corrija o que estiver errado e preencha o que faltar.</Text>
              {FIELDS.map(({ k, l, num }) => (
                <View key={k} style={{ gap: 4 }}>
                  <Text style={styles.label}>{l}</Text>
                  <TextInput testID={`fill-${k}`} style={[styles.input, !form[k] && { borderColor: colors.warning }]} value={form[k]} keyboardType={num ? "number-pad" : "default"}
                    onChangeText={(v) => setForm({ ...form, [k]: v })} placeholderTextColor={colors.muted} placeholder={l} />
                </View>
              ))}
              <PrimaryButton testID="fill-save" title="Confirmar e preencher documentos" loading={busy === "save"} onPress={save} />
              <PrimaryButton testID="fill-retake" title="Enviar outras fotos" variant="outline" onPress={() => setForm(null)} />
            </View>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.surfaceSecondary },
  paid: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  cardOk: { borderColor: colors.success },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  hint: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  ok: { fontSize: fontSize.base, color: colors.success, fontWeight: "700" },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
  done: { alignItems: "center", gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  doneText: { fontSize: fontSize.lg, color: colors.onSurface, textAlign: "center", lineHeight: 30 },
});
