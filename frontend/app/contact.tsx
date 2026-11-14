import { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

const TIMES = ["Manhã (8h às 12h)", "Tarde (12h às 18h)", "Noite (18h às 21h)", "Qualquer horário"];
const digits = (v: string) => v.replace(/\D/g, "");
const fmtPhone = (v: string) => { const d = digits(v).slice(0, 11); return d.length > 10 ? `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}` : d.length > 6 ? `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}` : d.length > 2 ? `(${d.slice(0, 2)}) ${d.slice(2)}` : d; };
const fmtCep = (v: string) => { const d = digits(v).slice(0, 8); return d.length > 5 ? `${d.slice(0, 5)}-${d.slice(5)}` : d; };

export default function Contact() {
  const { next } = useLocalSearchParams<{ next?: string }>();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user, setUser } = useAuth();
  const u: any = user || {};
  const [f, setF] = useState<Record<string, string>>({
    whatsapp: fmtPhone(u.whatsapp || u.phone || ""), phone: fmtPhone(u.phone && u.phone !== u.whatsapp ? u.phone : ""), cep: fmtCep(u.cep || ""), logradouro: u.logradouro || "",
    numero: u.numero || "", complemento: u.complemento || "", bairro: u.bairro || "", cidade: u.cidade || "", uf: u.uf || "", best_time: u.best_time || "",
  });
  const [cepBusy, setCepBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const set = (k: string, v: string) => setF((x) => ({ ...x, [k]: v }));

  const onCep = async (v: string) => {
    set("cep", fmtCep(v));
    if (digits(v).length !== 8) return;
    setCepBusy(true); setErr(null);
    try {
      const r: any = await api(`/cep/${digits(v)}`);
      setF((x) => ({ ...x, cep: fmtCep(v), logradouro: r.logradouro || x.logradouro, bairro: r.bairro || x.bairro, cidade: r.cidade || x.cidade, uf: r.uf || x.uf }));
    } catch { setF((x) => ({ ...x, logradouro: "", bairro: "", cidade: "", uf: "" })); setErr("Não achamos esse CEP. Preencha o endereço abaixo."); } finally { setCepBusy(false); }
  };

  const save = async () => {
    if (digits(f.whatsapp).length < 10) return setErr("Digite seu WhatsApp com DDD.");
    if (digits(f.cep).length !== 8) return setErr("Digite o CEP com 8 números.");
    if (!f.logradouro.trim() || !f.numero.trim() || !f.bairro.trim() || !f.cidade.trim() || f.uf.trim().length !== 2) return setErr("Complete o endereço (rua, número, bairro, cidade e estado).");
    setErr(null); setBusy(true);
    try {
      const body = { ...f, whatsapp: digits(f.whatsapp), phone: digits(f.phone), cep: digits(f.cep) };
      const nu = await api<any>("/profile", { method: "PUT", body: JSON.stringify(body) });
      setUser?.(nu);
      if (next === "analysis") router.replace("/(onboarding)/quiz");
      else router.back();
    } catch (e: any) { setErr(e.message === "whatsapp_invalido" ? "WhatsApp inválido." : e.message === "cep_invalido" ? "CEP inválido." : "Não foi possível salvar."); } finally { setBusy(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Seus contatos" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          <Text style={styles.intro}>Precisamos destes dados para nossa equipe falar com você sobre o seu pedido.</Text>
          <Field label="WhatsApp com DDD" testID="contact-whatsapp" value={f.whatsapp} onChange={(v) => set("whatsapp", fmtPhone(v))} kb="phone-pad" ph="(11) 99999-9999" />
          <Field label="Outro telefone (opcional)" testID="contact-phone" value={f.phone} onChange={(v) => set("phone", fmtPhone(v))} kb="phone-pad" ph="(11) 3333-3333" />
          <View style={{ gap: 4 }}>
            <Text style={styles.label}>CEP</Text>
            <View style={styles.row}>
              <TextInput testID="contact-cep" style={[styles.input, { flex: 1 }]} value={f.cep} onChangeText={onCep} keyboardType="number-pad" placeholder="00000-000" placeholderTextColor={colors.muted} />
              {cepBusy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
            </View>
          </View>
          {err ? <Text style={styles.err} testID="contact-error">{err}</Text> : null}
          <Field label="Rua" testID="contact-logradouro" value={f.logradouro} onChange={(v) => set("logradouro", v)} />
          <View style={styles.row}>
            <View style={{ flex: 1 }}><Field label="Número" testID="contact-numero" value={f.numero} onChange={(v) => set("numero", v)} kb="number-pad" /></View>
            <View style={{ flex: 2 }}><Field label="Complemento" testID="contact-complemento" value={f.complemento} onChange={(v) => set("complemento", v)} ph="Apto, casa..." /></View>
          </View>
          <Field label="Bairro" testID="contact-bairro" value={f.bairro} onChange={(v) => set("bairro", v)} />
          <View style={styles.row}>
            <View style={{ flex: 3 }}><Field label="Cidade" testID="contact-cidade" value={f.cidade} onChange={(v) => set("cidade", v)} /></View>
            <View style={{ flex: 1 }}><Field label="Estado" testID="contact-uf" value={f.uf} onChange={(v) => set("uf", v.replace(/[^a-zA-Z]/g, "").toUpperCase().slice(0, 2))} ph="SP" /></View>
          </View>
          <Text style={styles.label}>Melhor horário para ligarmos</Text>
          <View style={styles.chips}>
            {TIMES.map((t, i) => (
              <Pressable key={t} testID={`contact-time-${i}`} onPress={() => set("best_time", t)} style={[styles.chip, f.best_time === t && styles.chipOn]}>
                <Text style={[styles.chipText, f.best_time === t && { color: colors.onBrandPrimary }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          {err ? <Text style={styles.err}>{err}</Text> : null}
          <PrimaryButton testID="contact-save" title={next === "analysis" ? "Salvar e continuar" : "Salvar contatos"} onPress={save} loading={busy} />
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

function Field({ label, value, onChange, testID, kb, ph }: { label: string; value: string; onChange: (v: string) => void; testID: string; kb?: any; ph?: string }) {
  return (
    <View style={{ gap: 4 }}>
      <Text style={styles.label}>{label}</Text>
      <TextInput testID={testID} style={styles.input} value={value} onChangeText={onChange} keyboardType={kb || "default"} placeholder={ph} placeholderTextColor={colors.muted} />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  intro: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 48, maxWidth: "100%", paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
});
