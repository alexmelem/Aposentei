import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Regras do regime próprio de cada estado/município: a equipe cadastra se o ente adotou a reforma, e a comparação passa a usar isso. */
export function EntesRppsCard() {
  const [lista, setLista] = useState<any[]>([]);
  const [f, setF] = useState({ tipo: "estado", nome: "", reforma: "sim", lei: "", obs: "" });
  const [msg, setMsg] = useState("");
  const [filtro, setFiltro] = useState("");
  const load = useCallback(() => api<any[]>("/admin/entes-rpps").then(setLista).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const salvar = async () => {
    try { await api("/admin/entes-rpps", { method: "POST", body: JSON.stringify(f) }); setMsg("Salvo."); setF({ ...f, nome: "", lei: "", obs: "" }); load(); }
    catch (e: any) { setMsg(e?.message || "Confira os dados."); }
  };
  const Opc = ({ k, v, t }: { k: "tipo" | "reforma"; v: string; t: string }) => (
    <Pressable onPress={() => setF({ ...f, [k]: v })} style={[s.opc, (f as any)[k] === v && s.on]} testID={`entes-${k}-${v}`} accessibilityRole="button">
      <Text style={[s.opcT, (f as any)[k] === v && { color: colors.onBrandPrimary }]}>{t}</Text>
    </Pressable>
  );
  return (
    <View style={s.card} testID="entes-rpps-card">
      <Text style={s.h}>Regras dos regimes próprios (estados e municípios)</Text>
      <Text style={s.small}>Cadastre se o ente adotou a reforma de 2019. Na comparação de regimes, o cadastro vale no lugar da resposta do cliente.</Text>
      <View style={s.linha}><Opc k="tipo" v="estado" t="Estado" /><Opc k="tipo" v="municipio" t="Município" /></View>
      <TextInput value={f.nome} onChangeText={(v) => setF({ ...f, nome: v })} placeholder={f.tipo === "estado" ? "UF (ex.: PA)" : "Município (ex.: Belém)"} style={s.input} placeholderTextColor={colors.muted} testID="entes-nome" />
      <View style={s.linha}><Opc k="reforma" v="sim" t="Adotou a reforma" /><Opc k="reforma" v="nao" t="Regras antigas" /></View>
      <TextInput value={f.lei} onChangeText={(v) => setF({ ...f, lei: v })} placeholder="Norma local (ex.: EC estadual 77/2019)" style={s.input} placeholderTextColor={colors.muted} testID="entes-lei" />
      <TextInput value={f.obs} onChangeText={(v) => setF({ ...f, obs: v })} placeholder="Observação (idades diferentes, transições...)" style={s.input} placeholderTextColor={colors.muted} testID="entes-obs" />
      <Pressable onPress={salvar} style={[s.opc, s.on, { minHeight: 48 }]} testID="entes-salvar" accessibilityRole="button"><Text style={[s.opcT, { color: colors.onBrandPrimary }]}>Salvar regra do ente</Text></Pressable>
      {msg ? <Text style={s.small}>{msg}</Text> : null}
      <TextInput value={filtro} onChangeText={setFiltro} placeholder={`Filtrar os ${lista.length} cadastrados (ex.: PA, Belém)`} style={s.input} placeholderTextColor={colors.muted} testID="entes-filtro" />
      {lista.filter((x) => !filtro || x.nome.toLowerCase().includes(filtro.toLowerCase())).slice(0, 40).map((x) => (
        <View key={x.chave} style={s.item} testID={`entes-item-${x.chave}`}>
          <Text style={{ flex: 1, color: colors.onSurface }}><Text style={{ fontWeight: "800" }}>{x.tipo === "estado" ? "Estado" : "Município"} {x.nome}</Text> · {x.possui_rpps === false ? "sem RPPS (INSS)" : x.reforma === "sim" ? "adotou a reforma" : x.reforma === "nao" ? "regras antigas" : "RPPS: reforma a confirmar"}{x.lei ? ` · ${x.lei}` : ""}{String(x.fonte || "").includes("conferir") ? " · a conferir" : ""}</Text>
          <Pressable onPress={() => api(`/admin/entes-rpps/${encodeURIComponent(x.chave)}`, { method: "DELETE" }).then(load)} style={s.x} testID={`entes-remover-${x.chave}`} accessibilityRole="button" accessibilityLabel="Remover">
            <Text style={{ color: colors.error, fontWeight: "800" }}>Remover</Text>
          </Pressable>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, padding: spacing.md, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  linha: { flexDirection: "row", gap: spacing.sm },
  opc: { flex: 1, minHeight: 44, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  on: { backgroundColor: colors.brandPrimary },
  opcT: { color: colors.brandPrimary, fontWeight: "800" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, color: colors.onSurface, fontSize: fontSize.base },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  x: { minHeight: 44, minWidth: 72, alignItems: "center", justifyContent: "center" },
});
