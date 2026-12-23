import { useState, type ReactNode } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { ProcessoCaso } from "@/src/components/office/ProcessoCaso";

type Acao = { id: string; t: string; icone: string };
const ACOES: Acao[] = [
  { id: "tempo", t: "Cálculo: tempo de contribuição", icone: "timer-sand" },
  { id: "media", t: "Média e rendimentos (RMI)", icone: "cash-multiple" },
  { id: "manual", t: "Editar dados (preenchimento manual)", icone: "pencil-outline" },
  { id: "relatorio", t: "Emitir relatório", icone: "file-chart-outline" },
  { id: "pareceres", t: "Pareceres e peças", icone: "gavel" },
  { id: "painel", t: "Painel do caso", icone: "view-dashboard-outline" },
];

/** Aba Casos: escolhe o cliente e, dele, cada caso com as funções do advogado (relatório, pareceres, cálculo e edição manual). */
export function CasosCliente({ clientes, casos, headers, onTempo, onMedia, onNovoCaso, verificar, clienteInicial, onCliente, fixo, onExcluir, resultados }: {
  resultados?: (caseId: string) => ReactNode;
  onExcluir?: (caso: string) => void; fixo?: boolean; clienteInicial?: string | null; onCliente?: (id: string) => void; clientes: any[]; casos: any[]; headers: any; onTempo: (caso: string) => void; onMedia: (caso: string) => void;
  onNovoCaso: (clientId: string, titulo: string) => void; verificar?: (caso: string) => React.ReactNode;
}) {
  const router = useRouter();
  const [cli, setCli] = useState<string>(clienteInicial || clientes[0]?.client_id || "");
  const [busca, setBusca] = useState("");
  const [titulo, setTitulo] = useState("");
  const [conf, setConf] = useState("");  // excluir pede confirmação
  const achados = clientes.filter((c) => !busca.trim() || `${c.name} ${c.cpf || ""}`.toLowerCase().includes(busca.trim().toLowerCase()));
  const cliente = clientes.find((c) => c.client_id === cli);
  const doCli = casos.filter((c) => c.client_id === cli);
  const [casoSel, setCasoSel] = useState<string>("");
  const selId = doCli.some((c) => c.case_id === casoSel) ? casoSel : doCli[0]?.case_id || "";
  const [novo, setNovo] = useState(false);
  const agir = (a: string, caso: string) => {
    if (a === "tempo") return onTempo(caso);
    if (a === "media") return onMedia(caso);
    if (a === "manual") return router.push({ pathname: "/trilha", params: { caso } } as any);
    if (a === "relatorio") return router.push({ pathname: "/painel-caso", params: { caso } } as any);
    if (a === "pareceres") return router.push({ pathname: "/espaco-servico/[slug]", params: { slug: "peca-judicial-recurso", caso } } as any);
    return router.push({ pathname: "/painel-caso", params: { caso } } as any);
  };
  return (
    <View style={{ gap: spacing.md }} testID="casos-cliente">
      {fixo ? ((
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }} testID="casos-escolha">
          {doCli.map((c) => { const on = c.case_id === selId; return (
            <Pressable key={c.case_id} onPress={() => { setCasoSel(c.case_id); setNovo(false); }} style={[s.chip, on && !novo && s.chipOn]} testID={`casos-sel-${c.case_id}`} accessibilityRole="button" accessibilityState={{ selected: on }}>
              <Text style={[s.chipT, on && !novo && s.chipTOn]} numberOfLines={1}>{c.title}</Text>
            </Pressable>); })}
          <Pressable onPress={() => setNovo(!novo)} style={[s.chip, novo && s.chipOn]} testID="casos-sel-novo" accessibilityRole="button"><Text style={[s.chipT, novo && s.chipTOn]}>+ Novo caso</Text></Pressable>
        </ScrollView>)) : <View style={s.card}>
        <Text style={s.h}>Casos por cliente</Text>
        <TextInput value={busca} onChangeText={setBusca} placeholder="Buscar cliente: nome ou CPF" placeholderTextColor={colors.muted} style={s.in} testID="casos-busca-cliente" />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
          {achados.map((c) => { const on = c.client_id === cli; return (
            <Pressable key={c.client_id} onPress={() => { setCli(c.client_id); onCliente?.(c.client_id); }} style={[s.chip, on && s.chipOn]} testID={`casos-cli-${c.client_id}`} accessibilityRole="button" accessibilityState={{ selected: on }}>
              <Text style={[s.chipT, on && s.chipTOn]} numberOfLines={1}>{c.name} · {casos.filter((x) => x.client_id === c.client_id).length}</Text>
            </Pressable>); })}
        </ScrollView>
        {!clientes.length ? <Text style={s.p}>Cadastre um cliente em Clientes para abrir o primeiro caso.</Text> : null}
      </View>}
      {cliente ? (<>
        {doCli.filter((c) => !fixo || (!novo && c.case_id === selId)).map((c) => (
          <View key={c.case_id} style={s.card} testID={`casos-caso-${c.case_id}`}>
            <View style={s.row}><MaterialCommunityIcons name="folder-account-outline" size={24} color={colors.brandPrimary} /><Text style={[s.h, { flex: 1 }]} numberOfLines={2}>{c.title}</Text></View>
            <ProcessoCaso caseId={c.case_id} processo={c.processo} headers={headers} />
            <View style={s.acoes}>
              {ACOES.map((a) => (
                <Pressable key={a.id} onPress={() => agir(a.id, c.case_id)} style={s.acao} testID={`casos-${a.id}-${c.case_id}`} accessibilityRole="button">
                  <MaterialCommunityIcons name={a.icone as any} size={22} color={colors.brandPrimary} />
                  <Text style={s.acaoT}>{a.t}</Text>
                </Pressable>
              ))}
            </View>
            {resultados ? <View style={{ gap: spacing.sm }} testID={`casos-resultados-${c.case_id}`}><Text style={s.lab}>Resultados prontos</Text>{resultados(c.case_id)}</View> : null}
            {verificar ? verificar(c.case_id) : null}
            {onExcluir ? (
              <Pressable onPress={() => { if (conf === c.case_id) { setConf(""); onExcluir(c.case_id); } else setConf(c.case_id); }} style={s.exc} testID={`casos-excluir-${c.case_id}`} accessibilityRole="button">
                <MaterialCommunityIcons name="trash-can-outline" size={20} color={colors.error} />
                <Text style={s.excT}>{conf === c.case_id ? "Toque de novo para excluir este caso" : "Excluir caso"}</Text>
              </Pressable>
            ) : null}
          </View>
        ))}
        {!doCli.length ? <Text style={s.p} testID="casos-sem-caso">{cliente.name} ainda não tem caso.</Text> : null}
        {!fixo || novo || !doCli.length ? <View style={s.card}>
          <Text style={s.lab}>Novo caso para {cliente.name}</Text>
          <TextInput value={titulo} onChangeText={setTitulo} placeholder="Título do caso (ex.: Aposentadoria por idade)" placeholderTextColor={colors.muted} style={s.in} testID="casos-novo-titulo" />
          <Pressable onPress={() => { onNovoCaso(cli, titulo.trim() || `Atendimento de ${cliente.name}`); setTitulo(""); }} style={s.bt} testID="casos-novo" accessibilityRole="button"><Text style={s.btT}>Abrir caso</Text></Pressable>
        </View> : null}
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  exc: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, alignSelf: "flex-start", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.error },
  excT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.error },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface, fontSize: fontSize.base },
  chip: { minHeight: 44, maxWidth: 280, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  acoes: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  acao: { flexDirection: "row", alignItems: "center", gap: 6, flexGrow: 1, flexBasis: 220, minHeight: 52, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  acaoT: { flex: 1, fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
