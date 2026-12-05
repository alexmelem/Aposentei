import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { Stack, useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const ROT: Record<string, string> = { numero: "Número", data: "Data do ato (AAAA-MM-DD)", vigencia_inicio: "Início da vigência (AAAA-MM-DD)", fonte: "Fonte oficial",
  observacao: "Observação", enunciado: "Enunciado", requisitos: "Requisitos", nao_afirma: "O que não afirma", ato_fundamento: "Ato de fundamento (AT-xx)" };
const EST: Record<string, string> = { rascunho: "Rascunho para conferir", sem_rascunho: "Sem rascunho: preencha", aprovada: "Aprovado", recusada: "Recusado" };

/** Curadoria: confere o rascunho de cada ato e tese, ajusta se quiser e aprova. Só o aprovado entra na base e pode ser citado. */
export default function Curadoria() {
  const [d, setD] = useState<any>(null);
  const [filtro, setFiltro] = useState<"ato" | "tese">("ato");
  const load = useCallback(() => { api<any>("/admin/base-curada/propostas").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);
  if (d === null) return <View style={s.center}><ActivityIndicator color={colors.brandPrimary} /></View>;
  if (d === false) return <View style={s.center}><Text style={s.p}>Não foi possível abrir a curadoria.</Text></View>;
  const itens = d.itens.filter((x: any) => x.tipo === filtro);
  return (
    <ScrollView style={s.root} contentContainerStyle={s.body} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="curadoria">
      <Stack.Screen options={{ title: "Curadoria: atos e teses" }} />
      <View style={s.card}>
        <Text style={s.h}>Confira e aprove</Text>
        <Text style={s.p}>Cada item traz um rascunho. Ajuste o que precisar e toque em Aprovar: só o aprovado passa a ser citado nos recursos.</Text>
        <Text style={s.p} testID="curadoria-contagem">Atos citáveis: {d.atos_citaveis} · teses enunciadas: {d.teses_citaveis}</Text>
      </View>
      <View style={s.row}>
        {(["ato", "tese"] as const).map((t) => (
          <Pressable key={t} testID={`curadoria-filtro-${t}`} onPress={() => setFiltro(t)} style={[s.chip, filtro === t && s.chipOn]} accessibilityRole="button">
            <Text style={[s.p, filtro === t && { color: colors.onBrandPrimary }]}>{t === "ato" ? "Leis e normas" : "Teses"}</Text>
          </Pressable>
        ))}
      </View>
      {itens.map((x: any) => <Item key={`${x.tipo}-${x.codigo}`} x={x} onDone={setD} />)}
    </ScrollView>
  );
}

function Item({ x, onDone }: { x: any; onDone: (d: any) => void }) {
  const [f, setF] = useState<Record<string, string>>(x.proposta);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const decidir = async (acao: "aprovar" | "recusar") => {
    setBusy(acao); setErr("");
    try { onDone(await api<any>(`/admin/base-curada/propostas/${x.tipo}/${x.codigo}`, { method: "POST", body: JSON.stringify({ acao, campos: f }) })); }
    catch (e: any) { let m = String(e?.message || "Não foi possível salvar."); try { m = JSON.parse(m).texto || m; } catch {} setErr(m); } finally { setBusy(""); }
  };
  const ok = x.estado === "aprovada";
  return (
    <View style={[s.card, ok && { borderColor: colors.success }]} testID={`curadoria-${x.codigo}`}>
      <Text style={s.t}>{x.codigo} · {x.titulo}</Text>
      <Text style={[s.tag, { color: ok ? colors.success : x.estado === "recusada" ? colors.error : colors.brandPrimary }]}>{EST[x.estado] || x.estado}</Text>
      {Object.keys(f).map((k) => (
        <View key={k} style={{ gap: 4 }}>
          <Text style={s.lbl}>{ROT[k] || k}</Text>
          <TextInput testID={`curadoria-${x.codigo}-${k}`} value={f[k]} onChangeText={(v) => setF({ ...f, [k]: v })} multiline={["enunciado", "requisitos", "nao_afirma", "observacao", "fonte"].includes(k)}
            style={[s.input, ["enunciado", "requisitos", "nao_afirma", "observacao"].includes(k) && { minHeight: 120, textAlignVertical: "top" }]} placeholderTextColor={colors.muted} placeholder="A preencher" />
        </View>
      ))}
      {err ? <Text style={[s.p, { color: colors.error }]} testID={`curadoria-${x.codigo}-erro`}>{err}</Text> : null}
      <View style={s.row}>
        <Pressable testID={`curadoria-${x.codigo}-aprovar`} onPress={() => decidir("aprovar")} style={s.btn} accessibilityRole="button">
          {busy === "aprovar" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{ok ? "Salvar e manter aprovado" : "Aprovar"}</Text>}
        </Pressable>
        {<Pressable testID={`curadoria-${x.codigo}-recusar`} onPress={() => decidir("recusar")} style={s.btnO} accessibilityRole="button">
          {busy === "recusar" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>{ok ? "Retirar aprovação" : "Recusar"}</Text>}
        </Pressable>}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: spacing.lg },
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  tag: { fontSize: fontSize.sm, fontWeight: "800" },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: spacing.md, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 44, color: colors.onSurface, fontSize: fontSize.sm, backgroundColor: colors.surfaceSecondary },
  btn: { flex: 1, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center" },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
