import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
/** "1.234,56", "1234,56", "99.90" e "1234.5" viram número; ponto só é decimal quando não há vírgula e vem com 1 ou 2 dígitos no fim. */
const num = (t: string) => {
  const c = t.trim();
  const n = c.includes(",") ? c.replace(/\./g, "").replace(",", ".") : /\.\d{1,2}$/.test(c) ? c.replace(/\.(?=.*\.)/g, "") : c.replace(/\./g, "");
  const v = parseFloat(n); return isFinite(v) && v > 0 ? v : null;
};
const txt = (v?: number | null) => (v ? v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "");

/** Meta mensal por categoria: mostra o quanto do limite o mês já usou e deixa o dono ajustar. */
export function MetasGastos({ cats, metas, mesAtual, pode, passado, onSalvo }: { cats: [string, string, string][]; metas: any; mesAtual: any; pode: boolean; passado: boolean; onSalvo: (m: any) => void }) {
  const [edit, setEdit] = useState(false);
  const [f, setF] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  useEffect(() => { setF(Object.fromEntries(cats.map(([k]) => [k, txt(metas?.[k])]))); }, [metas, cats]);
  const salvar = async () => {
    setBusy(true); setMsg("");
    try {
      const r = await api<any>("/office/gastos/metas", { method: "PUT", body: JSON.stringify(Object.fromEntries(cats.map(([k]) => [k, num(f[k] || "")]))) });
      onSalvo(r.metas); setEdit(false);
      setMsg(cats.some(([k]) => r.metas?.[k]) ? "Metas salvas. Passou do limite, você recebe um aviso." : "Metas removidas. Nenhuma categoria tem limite agora.");
    } catch (e) { setMsg(msgErro(e)); } finally { setBusy(false); }
  };
  const algum = cats.some(([k]) => metas?.[k]);
  return (
    <View style={s.card} testID="metas-gastos">
      <View style={s.topo}>
        <Text style={s.h}>{passado ? "Metas (dezembro)" : "Metas do mês"}</Text>
        {pode ? <Pressable testID="metas-editar" onPress={() => { setEdit(!edit); setMsg(""); }} style={s.link} accessibilityRole="button">
          <Text style={s.linkT}>{edit ? "Cancelar" : algum ? "Ajustar" : "Definir metas"}</Text>
        </Pressable> : null}
      </View>
      {edit ? (<>
        {cats.map(([k, nome]) => (
          <View key={k} style={s.campo}>
            <Text style={[s.t, { flex: 1 }]}>{nome}</Text>
            <TextInput testID={`meta-${k}`} value={f[k] || ""} onChangeText={(t) => setF({ ...f, [k]: t.replace(/[^\d.,]/g, "") })} placeholder="Sem limite"
              placeholderTextColor={colors.muted} keyboardType="decimal-pad" style={s.inp} />
          </View>
        ))}
        <Text style={s.p}>Valor por mês em reais. Deixe vazio para não ter limite.</Text>
        <Pressable testID="metas-salvar" onPress={salvar} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrand} /> : <Text style={s.btnT}>Salvar metas</Text>}
        </Pressable>
      </>) : algum ? cats.filter(([k]) => metas?.[k]).map(([k, nome, cor]) => {
        const usado = mesAtual?.[k] || 0; const lim = metas[k]; const pct = usado / lim; const passou = usado > lim;
        return (
          <View key={k} style={s.item} testID={`meta-uso-${k}`}>
            <View style={s.topo}><Text style={s.t}>{nome}</Text><Text style={[s.t, passou && { color: colors.error }]}>{brl(usado)} de {brl(lim)}</Text></View>
            <View style={s.trilho}><View style={{ width: `${Math.min(100, pct * 100)}%`, height: "100%", backgroundColor: passou ? colors.error : pct >= 0.8 ? colors.warning : cor, borderRadius: 4 }} /></View>
            {passou ? <Text style={[s.p, { color: colors.error }]} testID={`meta-passou-${k}`}>Passou {brl(usado - lim)} do previsto.</Text> : null}
          </View>
        );
      }) : <Text style={s.p}>{pode ? "Defina um limite mensal por categoria e eu aviso você quando o mês passar do previsto." : "O dono do escritório ainda não definiu limites mensais."}</Text>}
      {msg ? <Text style={s.p} testID="metas-msg">{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  topo: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  link: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.xs },
  linkT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  campo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52 },
  inp: { width: 130, minHeight: 44, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface, textAlign: "right" },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.xs },
  btnT: { color: colors.onBrand, fontWeight: "800" },
  item: { gap: 4, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  trilho: { height: 8, borderRadius: 4, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
});
