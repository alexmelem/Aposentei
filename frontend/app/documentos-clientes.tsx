import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { SoProfissional } from "@/src/components/office/SoProfissional";

/** Documentos de todos os clientes do espaço, agrupados por cliente, para abrir ou baixar. */
function Documentos() {
  const [d, setD] = useState<any>(null);
  const [q, setQ] = useState("");
  const [aberto, setAberto] = useState<string | null>(null);
  const [erro, setErro] = useState("");
  const load = useCallback((t: string) => { api<any>(`/office/documentos?q=${encodeURIComponent(t)}`).then((r) => { setErro(""); setD(r); }).catch(() => setErro("Não foi possível carregar os documentos.")); }, []);
  useEffect(() => { const h = setTimeout(() => load(q), 300); return () => clearTimeout(h); }, [q, load]);
  const baixar = async (url: string) => { const t = encodeURIComponent((await getToken()) || ""); Linking.openURL(`${API_URL}/api${url}?token=${t}`); };
  return (
    <SafeAreaView style={s.wrap} edges={["top"]}>
      <ScreenHeader title="Documentos dos clientes" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">
        <View style={s.busca}>
          <MaterialCommunityIcons name="magnify" size={22} color={colors.muted} />
          <TextInput testID="docs-busca" value={q} onChangeText={setQ} placeholder="Buscar por cliente, arquivo ou tipo" placeholderTextColor={colors.muted} style={s.in} />
        </View>
        {erro ? <Text style={s.erro}>{erro}</Text> : null}
        {!d ? (erro ? null : <ActivityIndicator color={colors.brandPrimary} />) : !d.clientes.length ? <Text style={s.p} testID="docs-vazio">Nenhum documento {q ? "encontrado" : "enviado ainda"}.</Text> : (<>
          <Text style={s.p}>{d.total} documento(s) de {d.clientes.length} cliente(s)</Text>
          {d.clientes.map((g: any) => {
            const on = aberto === g.client_id || !!q;
            return (
              <View key={g.client_id} style={s.card} testID={`docs-cli-${g.client_id}`}>
                <Pressable onPress={() => setAberto(on && !q ? null : g.client_id)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: on }} testID={`docs-cli-abrir-${g.client_id}`}>
                  <MaterialCommunityIcons name="folder-account-outline" size={24} color={colors.brandPrimary} />
                  <Text style={s.t} numberOfLines={1}>{g.cliente}</Text>
                  <Text style={s.p}>{g.docs.length}</Text>
                  <MaterialCommunityIcons name={on ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
                </Pressable>
                {on ? g.docs.map((x: any) => (
                  <View key={x.doc_id} style={s.doc} testID={`docs-doc-${x.doc_id}`}>
                    <MaterialCommunityIcons name="file-document-outline" size={20} color={colors.muted} />
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Text style={s.arq} numberOfLines={1}>{x.arquivo}</Text>
                      <Text style={s.p} numberOfLines={2}>{x.tipo}{x.em ? ` · ${new Date(x.em).toLocaleDateString("pt-BR")}` : ""}</Text>
                    </View>
                    <Pressable onPress={() => baixar(x.url)} style={s.bt} testID={`docs-baixar-${x.doc_id}`} accessibilityRole="button" accessibilityLabel={`Baixar ${x.arquivo}`}>
                      <MaterialCommunityIcons name="download" size={22} color={colors.brandPrimary} />
                    </Pressable>
                  </View>
                )) : null}
              </View>
            );
          })}
        </>)}
      </ScrollView>
    </SafeAreaView>
  );
}

export default function DocumentosPage() {
  return <SoProfissional><Documentos /></SoProfissional>;
}

const s = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: colors.background },
  scroll: { padding: spacing.md, gap: spacing.sm, paddingBottom: spacing.xxl },
  busca: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  in: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, minHeight: 44 },
  card: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  doc: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingHorizontal: spacing.xs, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  arq: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  bt: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
});
