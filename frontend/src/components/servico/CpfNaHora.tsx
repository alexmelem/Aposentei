import { useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const mask = (v: string) => v.replace(/\D/g, "").slice(0, 11).replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
const cpfOk = (c: string) => {
  if (c.length !== 11 || /^(\d)\1+$/.test(c)) return false;
  const dv = (n: number) => { let t = 0; for (let i = 0; i < n; i++) t += +c[i] * (n + 1 - i); const r = (t * 10) % 11; return r === 10 ? 0 : r; };
  return dv(9) === +c[9] && dv(10) === +c[10];
};

/** Falta o CPF para pagar: completa aqui e segue o pagamento, sem sair da tela. */
export function CpfNaHora({ onOk, testID = "cpf-na-hora" }: { onOk: () => void; testID?: string }) {
  const [cpf, setCpf] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const { refresh } = useAuth();
  const salvar = async () => {
    setBusy(true); setErr(null);
    try {
      await api("/profile", { method: "PUT", body: JSON.stringify({ cpf }) });
      await refresh().catch(() => {});
      onOk();
    } catch (e: any) {
      const m = String(e?.message || "");
      setErr(m.includes("invalido") ? "CPF inválido. Confira os 11 números." : m.includes("cpf") ? "Este CPF já está em outra conta. Fale com o suporte." : "Não foi possível salvar. Tente de novo.");
    } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h}>Falta só o seu CPF</Text>
      <Text style={s.small}>O pagamento é emitido no seu nome. Informe o CPF e seguimos daqui mesmo.</Text>
      <TextInput testID={`${testID}-input`} value={mask(cpf)} onChangeText={(v) => setCpf(v.replace(/\D/g, ""))} keyboardType="number-pad" placeholder="000.000.000-00"
        placeholderTextColor={colors.muted} style={s.input} maxLength={14} accessibilityLabel="CPF" />
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : cpf.length === 11 && !cpfOk(cpf) ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-invalido`}>CPF inválido. Confira os números.</Text> : null}
      <PrimaryButton testID={`${testID}-salvar`} title="Salvar e continuar o pagamento" loading={busy} disabled={!cpfOk(cpf) || busy} onPress={salvar} />
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
});
