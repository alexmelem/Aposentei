import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";

type Emp = { eid: string; nome: string; cnpj: string; tipo: string; principal?: boolean; notas?: number; faturado?: number };
const TIPO: Record<string, string> = { matriz: "Sede", filial: "Filial", grupo: "Grupo econômico" };
const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return "Não foi possível concluir."; } };

/** Perfil Empresa: o controle é da empresa ativa; troca rápida entre sede, filiais e empresas do grupo, e a visão somada do grupo no mês. */
export function EmpresasGrupo({ onTrocar }: { onTrocar?: () => void }) {
  const [d, setD] = useState<{ ativa: string; empresas: Emp[] } | null>(null);
  const [res, setRes] = useState<{ mes: string; itens: Emp[]; total_notas: number; total_faturado: number } | null>(null);
  const [novo, setNovo] = useState<{ nome: string; cnpj: string; tipo: string } | null>(null);
  const [verGrupo, setVerGrupo] = useState(false);
  const [erro, setErro] = useState("");
  const [conf, setConf] = useState("");  // remover pede um segundo toque
  const [gerando, setGerando] = useState(false);
  const pdf = async () => {  // relatório mensal do grupo: faturamento, contas e notas de todas as empresas
    setGerando(true); setErro("");
    setErro(await abrirRelatorio("/office/empresas/relatorio-link")); setGerando(false);
  };
  const carregar = useCallback(() => {
    api<any>("/office/empresas").then(setD).catch(() => setD(null));
    api<any>("/office/empresas/resumo").then(setRes).catch(() => setRes(null));
  }, []);
  useEffect(() => { carregar(); }, [carregar]);
  if (!d) return null;
  const ativa = d.empresas.find((e) => e.eid === d.ativa) || d.empresas[0];
  const rodar = async (p: Promise<any>, ok?: () => void) => { setErro(""); try { setD(await p); ok?.(); api<any>("/office/empresas/resumo").then(setRes).catch(() => {}); } catch (e) { setErro(erroTxt(e)); } };
  const fmt = (c: string) => (c.length === 14 ? c.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5") : c);
  return (
    <View style={s.card} testID="empresas-grupo">
      <View style={s.topo}>
        <MaterialCommunityIcons name="domain" size={22} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={s.p}>Empresa ativa</Text>
          <Text style={s.h} numberOfLines={1} testID="empresa-ativa">{ativa.nome}{ativa.cnpj ? ` · ${fmt(ativa.cnpj)}` : ""}</Text>
        </View>
        <Text style={s.tag}>{TIPO[ativa.tipo] || "Sede"}</Text>
      </View>
      {d.empresas.length > 1 ? (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
          {d.empresas.map((e) => { const on = e.eid === ativa.eid; return (
            <Pressable key={e.eid} onPress={() => !on && rodar(api("/office/empresas/ativa", { method: "PUT", body: JSON.stringify({ eid: e.eid }) }), onTrocar)} style={[s.chip, on && s.chipOn]}
              testID={`empresa-chip-${e.eid}`} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}>
              <Text style={[s.chipT, on && { color: colors.onBrandPrimary }]} numberOfLines={1}>{e.nome}</Text>
            </Pressable>); })}
        </ScrollView>
      ) : <Text style={s.p}>Tem filiais ou outras empresas no mesmo grupo? Inclua para trocar entre elas e ver os números somados.</Text>}
      <View style={s.btns}>
        <Pressable onPress={() => setNovo(novo ? null : { nome: "", cnpj: "", tipo: "filial" })} style={s.bt} testID="empresa-incluir" accessibilityRole="button"><Text style={s.btT}>{novo ? "Fechar" : "+ Incluir filial ou empresa do grupo"}</Text></Pressable>
        {d.empresas.length > 1 ? <Pressable onPress={() => setVerGrupo(!verGrupo)} style={s.bt} testID="empresa-visao-grupo" accessibilityRole="button"><Text style={s.btT}>{verGrupo ? "Ocultar visão do grupo" : "Visão somada do grupo"}</Text></Pressable> : null}
      </View>
      {novo ? (
        <View style={{ gap: spacing.xs }} testID="empresa-form">
          <View style={s.btns}>{["filial", "grupo"].map((t) => (
            <Pressable key={t} onPress={() => setNovo({ ...novo, tipo: t })} style={[s.chip, novo.tipo === t && s.chipOn]} testID={`empresa-tipo-${t}`}><Text style={[s.chipT, novo.tipo === t && { color: colors.onBrandPrimary }]}>{TIPO[t]}</Text></Pressable>))}
          </View>
          <TextInput value={novo.nome} onChangeText={(t) => setNovo({ ...novo, nome: t })} placeholder="Nome da empresa" placeholderTextColor={colors.muted} style={s.in} testID="empresa-nome" />
          <TextInput value={novo.cnpj} onChangeText={(t) => setNovo({ ...novo, cnpj: t.replace(/\D/g, "").slice(0, 14) })} keyboardType="number-pad" placeholder="CNPJ (só números)" placeholderTextColor={colors.muted} style={s.in} testID="empresa-cnpj" />
          <Pressable disabled={novo.nome.trim().length < 2} onPress={() => rodar(api("/office/empresas", { method: "POST", body: JSON.stringify(novo) }), () => setNovo(null))} style={[s.prim, novo.nome.trim().length < 2 && { opacity: 0.5 }]} testID="empresa-salvar" accessibilityRole="button">
            <Text style={s.primT}>Salvar</Text>
          </Pressable>
        </View>
      ) : null}
      {verGrupo ? (!res ? <ActivityIndicator color={colors.brandPrimary} /> : (
        <View style={s.tab} testID="empresa-grupo-resumo">
          <View style={[s.lin, { backgroundColor: colors.surfaceSecondary }]}><Text style={[s.sub, { flex: 1 }]}>Empresa ({res.mes})</Text><Text style={s.sub}>Notas</Text><Text style={[s.sub, s.v]}>Faturado</Text><View style={s.rm} /></View>
          {res.itens.map((e) => (
            <View key={e.eid} style={s.lin} testID={`empresa-res-${e.eid}`}>
              <Text style={[s.p, { flex: 1, color: colors.onSurface }]} numberOfLines={1}>{e.nome} · {TIPO[e.tipo]}</Text>
              <Text style={s.p}>{e.notas}</Text><Text style={[s.p, s.v]}>{brl(e.faturado || 0)}</Text>
              {!e.principal ? <Pressable onPress={() => { if (conf === e.eid) { setConf(""); rodar(api(`/office/empresas/${e.eid}`, { method: "DELETE" }), onTrocar); } else setConf(e.eid); }} style={s.rm} testID={`empresa-remover-${e.eid}`} accessibilityLabel={`Remover ${e.nome}`}>
                {conf === e.eid ? <Text style={[s.sub, { color: colors.error, fontSize: 11 }]}>Sim?</Text> : <MaterialCommunityIcons name="trash-can-outline" size={18} color={colors.error} />}</Pressable> : <View style={s.rm} />}
            </View>
          ))}
          <View style={[s.lin, { backgroundColor: colors.surfaceSecondary }]}><Text style={[s.sub, { flex: 1 }]}>Total do grupo</Text><Text style={s.sub}>{res.total_notas}</Text><Text style={[s.sub, s.v]}>{brl(res.total_faturado)}</Text><View style={s.rm} /></View>
          <Pressable onPress={pdf} disabled={gerando} style={[s.prim, { margin: spacing.sm }]} testID="empresa-grupo-pdf" accessibilityRole="button">
            {gerando ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.primT}>📄 Relatório mensal do grupo (PDF)</Text>}
          </Pressable>
        </View>
      )) : null}
      {erro ? <Text style={[s.p, { color: colors.error }]} testID="empresa-erro">{erro}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { maxWidth: "100%", width: "100%", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 13, color: colors.muted, lineHeight: 18 },
  sub: { fontSize: 13, fontWeight: "800", color: colors.onSurface },
  tag: { fontSize: 12, fontWeight: "800", color: colors.brandPrimary },
  chip: { minHeight: 44, maxWidth: 220, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  btns: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  bt: { minHeight: 44, justifyContent: "center" },
  btT: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  in: { minHeight: 44, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface },
  prim: { minHeight: 44, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  primT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  tab: { borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, overflow: "hidden", backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, paddingHorizontal: spacing.sm },
  v: { minWidth: 96, textAlign: "right", fontVariant: ["tabular-nums"] },
  rm: { width: 44, minHeight: 44, marginLeft: spacing.sm, alignItems: "center", justifyContent: "center" },
});
