import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { FuncoesPersonalizadas } from "@/src/components/office/FuncoesPersonalizadas";

const ROTULO: Record<string, string> = { advogado: "Advogado", apoio: "Apoio", compliance: "Compliance", contabil: "Contábil" };
const SO_SEM_APOIO = ["financeiro", "fiscal", "relatorios", "folha", "fornecedores"];  // o perfil Apoio nunca acessa estes

/** Dono: para cada função da equipe, marca os serviços que ela pode usar (sem marcação, vale o perfil pronto). */
export function FuncoesServicos() {
  const [d, setD] = useState<any>(null);
  const [aberta, setAberta] = useState<string | null>(null);
  const [rasc, setRasc] = useState<string[]>([]);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { api<any>("/office/funcoes").then(setD).catch((e) => setD({ erro: msgErro(e) })); }, []);
  useEffect(() => { load(); }, [load]);
  const abrir = (r: string) => { setMsg(null); if (aberta === r) return setAberta(null); setAberta(r); setRasc(d.funcoes[r] ?? d.areas.map((a: any) => a.id).filter((id: string) => r !== "apoio" || !SO_SEM_APOIO.includes(id))); };
  const salvar = async (r: string, areas: string[] | null) => {
    setBusy(true); setMsg(null);
    try { await api(`/office/funcoes/${r}`, { method: "PUT", body: JSON.stringify({ areas }) }); setMsg({ ok: true, t: areas ? `Serviços de ${ROTULO[r]} salvos.` : `${ROTULO[r]} voltou ao perfil pronto.` }); setAberta(null); load(); }
    catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={s.err}>{d.erro}</Text>;
  return (<>
    <View style={s.card} testID="funcoes-servicos">
      <Text style={s.h}>Serviços por função</Text>
      <Text style={s.p}>Escolha o que cada função da equipe pode usar. Clientes e casos ficam sempre abertos.</Text>
      {Object.keys(d.funcoes).map((r) => {
        const lib = d.funcoes[r];
        return (
          <View key={r} style={s.item}>
            <Pressable testID={`funcao-${r}`} onPress={() => abrir(r)} style={s.lin} accessibilityRole="button">
              <View style={{ flex: 1 }}>
                <Text style={s.t}>{ROTULO[r] || r}</Text>
                <Text style={s.p}>{lib ? `${lib.length} de ${r === "apoio" ? d.areas.length - SO_SEM_APOIO.length : d.areas.length} serviços liberados` : "Perfil pronto (sem ajuste)"}</Text>
              </View>
              <Text style={s.link}>{aberta === r ? "Fechar" : "Ajustar"}</Text>
            </Pressable>
            {aberta === r ? (<>
              <View style={s.row}>
                {d.areas.filter((a: any) => r !== "apoio" || !SO_SEM_APOIO.includes(a.id)).map((a: any) => { const on = rasc.includes(a.id); return (
                  <Pressable key={a.id} testID={`funcao-${r}-${a.id}`} onPress={() => setRasc(on ? rasc.filter((x) => x !== a.id) : [...rasc, a.id])}
                    style={[s.chip, on && s.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
                    <Text style={[s.chipT, on && s.chipTOn]}>{on ? "✓ " : ""}{a.nome}</Text>
                  </Pressable>); })}
              </View>
              <Pressable testID={`funcao-${r}-salvar`} disabled={busy} onPress={() => salvar(r, rasc)} style={s.bt} accessibilityRole="button"><Text style={s.btT}>{busy ? "Salvando…" : "Salvar"}</Text></Pressable>
              {lib ? <Pressable testID={`funcao-${r}-padrao`} disabled={busy} onPress={() => salvar(r, null)} style={s.lin} accessibilityRole="button"><Text style={s.link}>Voltar ao perfil pronto</Text></Pressable> : null}
            </>) : null}
          </View>
        );
      })}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="funcoes-msg">{msg.t}</Text> : null}
    </View>
    <FuncoesPersonalizadas areas={d.areas} lista={d.personalizadas || []} onMudou={load} />
  </>);
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { gap: spacing.sm, paddingTop: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontWeight: "700" },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  link: { color: colors.brandPrimary, fontWeight: "800" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  chipTOn: { color: colors.onBrandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
});
