import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export const ST_FOLHA: Record<string, [string, string]> = {
  nao_iniciada: ["—", "muted"], aberta: ["Aberta", "warning"], conferida: ["Conferida", "brandPrimary"], fechada: ["Fechada", "success"], guias_pagas: ["Guias pagas", "success"],
};
const fmt = (s: string) => `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}`;

/** Folha de pagamento: acompanhamento mês a mês de cada empresa e cadastro de empresas. */
export default function FolhaPainel() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [nova, setNova] = useState(false);
  const [f, setF] = useState({ razao: "", cnpj: "", regime: "geral", rat_pct: "2" });
  const load = useCallback(() => { api<any>("/folha/painel").then(setD).catch((e) => setErr(String(e?.message) === "folha_so_contador_empresa" ? "A folha de pagamento é do espaço do contador ou da empresa." : "Não foi possível carregar.")); }, []);
  useFocusEffect(load);
  const criar = async () => {
    if (f.razao.trim().length < 2) return;
    try {
      await api("/folha/empresas", { method: "POST", body: JSON.stringify({ ...f, rat_pct: Number(f.rat_pct.replace(",", ".")) || 0, cnpj: f.cnpj || null }) });
      setNova(false); setF({ razao: "", cnpj: "", regime: "geral", rat_pct: "2" }); load();
    } catch { setErr("Não foi possível cadastrar a empresa."); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Folha de pagamento" />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        {err ? <Text style={s.err}>{err}</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="folha-vencimentos">
            <Text style={s.h}>Próximos vencimentos (competência {d.vencimentos.competencia.slice(5)}/{d.vencimentos.competencia.slice(0, 4)})</Text>
            <Text style={s.small}>Salários até {fmt(d.vencimentos.salarios)} · DCTFWeb (INSS e IRRF) e FGTS Digital até {fmt(d.vencimentos.inss_irrf_dctfweb)}</Text>
          </View>
          <Text style={s.h}>Empresas</Text>
          {d.empresas.length ? d.empresas.map((e: any) => (
            <Pressable key={e.empresa_id} testID={`folha-emp-${e.empresa_id}`} onPress={() => router.push(`/folha/${e.empresa_id}` as any)} style={s.card} accessibilityRole="button">
              <Text style={s.t}>{e.razao}</Text>
              <Text style={s.small}>{e.funcionarios} funcionário{e.funcionarios === 1 ? "" : "s"} ativo{e.funcionarios === 1 ? "" : "s"}</Text>
              <View style={s.meses}>
                {e.meses.slice().reverse().map((m: any) => {
                  const [t, c] = ST_FOLHA[m.status] || ST_FOLHA.nao_iniciada;
                  return (
                    <View key={m.competencia} style={s.mes}>
                      <Text style={s.mesL}>{m.competencia.slice(5)}/{m.competencia.slice(2, 4)}</Text>
                      <Text style={[s.mesS, { color: (colors as any)[c] }]}>{t}</Text>
                    </View>
                  );
                })}
              </View>
            </Pressable>
          )) : <Text style={s.small}>Nenhuma empresa cadastrada ainda.</Text>}
          {nova ? (
            <View style={s.card} testID="folha-nova-form">
              <Text style={s.lbl}>Razão social</Text>
              <TextInput testID="folha-nova-razao" value={f.razao} onChangeText={(v) => setF({ ...f, razao: v })} style={s.input} />
              <Text style={s.lbl}>CNPJ</Text>
              <TextInput testID="folha-nova-cnpj" value={f.cnpj} onChangeText={(v) => setF({ ...f, cnpj: v })} style={s.input} keyboardType="numeric" />
              <Text style={s.lbl}>Regime</Text>
              <View style={s.row}>
                {[["geral", "Lucro presumido/real"], ["simples", "Simples Nacional"]].map(([k, t]) => (
                  <Pressable key={k} testID={`folha-nova-regime-${k}`} onPress={() => setF({ ...f, regime: k })} style={[s.chip, f.regime === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: f.regime === k }}>
                    <Text style={[s.chipT, f.regime === k && { color: colors.onBrandPrimary }]}>{t}</Text>
                  </Pressable>
                ))}
              </View>
              {f.regime === "geral" ? (<><Text style={s.lbl}>RAT ajustado (%)</Text><TextInput testID="folha-nova-rat" value={f.rat_pct} onChangeText={(v) => setF({ ...f, rat_pct: v })} style={s.input} keyboardType="decimal-pad" /></>) : null}
              <Pressable testID="folha-nova-salvar" onPress={criar} style={s.cta} accessibilityRole="button"><Text style={s.ctaT}>Cadastrar empresa</Text></Pressable>
            </View>
          ) : (
            <Pressable testID="folha-nova" onPress={() => setNova(true)} style={s.ghost} accessibilityRole="button"><Text style={s.ghostT}>+ Cadastrar empresa</Text></Pressable>
          )}
          <Text style={s.small}>O app calcula e emite os documentos; o envio é feito por você no eSocial, na DCTFWeb e no FGTS Digital.</Text>
        </>)}
      </ScrollView>
    </View>
  );
}

export const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 860, alignSelf: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  err: { fontSize: fontSize.base, color: colors.error },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center", backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  meses: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, marginTop: spacing.xs },
  mes: { minWidth: 72, padding: spacing.xs, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, alignItems: "center", backgroundColor: colors.surface },
  mesL: { fontSize: 12, color: colors.muted },
  mesS: { fontSize: 12, fontWeight: "800" },
  cta: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  ghost: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ghostT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },
});
