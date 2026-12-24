import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { CATALOGO_SERVICOS_APOSENTEI } from "@/src/screens/AposenteiTelaServicosTrilha";
import { ATALHOS } from "@/src/catalogoUnificado";

const NOMES: Record<string, string> = Object.fromEntries([...ATALHOS, ...CATALOGO_SERVICOS_APOSENTEI].map((x) => [x.slug, x.nome]));
const brl = (v?: number | null) => (v ? `R$ ${v.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}` : "");
const norm = (t?: string) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const FILTROS = ["Todos", "Com pendência", "Sem pendência"] as const;

/** Painel do escritório: todos os clientes com a melhor regra, a data prevista e o que falta em cada caso. */
export function PainelClientes({ wide, onAbrirCliente, onNovoCaso }: { wide: boolean; onAbrirCliente: (id: string) => void; onNovoCaso: (c: { client_id: string; nome: string }) => void }) {
  const [d, setD] = useState<any>(null);
  const [q, setQ] = useState("");
  const [filtro, setFiltro] = useState<(typeof FILTROS)[number]>("Todos");
  const load = useCallback(() => { api<any>("/office/painel-clientes").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return <Text style={s.erro}>Não foi possível carregar o painel dos clientes. Tente de novo.</Text>;
  const lista = (d.clientes as any[]).filter((c) => !q || norm(c.nome).includes(norm(q)))
    .filter((c) => filtro === "Todos" || (filtro === "Com pendência" ? c.pendencias > 0 : c.pendencias === 0));
  return (
    <View style={{ gap: spacing.sm }} testID="painel-clientes">
      <Text style={s.h}>Painel dos clientes</Text>
      <Text style={s.p}>Melhor regra, data prevista e o que falta em cada caso.</Text>
      {d.clientes.length ? (<>
        <View style={s.busca}>
          <MaterialCommunityIcons name="magnify" size={22} color={colors.muted} />
          <TextInput testID="painel-clientes-busca" value={q} onChangeText={setQ} placeholder="Buscar cliente" placeholderTextColor={colors.muted} style={s.buscaIn} />
        </View>
        <View style={s.chips}>
          {FILTROS.map((f, i) => (
            <Pressable key={f} testID={`painel-filtro-${i}`} onPress={() => setFiltro(f)} style={[s.chip, filtro === f && s.chipOn]} accessibilityRole="button" accessibilityState={{ selected: filtro === f }}>
              <Text style={[s.chipT, filtro === f && { color: colors.onBrandPrimary }]}>{f}</Text>
            </Pressable>
          ))}
        </View>
      </>) : <Text style={s.p}>Cadastre clientes para acompanhar aqui a melhor regra e as pendências de cada um.</Text>}
      <View style={[s.grade, wide && { flexDirection: "row", flexWrap: "wrap" }]}>
        {lista.map((c) => (
          <View key={c.client_id} style={[s.card, wide && { flexBasis: 420, flexGrow: 1, maxWidth: "100%" }]} testID={`painel-cliente-${c.client_id}`}>
            <Pressable onPress={() => onAbrirCliente(c.client_id)} style={s.topo} accessibilityRole="button" testID={`painel-cliente-${c.client_id}-abrir`}>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={s.nome} numberOfLines={2}>{c.nome}</Text>
                <Text style={s.p} numberOfLines={1}>{c.casos.length} caso(s){c.contato ? ` · ${c.contato}` : ""}</Text>
              </View>
              <View style={[s.pill, { backgroundColor: c.pendencias ? colors.brandTertiary : colors.success }]}>
                <Text style={[s.pillT, { color: c.pendencias ? colors.onBrandTertiary : colors.onSuccess }]}>{c.pendencias ? `${c.pendencias} pendência(s)` : "Em dia"}</Text>
              </View>
            </Pressable>
            {c.casos.map((x: any) => (
              <View key={x.case_id} style={s.caso} testID={`painel-caso-${x.case_id}`}>
                <View style={s.row}><MaterialCommunityIcons name="folder-outline" size={18} color={colors.brandPrimary} /><Text style={s.casoT} numberOfLines={2}>{x.titulo}</Text></View>
                {x.melhor ? (
                  <View style={s.melhor} testID={`painel-caso-${x.case_id}-melhor`}>
                    {x.melhor.regra ? <Text style={s.regra}>{x.melhor.regra}{x.melhor.escolhida ? " (escolhida)" : ""}</Text> : null}
                    <Text style={s.data}>Data prevista: {x.melhor.data}{x.melhor.valor ? ` · cerca de ${brl(x.melhor.valor)}` : ""}</Text>
                    {x.melhor.cenario ? <Text style={s.p}>Cenário: {x.melhor.cenario}</Text> : null}
                  </View>
                ) : null}
                {x.falta.map((f: string, i: number) => (
                  <View key={i} style={s.row}><MaterialCommunityIcons name="alert-circle-outline" size={18} color={colors.warning} /><Text style={s.falta}>{f}</Text></View>
                ))}
                {x.servicos.map((t: any) => (
                  <View key={t.codigo} style={s.row}><MaterialCommunityIcons name="progress-clock" size={18} color={colors.brandPrimary} />
                    <Text style={s.falta}>Concluir {NOMES[t.codigo] || t.codigo} (etapa {t.etapa})</Text></View>
                ))}
                {!x.melhor && !x.falta.length && !x.servicos.length ? <Text style={s.p}>Sem pendências neste caso.</Text> : null}
              </View>
            ))}
            {!c.casos.length ? (
              <View style={s.row}><MaterialCommunityIcons name="alert-circle-outline" size={18} color={colors.warning} />
                <Text style={[s.falta, { flex: 1 }]}>Sem caso aberto.</Text>
                <Pressable onPress={() => onNovoCaso(c)} style={s.btn} accessibilityRole="button" testID={`painel-cliente-${c.client_id}-novo-caso`}><Text style={s.btnT}>Abrir caso</Text></Pressable>
              </View>
            ) : null}
            {c.documentos_faltando.length ? (
              <View style={s.row}><MaterialCommunityIcons name="file-alert-outline" size={18} color={colors.warning} />
                <Text style={s.falta}>Documentos faltando: {c.documentos_faltando.join(", ")}</Text></View>
            ) : null}
          </View>
        ))}
        {d.clientes.length && !lista.length ? <Text style={s.p}>Nenhum cliente encontrado.</Text> : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  erro: { fontSize: fontSize.sm, color: colors.error },
  busca: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  buscaIn: { flex: 1, minHeight: 44, fontSize: fontSize.base, color: colors.onSurface },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  grade: { gap: spacing.sm },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  nome: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  pill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12 },
  pillT: { fontSize: 14, fontWeight: "800" },
  caso: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  casoT: { flex: 1, fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  melhor: { padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandTertiary, gap: 2 },
  regra: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandTertiary },
  data: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandTertiary },
  falta: { flexShrink: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  btn: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
});
