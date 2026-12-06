import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

type V = { empregador: string; inicio: string; fim: string; ultima: string; fonte: string };
const FONTE: Record<string, string> = { cnis: "CNIS", ctps: "Só na carteira", manual: "Incluído por você" };
const br = (iso?: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
const iso = (b: string) => { const m = b.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : null; };
const mask = (v: string) => v.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2})\/(\d{2})(\d)/, "$1/$2/$3");

/** Todos os vínculos lidos do CNIS e da carteira, para conferir, corrigir, incluir ou tirar antes de simular. */
export function ListaVinculos({ inicial, onTempo, testID }: { inicial: any[]; onTempo: (t: { tc: number; tc_ec: number }) => void; testID: string }) {
  const [vs, setVs] = useState<V[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  useEffect(() => { setVs((inicial || []).map((v) => ({ empregador: v.empregador, inicio: br(v.inicio), fim: br(v.fim), ultima: br(v.ultima), fonte: v.fonte || "cnis" }))); }, [inicial]);
  const mudar = (i: number, k: keyof V, x: string) => { setOk(""); setVs(vs.map((v, j) => (j === i ? { ...v, [k]: k === "empregador" ? x : mask(x) } : v))); };
  const usar = async () => {
    setErr(""); setOk("");
    const lista = [];
    for (const v of vs) {
      if (!v.empregador.trim() || !iso(v.inicio) || (v.fim && !iso(v.fim))) { setErr(`Confira as datas de ${v.empregador || "um vínculo"} (dd/mm/aaaa).`); return; }
      lista.push({ empregador: v.empregador.trim(), inicio: iso(v.inicio), fim: v.fim ? iso(v.fim) : null, ultima: v.ultima ? iso(v.ultima) : null, fonte: v.fonte });
    }
    setBusy(true);
    try { const t = await api<any>("/simulacao/consumidor/tempo", { method: "POST", body: JSON.stringify({ vinculos: lista }) }); onTempo(t); setOk(`Tempo atualizado: ${Math.floor(t.tc / 12)} anos e ${t.tc % 12} meses.`); }
    catch (e: any) { setErr(msgErro(e, "Não foi possível recalcular agora.")); }
    finally { setBusy(false); }
  };
  return (
    <View style={{ gap: spacing.sm }} testID={testID}>
      <Text style={s.t}>Seus vínculos ({vs.length})</Text>
      <Text style={s.small}>Confira todos antes de simular. Corrija uma data, inclua um vínculo que faltou ou tire um que não é seu. Saída vazia = ainda aberto (conta até a última contribuição).</Text>
      {vs.map((v, i) => (
        <View key={i} style={s.item} testID={`${testID}-${i}`}>
          <View style={s.row}>
            <TextInput testID={`${testID}-${i}-empregador`} value={v.empregador} onChangeText={(x) => mudar(i, "empregador", x)} style={[s.input, { flex: 1, minWidth: 0 }]} placeholder="Empregador" placeholderTextColor={colors.muted} />
            <Pressable testID={`${testID}-${i}-remover`} onPress={() => setVs(vs.filter((_, j) => j !== i))} style={s.icon} accessibilityLabel="Remover vínculo" accessibilityRole="button">
              <MaterialCommunityIcons name="trash-can-outline" size={24} color={colors.error} />
            </Pressable>
          </View>
          <View style={s.row}>
            <TextInput testID={`${testID}-${i}-inicio`} value={v.inicio} onChangeText={(x) => mudar(i, "inicio", x)} style={[s.input, { flex: 1, minWidth: 0 }]} placeholder="Entrada" placeholderTextColor={colors.muted} keyboardType="number-pad" />
            <TextInput testID={`${testID}-${i}-fim`} value={v.fim} onChangeText={(x) => mudar(i, "fim", x)} style={[s.input, { flex: 1, minWidth: 0 }]} placeholder="Saída" placeholderTextColor={colors.muted} keyboardType="number-pad" />
          </View>
          <Text style={s.tag}>{FONTE[v.fonte] || v.fonte}{!v.fim && v.ultima ? ` · conta até ${v.ultima.slice(3)}` : ""}</Text>
        </View>
      ))}
      <Pressable testID={`${testID}-incluir`} onPress={() => setVs([...vs, { empregador: "", inicio: "", fim: "", ultima: "", fonte: "manual" }])} style={s.btnO} accessibilityRole="button">
        <Text style={s.btnOT}>+ Incluir vínculo</Text>
      </Pressable>
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {ok ? <Text style={[s.small, { color: colors.success }]} testID={`${testID}-ok`}>{ok}</Text> : null}
      <Pressable testID={`${testID}-usar`} onPress={usar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Usar estes vínculos na simulação</Text>}
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.xs },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: 15, color: colors.onSurface },
  icon: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  tag: { fontSize: 13, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
});
