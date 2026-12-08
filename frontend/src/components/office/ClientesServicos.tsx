import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, getToken } from "@/src/utils/api";
import { FuncaoCard } from "@/src/components/funcoes/FuncaoCard";

/** Aba Clientes (perfis profissionais): cada cliente cadastrado com todos os serviços feitos para ele, por caso. */
export function ClientesServicos({ clients, onCadastrar }: { clients: any[]; onCadastrar: () => void }) {
  const [d, setD] = useState<any>(null);
  const [tok, setTok] = useState("");
  const [q, setQ] = useState("");
  const [aberto, setAberto] = useState<string | null>(null);
  const load = useCallback(() => {
    getToken().then((t) => setTok(t || ""));
    api<any>("/espaco/funcoes").then(setD).catch(() => setD(false));  // usa o espaço atual (sem cabeçalho extra)
  }, []);
  useEffect(() => { load(); }, [load]);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return <Text style={s.p}>Não foi possível carregar os clientes. Tente de novo.</Text>;
  const casos: any[] = d.casos || [];
  const norm = (t?: string) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const lista = clients.filter((c) => !q || norm(c.name).includes(norm(q)) || norm(c.contact).includes(norm(q)));
  return (
    <View style={s.card} testID="office-clientes-servicos">
      <View style={s.topo}>
        <View style={{ flex: 1 }}><Text style={s.h}>Clientes</Text><Text style={s.p}>{clients.length} cadastrado(s) · todos os serviços de cada um</Text></View>
        <Pressable testID="clientes-novo" onPress={onCadastrar} style={s.novo} accessibilityRole="button"><MaterialCommunityIcons name="account-plus-outline" size={20} color={colors.onBrandPrimary} /><Text style={s.novoT}>Novo</Text></Pressable>
      </View>
      {clients.length ? <TextInput testID="clientes-busca" value={q} onChangeText={setQ} placeholder="Buscar cliente" placeholderTextColor={colors.muted} style={s.input} /> : null}
      {lista.map((c) => {
        const cs = casos.filter((x) => x.client_id === c.client_id);
        const n = cs.reduce((t, x) => t + (x.funcoes?.length || 0), 0);
        const on = aberto === c.client_id;
        return (
          <View key={c.client_id} style={s.cli} testID={`clientes-${c.client_id}`}>
            <Pressable testID={`clientes-${c.client_id}-abrir`} onPress={() => setAberto(on ? null : c.client_id)} style={s.row} accessibilityRole="button" accessibilityState={{ expanded: on }}>
              <View style={{ flex: 1 }}>
                <Text style={s.t}>{c.name}</Text>
                <Text style={s.p}>{cs.length} caso(s) · {n} serviço(s) feito(s){c.contact ? ` · ${c.contact}` : ""}</Text>
              </View>
              <Text style={s.seta}>{on ? "▴" : "▾"}</Text>
            </Pressable>
            {on ? (cs.length ? cs.map((x) => (
              <View key={x.case_id} style={{ gap: spacing.sm }} testID={`clientes-caso-${x.case_id}`}>
                <Text style={s.caso}>{x.titulo}</Text>
                {x.funcoes?.length ? x.funcoes.map((f: any) => <FuncaoCard key={f.slug} f={f} pro tok={tok} />) : <Text style={s.p}>Nenhum serviço feito neste caso ainda.</Text>}
              </View>
            )) : <Text style={s.p}>Este cliente ainda não tem caso. Crie um caso na aba Casos para começar.</Text>) : null}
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
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  caso: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  cli: { borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.sm, gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", minHeight: 52, gap: spacing.sm },
  seta: { fontSize: fontSize.lg, color: colors.muted },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  novo: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, backgroundColor: colors.brandPrimary },
  novoT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  vazio: { alignItems: "center", gap: spacing.sm, paddingVertical: spacing.lg },
  cta: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
});
