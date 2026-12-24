import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { BotaoAcao } from "@/src/components/BotaoAcao";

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
  const [bloq, setBloq] = useState(false);
  const { ponto } = useLocalSearchParams<{ ponto?: string }>();
  const soPonto = ponto === "1";  // “Ponto e presença”: abre o ponto da empresa, não a folha
  const ir = (eid: string) => router.push((soPonto ? `/folha/${eid}?ponto=1` : `/folha/${eid}`) as any);
  const load = useCallback(() => {
    api<any>("/folha/painel").then((r) => {
      setD(r);
      if (soPonto && r?.empresas?.length === 1) router.replace(`/folha/${r.empresas[0].empresa_id}?ponto=1` as any);  // uma empresa só: direto ao ponto
    }).catch((e) => { const m = String(e?.message); if (m === "folha_adicional" || m === "folha_exige_assinatura") setBloq(true); else setErr(m === "folha_so_contador_empresa" ? "A folha de pagamento é do espaço do contador ou da empresa." : "Não foi possível carregar."); });
  }, [soPonto, router]);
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
      <ScreenHeader title={soPonto ? "Ponto e presença" : "Folha de pagamento"} />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        {bloq ? (
          <View style={s.card} testID="folha-bloq">
            <Text style={s.t}>Folha de pagamento: incluída em todos os planos</Text>
            <Text style={s.small}>Escolha o Básico, o Intermediário ou o Pró para usar. Cadastre empresas e funcionários sem limite, importe a planilha, emita holerites, guias, férias, 13º e rescisão, os valores para a DCTFWeb e o DARF, os lançamentos contábeis e envie tudo ao cliente por e-mail.</Text>
            {compraNoApp() ? <Pressable testID="folha-bloq-planos" onPress={() => router.push("/planos" as any)} style={s.cta} accessibilityRole="button"><Text style={s.ctaT}>Ver os planos</Text></Pressable> : null}
          </View>
        ) : err ? <Text style={s.err}>{err}</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="folha-vencimentos">
            <Text style={s.h}>Próximos vencimentos (competência {d.vencimentos.competencia.slice(5)}/{d.vencimentos.competencia.slice(0, 4)})</Text>
            <Text style={s.small}>Salários até {fmt(d.vencimentos.salarios)} · DCTFWeb (INSS e IRRF) e FGTS Digital até {fmt(d.vencimentos.inss_irrf_dctfweb)}</Text>
          </View>
          {d.ferias?.length ? (
            <View style={[s.card, { borderColor: colors.warning }]} testID="folha-ferias">
              <Text style={s.t}>Férias perto de vencer o segundo período</Text>
              {d.ferias.map((a: any) => (
                <Pressable key={a.func_id} testID={`folha-ferias-${a.func_id}`} onPress={() => router.push(`/folha/${a.empresa_id}` as any)} accessibilityRole="button">
                  <Text style={[s.small, { color: a.em_dobro ? colors.error : colors.onSurface }]}>• {a.nome} ({a.razao}): conceder até {fmt(a.limite)} · {a.em_dobro ? "prazo vencido, férias em dobro" : `faltam ${a.dias_para_limite} dias`}</Text>
                </Pressable>
              ))}
              <Text style={s.small}>Avisamos também por e-mail. Emitir o recibo de férias do funcionário conta o período como concedido.</Text>
            </View>
          ) : null}
          {d.afastados?.length ? (
            <View style={s.card} testID="folha-afastados">
              <Text style={s.t}>Contratos suspensos por benefício do INSS</Text>
              {d.afastados.map((a: any) => (
                <Pressable key={a.afast_id} testID={`folha-afast-${a.afast_id}`} onPress={() => router.push(`/folha/${a.empresa_id}` as any)} accessibilityRole="button">
                  <Text style={s.small}>• {a.nome} ({a.razao}): {a.tipo_nome} desde {fmt(a.inicio)}{a.fim_efetivo ? ` · termina em ${fmt(a.fim_efetivo)}${a.dias_para_retorno != null && a.dias_para_retorno <= 7 ? ` (volta em ${a.dias_para_retorno} dia${a.dias_para_retorno === 1 ? "" : "s"})` : ""}` : " · sem data de retorno"}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}
          <Text style={s.h}>{soPonto ? "Escolha a empresa para ver o ponto" : "Empresas"}</Text>
          {d.empresas.length ? d.empresas.map((e: any) => (
            <Pressable key={e.empresa_id} testID={`folha-emp-${e.empresa_id}`} onPress={() => ir(e.empresa_id)} style={s.card} accessibilityRole="button">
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
              <BotaoAcao testID="folha-nova-salvar" onPress={criar} icon="account-plus-outline" title="Cadastrar empresa" />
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
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 1800, alignSelf: "center" },
  chk: { width: 24, height: 24, borderRadius: 6, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  chkOn: { backgroundColor: colors.brandPrimary },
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
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginTop: spacing.xs },
  tile: { flexGrow: 1, minWidth: 140, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  tileS: { flexGrow: 1, minWidth: 100, paddingVertical: 4, paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface },
  tileL: { fontSize: 13, color: colors.muted },
  tileV: { fontSize: 18, fontWeight: "800", color: colors.onSurface },
  cta: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  ghost: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ghostT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },
});
