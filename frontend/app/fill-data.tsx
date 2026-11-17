import { useState } from "react";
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

const SLOTS = [
  { key: "rg", title: "RG ou CNH", hint: "Foto da frente e do verso (ou a CNH aberta)." },
  { key: "comprovante", title: "Comprovante de residência", hint: "Conta de luz, água ou telefone recente." },
];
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

  const send = async (slot: string, a: ImagePicker.ImagePickerAsset) => {
    setBusy(slot); setErr(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${t}` }, fields: { kind: slot }, files: { file: { uri: a.uri, name: a.fileName || "foto.jpg", mimeType: a.mimeType || "image/jpeg" } } });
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
    if (!r.canceled && r.assets?.[0]) await send(slot, r.assets[0]);
  };
  const gallery = async (slot: string) => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (!r.canceled && r.assets?.[0]) await send(slot, r.assets[0]);
  };

  const read = async () => {
    const ids = Object.values(docs).flat();
    if (!ids.length) return setErr("Envie pelo menos a foto do RG ou da CNH.");
    setBusy("read"); setErr(null);
    try {
      const [r, me] = await Promise.all([api<any>("/profile/extract", { method: "POST", body: JSON.stringify({ doc_ids: ids }) }), api<any>("/auth/me").catch(() => ({}))]);
      const f: Record<string, string> = {};
      FIELDS.forEach(({ k }) => { f[k] = String(r.fields?.[k] || me?.[k] || ""); });
      setForm(f);
    } catch { setErr("A IA não conseguiu ler agora. Tente de novo."); } finally { setBusy(null); }
  };

  const save = async () => {
    if (!form) return;
    if (!form.name.trim() || form.cpf.replace(/\D/g, "").length !== 11) return setErr("Confira o nome e o CPF (11 números).");
    setBusy("save"); setErr(null);
    try {
      await api("/profile", { method: "PUT", body: JSON.stringify(form) });  // o servidor já refaz os documentos ainda não assinados
      setSaved(true);
    } catch (e: any) {
      setErr(({ cpf_invalido: "CPF inválido.", cep_invalido: "CEP inválido (8 números)." } as any)[e.message] || "Não foi possível salvar. Tente de novo.");
    } finally { setBusy(null); }
  };

  if (saved) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Meus dados" />
        <View style={[styles.done, { margin: spacing.md }]} testID="fill-done">
          <MaterialCommunityIcons name="file-sign" size={56} color={colors.success} />
          <Text style={styles.doneText}>Pronto! A procuração, o termo e o contrato já foram preenchidos com os seus dados.</Text>
          <PrimaryButton testID="fill-go-sign" title="Conferir e assinar" onPress={() => router.replace("/sign")} />
        </View>
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <ScreenHeader title="Meus dados" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          <Text style={styles.lead}>Tire foto dos seus documentos. A IA lê os dados e preenche a procuração, o termo e o contrato para você. Depois é só conferir.</Text>
          {!form ? (
            <>
              {SLOTS.map((s) => (
                <View key={s.key} style={styles.card} testID={`fill-slot-${s.key}`}>
                  <View style={styles.row}>
                    <MaterialCommunityIcons name={docs[s.key]?.length ? "check-circle" : "card-account-details"} size={30} color={docs[s.key]?.length ? colors.success : colors.brandPrimary} />
                    <View style={{ flex: 1 }}><Text style={styles.h}>{s.title}</Text><Text style={styles.hint}>{s.hint}</Text></View>
                  </View>
                  {docs[s.key]?.length ? <Text style={styles.ok}>{docs[s.key].length} foto(s) enviada(s)</Text> : null}
                  {busy === s.key ? <ActivityIndicator color={colors.brandPrimary} /> : (
                    <View style={styles.row}>
                      <View style={{ flex: 1 }}><PrimaryButton testID={`fill-camera-${s.key}`} title="Tirar foto" onPress={() => camera(s.key)} /></View>
                      <View style={{ flex: 1 }}><PrimaryButton testID={`fill-gallery-${s.key}`} title="Galeria" variant="outline" onPress={() => gallery(s.key)} /></View>
                    </View>
                  )}
                </View>
              ))}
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
          {err ? <Text style={styles.err} testID="fill-error">{err}</Text> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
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
