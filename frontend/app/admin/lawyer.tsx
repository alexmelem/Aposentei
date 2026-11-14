import { useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const FIELDS = [
  { key: "name", label: "Nome" },
  { key: "email", label: "E-mail (recebe convite da reunião)" },
  { key: "specialty", label: "Especialidade" },
  { key: "oab", label: "OAB" },
  { key: "photo_url", label: "Link da foto (opcional)" },
  { key: "bio", label: "Apresentação" },
];

export default function AdminLawyer() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [f, setF] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [confirmDel, setConfirmDel] = useState(false);

  useEffect(() => { if (id) api<any[]>("/admin/lawyers").then((rows) => { const l = rows.find((x) => x.lawyer_id === id); if (l) setF({ name: l.name, email: l.email || "", specialty: l.specialty, oab: l.oab, photo_url: l.photo_url, bio: l.bio }); }).catch(() => {}); }, [id]);
  const goBack = () => (router.canGoBack() ? router.back() : router.replace("/admin"));

  const save = async () => {
    if (!f.name || !f.email || !f.specialty || !f.oab) return setErr("Preencha nome, e-mail, especialidade e OAB.");
    setBusy(true); setErr(null);
    try {
      const body = JSON.stringify({ ...f, photo_url: f.photo_url || undefined });
      if (id) await api(`/admin/lawyers/${id}`, { method: "PUT", body });
      else await api("/admin/lawyers", { method: "POST", body });
      goBack();
    } catch { setErr("Erro ao salvar. Confira o e-mail."); } finally { setBusy(false); }
  };

  const remove = async () => {
    if (!confirmDel) return setConfirmDel(true);
    setBusy(true);
    try { await api(`/admin/lawyers/${id}`, { method: "DELETE" }); goBack(); } catch { setErr("Erro ao excluir."); } finally { setBusy(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title={id ? "Editar advogado" : "Cadastrar advogado"} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {FIELDS.map((x) => (
            <View key={x.key} style={{ gap: 4 }}>
              <Text style={styles.label}>{x.label}</Text>
              <TextInput testID={`lawyer-field-${x.key}`} style={[styles.input, x.key === "bio" && { minHeight: 100, textAlignVertical: "top", paddingTop: spacing.sm }]} multiline={x.key === "bio"}
                value={f[x.key] || ""} onChangeText={(v) => setF({ ...f, [x.key]: v })} autoCapitalize={x.key === "email" || x.key === "photo_url" ? "none" : "sentences"} />
            </View>
          ))}
          {err ? <Text style={styles.err} testID="lawyer-form-error">{err}</Text> : null}
          <PrimaryButton testID="lawyer-form-save" title="Salvar" onPress={save} loading={busy} />
          {id ? <PrimaryButton testID="lawyer-form-delete" title={confirmDel ? "Toque de novo para confirmar" : "Excluir advogado"} variant="danger" onPress={remove} /> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
});
