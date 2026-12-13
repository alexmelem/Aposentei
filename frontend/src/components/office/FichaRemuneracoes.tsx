import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

type L = { competencia: string; valor: string };
const maskComp = (v: string) => v.replace(/\D/g, "").slice(0, 6).replace(/^(\d{2})(\d)/, "$1/$2");
const okComp = (c: string) => /^(0[1-9]|1[0-2])\/\d{4}$/.test(c);
// "1.650,50" ou "1650,50" (vírgula decimal) e "1650.50" (ponto decimal, sem vírgula)
const num = (v: string) => Number(v.includes(",") ? v.replace(/\./g, "").replace(",", ".") : /\.\d{1,2}$/.test(v) ? v : v.replace(/\./g, ""));

/** Análise mista: corrigir remunerações lidas errado ou incluir mês a mês (só se o usuário quiser). Valor vazio tira o mês. */
export function FichaRemuneracoes({ cid, vid, onSalvo, url, metodo = "PUT", rotulo = "Corrigir ou incluir remunerações (opcional)" }:
  { cid?: string; vid: number | string; onSalvo: (d: any) => void; url?: string; metodo?: string; rotulo?: string }) {
  const [aberto, setAberto] = useState(false);
  const [ls, setLs] = useState<L[]>([{ competencia: "", valor: "" }]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const mudar = (i: number, k: keyof L, x: string) => { setErr(""); setLs(ls.map((l, j) => (j === i ? { ...l, [k]: k === "competencia" ? maskComp(x) : x.replace(/[^\d.,]/g, "") } : l))); };
  const salvar = async () => {
    const itens = ls.filter((l) => l.competencia || l.valor);
    const ruim = itens.find((l) => !okComp(l.competencia) || (l.valor && !(num(l.valor) >= 0)));
    if (!itens.length || ruim) { setErr("Use o mês no formato MM/AAAA e o valor em reais (ex.: 2.350,00). Valor vazio tira o mês."); return; }
    setBusy(true);
    try {
      onSalvo(await api(url || `/office/clients/${cid}/cnis/vinculos/${vid}/remuneracoes`, { method: metodo, body: JSON.stringify({ itens: itens.map((l) => ({ competencia: l.competencia, valor: l.valor ? num(l.valor) : null })) }) }));
      setLs([{ competencia: "", valor: "" }]); setAberto(false);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível salvar agora.")); } finally { setBusy(false); }
  };
  if (!aberto) return (
    <Pressable onPress={() => setAberto(true)} style={s.link} accessibilityRole="button" testID={`ficha-rem-editar-${vid}`}>
      <Text style={s.linkT}>{rotulo}</Text>
    </Pressable>
  );
  return (
    <View style={s.card} testID={`ficha-rem-editor-${vid}`}>
      <Text style={s.t}>Corrigir ou incluir remunerações</Text>
      <Text style={s.small}>Digite o mês e o valor certo. Mês que já existe é corrigido; mês novo é incluído. Deixe o valor vazio para tirar o mês. Fica marcado como ajuste manual.</Text>
      {ls.map((l, i) => (
        <View key={i} style={s.row}>
          <TextInput value={l.competencia} onChangeText={(x) => mudar(i, "competencia", x)} style={[s.input, { flex: 1 }]} placeholder="MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={7} testID={`ficha-rem-${vid}-${i}-comp`} />
          <TextInput value={l.valor} onChangeText={(x) => mudar(i, "valor", x)} style={[s.input, { flex: 1.3 }]} placeholder="Valor R$" placeholderTextColor={colors.muted} keyboardType="decimal-pad" testID={`ficha-rem-${vid}-${i}-valor`} />
        </View>
      ))}
      <Pressable onPress={() => setLs([...ls, { competencia: "", valor: "" }])} style={s.link} accessibilityRole="button" testID={`ficha-rem-${vid}-outro`}><Text style={s.linkT}>+ Outro mês</Text></Pressable>
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`ficha-rem-${vid}-erro`}>{err}</Text> : null}
      <View style={s.row}>
        <Pressable onPress={salvar} disabled={busy} style={s.btn} accessibilityRole="button" testID={`ficha-rem-${vid}-salvar`}>
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar e recalcular</Text>}
        </Pressable>
        <Pressable onPress={() => setAberto(false)} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Cancelar</Text></Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 15, lineHeight: 21, color: colors.muted },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center", flexWrap: "wrap" },
  input: { minWidth: 110, minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: 16, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { flexGrow: 1, minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "flex-start" },
  linkT: { fontSize: 15, fontWeight: "800", color: colors.brandPrimary, textDecorationLine: "underline" },
});
