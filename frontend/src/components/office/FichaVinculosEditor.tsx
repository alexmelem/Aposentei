import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

type V = { id: number | null; empregador: string; inicio: string; fim: string; removido: boolean; origem: string; manual?: boolean };
const br = (iso?: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
const mask = (v: string) => v.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2})\/(\d{2})(\d)/, "$1/$2/$3");
const ok = (b: string) => /^\d{2}\/\d{2}\/\d{4}$/.test(b);

/** Análise mista na ficha: corrigir, tirar ou incluir vínculos sobre a leitura automática do CNIS. */
export function FichaVinculosEditor({ cid, vinculos, onSalvo, onFechar }: { cid: string; vinculos: any[]; onSalvo: (d: any) => void; onFechar: () => void }) {
  const [vs, setVs] = useState<V[]>(() => vinculos.map((v) => ({ id: v.id, manual: v.origem === "manual", empregador: v.empregador || "", inicio: br(v.inicio), fim: br(v.fim), removido: false, origem: v.origem || "cnis" })));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const mudar = (i: number, k: "empregador" | "inicio" | "fim", x: string) => (setErr(""), setVs(vs.map((v, j) => (j === i ? { ...v, [k]: k === "empregador" ? x : mask(x) } : v))));
  const enviar = async (lista: V[]) => {
    setErr("");
    const ruim = lista.find((v) => !v.removido && (!ok(v.inicio) || (v.fim && !ok(v.fim))));
    if (ruim) { setErr(`Confira as datas de ${ruim.empregador || "um vínculo"} (dd/mm/aaaa).`); return; }
    setBusy(true);
    try {
      onSalvo(await api(`/office/clients/${cid}/cnis/vinculos`, { method: "PUT", body: JSON.stringify({ vinculos: lista.filter((v) => !(v.id === null && v.removido)).map(({ origem: _o, ...v }) => v) }) }));
      onFechar();
    } catch (e: any) { setErr(msgErro(e, "Não foi possível salvar agora.")); } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="ficha-editor">
      <Text style={s.t}>Corrigir ou incluir vínculos</Text>
      <Text style={s.small}>A leitura automática continua guardada. O que você mudar aqui entra no cálculo como ajuste manual. Saída vazia = vínculo em aberto.</Text>
      {vs.map((v, i) => v.removido ? (
        <View key={i} style={[s.item, { opacity: 0.7 }]} testID={`ficha-editor-${i}-removido`}>
          <Text style={[s.small, { flex: 1 }]}>{v.empregador || "Vínculo"} — será tirado do cálculo</Text>
          <Pressable onPress={() => setVs(vs.map((x, j) => (j === i ? { ...x, removido: false } : x)))} style={s.link} accessibilityRole="button" testID={`ficha-editor-${i}-voltar`}>
            <Text style={s.linkT}>Desfazer</Text>
          </Pressable>
        </View>
      ) : (
        <View key={i} style={s.item} testID={`ficha-editor-${i}`}>
          <View style={s.head}>
            <Text style={s.tag}>{i + 1}. {v.id === null || v.manual ? "Incluído à mão" : v.origem === "editado" ? "Corrigido" : "Lido do CNIS"}</Text>
            <Pressable onPress={() => setVs(vs.map((x, j) => (j === i ? { ...x, removido: true } : x)))} style={s.icon} accessibilityLabel="Tirar vínculo" accessibilityRole="button" testID={`ficha-editor-${i}-tirar`}>
              <MaterialCommunityIcons name="trash-can-outline" size={24} color={colors.error} />
            </Pressable>
          </View>
          <TextInput value={v.empregador} onChangeText={(x) => mudar(i, "empregador", x)} style={s.input} placeholder="Empregador" placeholderTextColor={colors.muted} testID={`ficha-editor-${i}-empregador`} />
          <View style={s.datas}>
            <TextInput value={v.inicio} onChangeText={(x) => mudar(i, "inicio", x)} style={[s.input, s.col]} placeholder="Entrada dd/mm/aaaa" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={10} testID={`ficha-editor-${i}-inicio`} />
            <TextInput value={v.fim} onChangeText={(x) => mudar(i, "fim", x)} style={[s.input, s.col]} placeholder="Saída (em aberto)" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={10} testID={`ficha-editor-${i}-fim`} />
          </View>
        </View>
      ))}
      <Pressable onPress={() => setVs([...vs, { id: null, empregador: "", inicio: "", fim: "", removido: false, origem: "manual" }])} style={s.btnO} accessibilityRole="button" testID="ficha-editor-incluir">
        <Text style={s.btnOT}>+ Incluir vínculo</Text>
      </Pressable>
      {err ? <Text style={[s.small, { color: colors.error }]} testID="ficha-editor-erro">{err}</Text> : null}
      <Pressable onPress={() => enviar(vs)} disabled={busy} style={s.btn} accessibilityRole="button" testID="ficha-editor-salvar">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar e recalcular</Text>}
      </Pressable>
      <View style={s.rod}>
        <Pressable onPress={() => enviar([])} disabled={busy} style={s.link} accessibilityRole="button" testID="ficha-editor-automatico">
          <Text style={s.linkT}>Voltar à leitura automática</Text>
        </Pressable>
        <Pressable onPress={onFechar} style={s.link} accessibilityRole="button" testID="ficha-editor-fechar"><Text style={s.linkT}>Cancelar</Text></Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 15, lineHeight: 21, color: colors.muted },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.xs, flexDirection: "column" },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  tag: { fontSize: 14, fontWeight: "800", color: colors.brandPrimary },
  icon: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: 16, color: colors.onSurface, backgroundColor: colors.surface },
  datas: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  col: { flexGrow: 1, flexBasis: 140, minWidth: 0 },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: 15, fontWeight: "800", color: colors.brandPrimary },
  rod: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", gap: spacing.sm },
  link: { minHeight: 48, justifyContent: "center", paddingHorizontal: spacing.xs },
  linkT: { fontSize: 15, fontWeight: "800", color: colors.brandPrimary, textDecorationLine: "underline" },
});
