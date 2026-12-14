import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const maskComp = (v: string) => v.replace(/\D/g, "").slice(0, 6).replace(/^(\d{2})(\d)/, "$1/$2");
const okComp = (c: string) => /^(0[1-9]|1[0-2])\/\d{4}$/.test(c);
const num = (v: string) => Number(v.includes(",") ? v.replace(/\./g, "").replace(",", ".") : v);
const CODIGOS = [["1007", "1007 · 20% (contribuinte individual)"], ["1406", "1406 · 20% (facultativo)"], ["1163", "1163 · 11% (plano simplificado)"], ["1473", "1473 · 11% (facultativo simplificado)"], ["1929", "1929 · 5% (baixa renda)"]] as const;

/** Contribuições pagas por guia (GPS/carnê) lançadas à mão: um mês ou um período com o mesmo valor. Opcional. */
export function GuiasManual({ onSalvo, testID, url = "/simulacao/consumidor/guias" }: { onSalvo: (d: any) => void; testID: string; url?: string }) {
  const [aberto, setAberto] = useState(false);
  const [de, setDe] = useState("");
  const [ate, setAte] = useState("");
  const [valor, setValor] = useState("");
  const [tipo, setTipo] = useState<"pago" | "salario">("pago");
  const [codigo, setCodigo] = useState("1007");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const salvar = async () => {
    setErr(""); setOk("");
    if (!okComp(de) || (ate && !okComp(ate)) || !(num(valor) > 0)) { setErr("Use os meses no formato MM/AAAA e o valor em reais (ex.: 282,40)."); return; }
    setBusy(true);
    try {
      const x = await api<any>(url, { method: "POST", body: JSON.stringify({ de, ate: ate || null, valor: num(valor), tipo, codigo: tipo === "pago" ? codigo : null }) });
      onSalvo(x);
      setOk(`${x.incluidos === 1 ? "1 mês incluído" : `${x.incluidos} meses incluídos`}${x.ja_no_cnis ? `; ${x.ja_no_cnis === 1 ? "1 mês já estava" : `${x.ja_no_cnis} meses já estavam`} no CNIS e não contou de novo` : ""}. Salário de contribuição usado: ${Number(x.salario).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}.`);
      setDe(""); setAte(""); setValor("");
    } catch (e: any) { setErr(msgErro(e, "Não foi possível lançar agora.")); } finally { setBusy(false); }
  };
  if (!aberto) return (
    <Pressable onPress={() => setAberto(true)} style={s.link} accessibilityRole="button" testID={`${testID}-abrir`}>
      <Text style={s.linkT}>+ Lançar contribuições pagas por guia (GPS/carnê)</Text>
    </Pressable>
  );
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Contribuições pagas por guia</Text>
      <Text style={s.small}>Para um mês, preencha só o “De”. Para um período com o mesmo valor, preencha “De” e “Até”. O mês que já está no CNIS não conta duas vezes.</Text>
      <View style={s.row}>
        <View style={s.col}><Text style={s.lbl}>De</Text><TextInput testID={`${testID}-de`} value={de} onChangeText={(v) => setDe(maskComp(v))} placeholder="MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={7} style={s.input} /></View>
        <View style={s.col}><Text style={s.lbl}>Até (opcional)</Text><TextInput testID={`${testID}-ate`} value={ate} onChangeText={(v) => setAte(maskComp(v))} placeholder="MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={7} style={s.input} /></View>
      </View>
      <View style={s.row} accessibilityRole="radiogroup">
        {([["pago", "Valor pago na guia"], ["salario", "Salário de contribuição"]] as const).map(([k, t]) => (
          <Pressable key={k} testID={`${testID}-tipo-${k}`} onPress={() => setTipo(k)} style={[s.chip, tipo === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: tipo === k }}>
            <Text style={[s.chipT, tipo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <Text style={s.lbl}>{tipo === "pago" ? "Valor pago por mês (R$)" : "Salário de contribuição por mês (R$)"}</Text>
      <TextInput testID={`${testID}-valor`} value={valor} onChangeText={(v) => setValor(v.replace(/[^\d.,]/g, ""))} placeholder="ex.: 282,40" placeholderTextColor={colors.muted} keyboardType="decimal-pad" style={s.input} />
      {tipo === "pago" ? (<>
        <Text style={s.lbl}>Código de pagamento da guia</Text>
        <View style={s.wrap}>
          {CODIGOS.map(([k, t]) => (
            <Pressable key={k} testID={`${testID}-cod-${k}`} onPress={() => setCodigo(k)} style={[s.chip, codigo === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: codigo === k }}>
              <Text style={[s.chipT, codigo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
            </Pressable>
          ))}
        </View>
        <Text style={s.small}>O app divide o valor pago pela alíquota do código para achar o salário de contribuição.</Text>
      </>) : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {ok ? <Text style={[s.small, { color: colors.success }]} testID={`${testID}-ok`}>{ok}</Text> : null}
      <Pressable testID={`${testID}-salvar`} onPress={salvar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Lançar as guias</Text>}
      </Pressable>
      <Pressable onPress={() => setAberto(false)} style={s.link} accessibilityRole="button" testID={`${testID}-fechar`}><Text style={s.linkT}>Fechar</Text></Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: 13, fontWeight: "700", color: colors.muted },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  col: { flexGrow: 1, flexBasis: 130, gap: 4 },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: 16, color: colors.onSurface, backgroundColor: colors.surface },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
});
