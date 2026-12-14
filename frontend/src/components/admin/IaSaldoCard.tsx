import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const usd = (v?: number | null) => (v == null ? "—" : `US$ ${v.toFixed(2).replace(".", ",")}`);
const num = (v: string) => Number(v.replace(/\./g, "").replace(",", "."));

/** Saldo da leitura por IA: uso estimado contra o saldo informado pela equipe; avisa com 80%, 95% e quando acaba. */
export function IaSaldoCard() {
  const [d, setD] = useState<any>(null);
  const [lim, setLim] = useState("");
  const [gasto, setGasto] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/admin/ia/saldo").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);
  const salvar = async () => {
    setMsg(null);
    if (!(num(lim) > 0)) { setMsg({ ok: false, t: "Escreva o saldo total da chave em dólares (ex.: 50)." }); return; }
    setBusy(true);
    try {
      setD(await api<any>("/admin/ia/saldo", { method: "PUT", body: JSON.stringify({ limite_usd: num(lim), gasto_usd: gasto.trim() ? num(gasto) : null }) }));
      setMsg({ ok: true, t: "Saldo salvo. Os avisos de 80% e 95% voltam a valer." }); setLim(""); setGasto("");
    } catch { setMsg({ ok: false, t: "Não foi possível salvar. Tente de novo." }); } finally { setBusy(false); }
  };
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return null;
  const cor = d.esgotado_em || (d.pct ?? 0) >= 95 ? colors.error : (d.pct ?? 0) >= 80 ? colors.warning : colors.success;
  return (
    <View style={s.card} testID="ia-saldo-card">
      <Text style={s.t}>Saldo da leitura por IA</Text>
      {d.esgotado_em ? (
        <Text style={[s.p, { color: colors.error, fontWeight: "700" }]} testID="ia-saldo-esgotado">O saldo acabou em {new Date(d.esgotado_em).toLocaleString("pt-BR")}. Adicione saldo em Perfil › Manage plan › Universal Key › Add Balance e salve o novo saldo aqui.</Text>
      ) : null}
      <Text style={s.p} testID="ia-saldo-uso">Uso estimado: <Text style={{ fontWeight: "800", color: cor }}>{usd(d.gasto_usd)}</Text>{d.limite_usd ? ` de ${usd(d.limite_usd)} (${String(d.pct).replace(".", ",")}%)` : " — informe o saldo para receber os avisos"}</Text>
      {d.limite_usd ? <View style={s.barra}><View style={[s.cheio, { width: `${Math.min(100, d.pct || 0)}%`, backgroundColor: cor }]} /></View> : null}
      <Text style={s.small}>A plataforma não mostra o saldo para o app: o uso é uma estimativa de cada leitura e é corrigido com o valor real quando o saldo acaba. A equipe recebe aviso com 80%, 95% e quando acabar.</Text>
      <Text style={s.lbl}>Saldo total da chave depois da recarga (US$)</Text>
      <TextInput testID="ia-saldo-limite" value={lim} onChangeText={setLim} placeholder="ex.: 50" placeholderTextColor={colors.muted} keyboardType="decimal-pad" style={s.input} />
      <Text style={s.lbl}>Já usado (US$, opcional)</Text>
      <TextInput testID="ia-saldo-gasto" value={gasto} onChangeText={setGasto} placeholder="vazio = mantém a estimativa" placeholderTextColor={colors.muted} keyboardType="decimal-pad" style={s.input} />
      {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID="ia-saldo-msg">{msg.t}</Text> : null}
      <Pressable testID="ia-saldo-salvar" onPress={salvar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar saldo</Text>}
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  small: { fontSize: 13, lineHeight: 19, color: colors.muted },
  lbl: { fontSize: 13, fontWeight: "700", color: colors.muted },
  barra: { height: 10, borderRadius: 5, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  cheio: { height: 10, borderRadius: 5 },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: 16, color: colors.onSurface },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
