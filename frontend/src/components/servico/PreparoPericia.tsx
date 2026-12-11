import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { EmitirRelatorio } from "./EmitirRelatorio";

const TIPOS = [["temporaria", "Auxílio-doença"], ["permanente", "Invalidez"], ["acidente", "Acidente"], ["bpc", "BPC/LOAS"]];

/** Preparação para a perícia: o que levar, como se preparar, perguntas comuns e o que fazer depois. */
export function PreparoPericia({ url, caseId, testID }: { url: string; caseId?: string; testID: string }) {
  const [f, setF] = useState({ tipo: "temporaria", condicao: "", trabalho: "", data: "", tem_laudo: true });
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const gerar = async () => {
    setErr("");
    let data_pericia = null;
    if (f.data) { const [d, m, a] = f.data.split("/"); if (!(d && m && a?.length === 4)) { setErr("Data da perícia como dd/mm/aaaa."); return; } data_pericia = `${a}-${m.padStart(2, "0")}-${d.padStart(2, "0")}`; }
    setBusy(true);
    try { setR(await api<any>(url, { method: "POST", body: JSON.stringify({ tipo: f.tipo, condicao: f.condicao, trabalho: f.trabalho, tem_laudo: f.tem_laudo, data_pericia, case_id: caseId || null }) })); }
    catch (e: any) { let t = String(e?.message || "Não foi possível gerar agora."); try { t = JSON.parse(t).texto || t; } catch {} setErr(t === "saldo_insuficiente" ? "Créditos insuficientes." : t); }
    finally { setBusy(false); }
  };
  const lista = (t: string, itens: string[], k: string, n = false) => (
    <View style={{ gap: 4 }} testID={`${testID}-${k}`}>
      <Text style={s.sec}>{t}</Text>
      {itens.map((x, i) => <Text key={i} style={s.p}>{n ? `${i + 1}.` : "☐"} {x}</Text>)}
    </View>
  );
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Preparação para a perícia</Text>
      <View style={s.row}>
        {TIPOS.map(([k, rot]) => (
          <Pressable key={k} testID={`${testID}-tipo-${k}`} onPress={() => setF({ ...f, tipo: k })} style={[s.chip, f.tipo === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: f.tipo === k }}>
            <Text style={[s.chipT, f.tipo === k && { color: colors.onBrandPrimary }]}>{rot}</Text>
          </Pressable>
        ))}
      </View>
      <Text style={s.lbl}>Qual é a doença ou condição? (opcional)</Text>
      <TextInput testID={`${testID}-condicao`} value={f.condicao} onChangeText={(v) => setF({ ...f, condicao: v })} placeholder="ex.: hérnia de disco lombar" placeholderTextColor={colors.muted} style={s.input} />
      <Text style={s.lbl}>Seu trabalho (opcional)</Text>
      <TextInput testID={`${testID}-trabalho`} value={f.trabalho} onChangeText={(v) => setF({ ...f, trabalho: v })} placeholder="ex.: auxiliar de limpeza, carrega peso" placeholderTextColor={colors.muted} style={s.input} />
      <Text style={s.lbl}>Data da perícia (opcional)</Text>
      <TextInput testID={`${testID}-data`} value={f.data} onChangeText={(v) => setF({ ...f, data: v.replace(/[^\d/]/g, "").slice(0, 10) })} placeholder="dd/mm/aaaa" placeholderTextColor={colors.muted} keyboardType="number-pad" style={s.input} />
      <View style={s.linha}>
        <Text style={[s.p, { flex: 1 }]}>Já tenho laudo médico recente</Text>
        <Switch testID={`${testID}-laudo`} value={f.tem_laudo} onValueChange={(v) => setF({ ...f, tem_laudo: v })} trackColor={{ true: colors.brandPrimary }} style={{ transform: [{ scale: 1.2 }] }} />
      </View>
      {err ? <Text style={[s.p, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      <Pressable testID={`${testID}-gerar`} onPress={gerar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{r ? "Gerar de novo" : "Gerar o meu roteiro"}</Text>}
      </Pressable>
      {r ? (
        <View style={{ gap: spacing.md }} testID={`${testID}-resultado`}>
          {r.agenda ? <Text style={[s.sec, { color: colors.warning }]}>{r.agenda}</Text> : null}
          {lista("O que levar", r.levar, "levar")}
          {lista("Como se preparar", r.preparo, "preparo", true)}
          {lista("Perguntas que o perito costuma fazer", r.perguntas, "perguntas", true)}
          {lista("Depois da perícia", r.depois, "depois", true)}
          <Text style={s.small}>{r.aviso}</Text>
          <EmitirRelatorio titulo="Preparação para a perícia" servico="preparacao-pericia" testID={`${testID}-relatorio`} linhas={() => [
            ...(r.agenda ? [r.agenda, ""] : []), "O QUE LEVAR", ...(r.levar || []).map((x: string) => `☐ ${x}`), "", "COMO SE PREPARAR", ...(r.preparo || []).map((x: string, i: number) => `${i + 1}. ${x}`),
            "", "PERGUNTAS QUE O PERITO COSTUMA FAZER", ...(r.perguntas || []).map((x: string, i: number) => `${i + 1}. ${x}`), "", "DEPOIS DA PERÍCIA", ...(r.depois || []).map((x: string, i: number) => `${i + 1}. ${x}`), "", r.aviso || ""]} />
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: 15, color: colors.onSurface },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: 14, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
