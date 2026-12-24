import { useCallback, useEffect, useState, type ReactNode } from "react";
import { PedidoDocs } from "./crm/PedidoDocs";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, getToken } from "@/src/utils/api";
import { FuncaoCard } from "@/src/components/funcoes/FuncaoCard";
import { FichaCliente } from "@/src/components/office/FichaCliente";
import { AcoesCliente, LixeiraClientes } from "@/src/components/office/AcoesCliente";
import { ServicosDoCliente } from "@/src/components/office/ServicosDoCliente";

const iniciais = (n: string) => n.trim().split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase() || "?";

/** Aba Clientes (perfis profissionais): cada cliente em um cartão com contato rápido e a ficha com etapas e serviços feitos. */
export function ClientesServicos({ abrirId, clients, onCadastrar, onAbrirCaso, podeApagar, onMudou, onSelecionar, casosDoCliente }: { abrirId?: string | null; clients: any[]; onCadastrar: () => void; onAbrirCaso: (c: any) => void; podeApagar: boolean; onMudou: (msg: string) => void; onSelecionar?: (id: string | null) => void; casosDoCliente?: (id: string, resultados: (caseId: string) => ReactNode) => ReactNode }) {
  const [d, setD] = useState<any>(null);
  const [tok, setTok] = useState("");
  const [q, setQ] = useState("");
  const [aberto, setAberto] = useState<string | null>(abrirId || null);
  const load = useCallback(() => {
    getToken().then((t) => setTok(t || ""));
    api<any>("/espaco/funcoes").then(setD).catch(() => setD(false));  // usa o espaço atual (sem cabeçalho extra)
  }, []);
  useEffect(() => { load(); }, [load]);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return <Text style={s.p}>Não foi possível carregar os clientes. Tente de novo.</Text>;
  const casos: any[] = d.casos || [];
  const norm = (t?: string) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const info = (c: any) => {
    const cs = casos.filter((x) => x.client_id === c.client_id);
    const fs = cs.flatMap((x) => x.funcoes || []);
    return { cs, fs };
  };
  const lista = clients.filter((c) => !q || norm(c.name).includes(norm(q)) || norm(c.contact).includes(norm(q))).sort((a, b) => Number(b.client_id === abrirId) - Number(a.client_id === abrirId));  // vindo do painel: a ficha do cliente abre no topo
  return (
    <View style={{ gap: spacing.md }} testID="office-clientes-servicos">
      <View style={s.topo}>
        <View style={{ flex: 1 }}><Text style={s.h1}>Clientes</Text><Text style={s.p}>{clients.length} cadastrado(s)</Text></View>
        <Pressable testID="clientes-novo" onPress={onCadastrar} style={s.novo} accessibilityRole="button"><MaterialCommunityIcons name="account-plus-outline" size={20} color={colors.onBrandPrimary} /><Text style={s.novoT}>Novo</Text></Pressable>
      </View>
      {clients.length ? (<>
        <View style={s.busca}>
          <MaterialCommunityIcons name="magnify" size={22} color={colors.muted} />
          <TextInput testID="clientes-busca" value={q} onChangeText={setQ} placeholder="Buscar por nome ou contato" placeholderTextColor={colors.muted} style={s.buscaIn} />
        </View>
      </>) : null}
      {lista.map((c) => {
        const { cs, fs } = info(c);
        const on = aberto === c.client_id;
        const fone = String(c.contact || "").replace(/\D/g, "");
        const temFone = fone.length >= 10 && fone.length <= 13;
        return (
          <View key={c.client_id} style={[s.cli, on && { borderColor: colors.brandPrimary }]} testID={`clientes-${c.client_id}`}>
            <View style={s.row}>
              <Pressable testID={`clientes-${c.client_id}-abrir`} onPress={() => { setAberto(on ? null : c.client_id); onSelecionar?.(on ? null : c.client_id); }} style={s.rowMain} accessibilityRole="button" accessibilityState={{ expanded: on }}>
                <View style={s.av}><Text style={s.avT}>{iniciais(c.name)}</Text></View>
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text style={s.t} numberOfLines={2}>{c.name}</Text>
                  <Text style={s.p} numberOfLines={1}>{c.contact || "sem contato"}</Text>
                  <View style={[s.pill, { backgroundColor: cs.length ? colors.brandTertiary : colors.surfaceTertiary }]}>
                    <Text style={[s.pillT, { color: cs.length ? colors.onBrandTertiary : colors.muted }]}>{fs.length ? `${fs.length} serviço(s) com resultado` : "Nenhum serviço feito ainda"}</Text>
                  </View>
                </View>
              </Pressable>
              {temFone ? (
                <View style={{ gap: spacing.xs }}>
                  <Pressable testID={`clientes-${c.client_id}-whats`} onPress={() => Linking.openURL(`https://wa.me/${fone.length <= 11 ? "55" + fone : fone}`)} style={[s.contato, { backgroundColor: "#25D366" }]} accessibilityRole="button" accessibilityLabel={`WhatsApp de ${c.name}`}>
                    <MaterialCommunityIcons name="whatsapp" size={20} color="#FFFFFF" />
                  </Pressable>
                  <Pressable testID={`clientes-${c.client_id}-ligar`} onPress={() => Linking.openURL(`tel:${fone}`)} style={[s.contato, { backgroundColor: colors.surfaceTertiary }]} accessibilityRole="button" accessibilityLabel={`Ligar para ${c.name}`}>
                    <MaterialCommunityIcons name="phone-outline" size={18} color={colors.onSurface} />
                  </Pressable>
                </View>
              ) : null}
            </View>
            {on ? (
              <View style={{ gap: spacing.md }} testID={`clientes-${c.client_id}-ficha`}>
                <Text style={s.sec} testID={`clientes-${c.client_id}-sec-cliente`}>Cliente</Text>
                <AcoesCliente c={c} podeApagar={podeApagar} onMudou={onMudou} />
                <FichaCliente cid={c.client_id} />
                <Text style={s.sec} testID={`clientes-${c.client_id}-sec-casos`}>Serviços</Text>
                <ServicosDoCliente cid={c.client_id} />
                {casosDoCliente ? casosDoCliente(c.client_id, (caseId) => {
                  const x = cs.find((k) => k.case_id === caseId);
                  return x?.funcoes?.length ? x.funcoes.map((f: any) => <FuncaoCard key={f.slug} f={f} pro tok={tok} />) : <Text style={s.p}>Nenhum resultado pronto neste caso ainda.</Text>;
                }) : (
                  <Pressable testID={`clientes-${c.client_id}-abrir-caso`} onPress={() => onAbrirCaso(c)} style={s.cta} accessibilityRole="button"><Text style={s.novoT}>Abrir caso para este cliente</Text></Pressable>
                )}
              </View>
            ) : null}
          </View>
        );
      })}
      {!lista.length ? (clients.length ? <Text style={s.p}>Nenhum cliente encontrado.</Text> : (
        <View style={s.vazio} testID="clientes-vazio">
          <MaterialCommunityIcons name="account-group-outline" size={44} color={colors.brandPrimary} />
          <Text style={s.t}>Nenhum cliente ainda</Text>
          <Text style={[s.p, { textAlign: "center" }]}>Cadastre o primeiro cliente. Cada serviço feito para ele fica guardado aqui, com os resultados para abrir, baixar ou enviar.</Text>
          <Pressable testID="clientes-vazio-cadastrar" onPress={onCadastrar} style={s.cta} accessibilityRole="button"><Text style={s.novoT}>Cadastrar cliente</Text></Pressable>
        </View>)) : null}
      {podeApagar ? <View style={{ marginTop: spacing.lg }} testID="clientes-lixeira-fim"><LixeiraClientes onMudou={onMudou} /></View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  sec: { fontSize: fontSize.sm, fontWeight: "900", color: colors.brandPrimary, textTransform: "uppercase", letterSpacing: 0.5, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: 4 },
  h1: { fontSize: 28, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  caso: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, flex: 1 },
  casoRow: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  cli: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.sm, gap: spacing.md },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  rowMain: { flex: 1, flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  av: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: colors.border },
  avT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandTertiary },
  pill: { alignSelf: "flex-start", marginTop: 6, paddingHorizontal: 10, paddingVertical: 3, borderRadius: 12 },
  pillT: { fontSize: 12, fontWeight: "700" },
  contato: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center" },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  novo: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, backgroundColor: colors.brandPrimary },
  novoT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  busca: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  buscaIn: { flex: 1, minHeight: 44, fontSize: fontSize.base, color: colors.onSurface },
  steps: { flexDirection: "row" },
  step: { flex: 1, alignItems: "center", gap: 4 },
  stepLinha: { flexDirection: "row", alignItems: "center", alignSelf: "stretch" },
  bar: { flex: 1, height: 2 },
  dot: { width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center" },
  stepT: { fontSize: 12, color: colors.muted, fontWeight: "600" },
  vazio: { alignItems: "center", gap: spacing.sm, paddingVertical: spacing.lg, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cta: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
});
