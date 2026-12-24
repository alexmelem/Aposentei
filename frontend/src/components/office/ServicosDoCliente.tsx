import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Sv = { slug: string; nome: string; em?: string | null };
const GRUPOS: [keyof Dados, string, string][] = [["contratados", "Contratados", "brandPrimary"], ["pendentes", "Pendentes", "warning"], ["realizados", "Realizados", "success"]];
type Dados = { contratados: Sv[]; pendentes: Sv[]; realizados: Sv[]; caso_id?: string | null };
const data = (v?: string | null) => (v ? new Date(v).toLocaleDateString("pt-BR") : "");

/** Serviços do cliente sem poluir: 3 números (contratados, pendentes, realizados); tocar mostra a lista daquele grupo. */
export function ServicosDoCliente({ cid }: { cid: string }) {
  const [d, setD] = useState<Dados | null>(null);
  const [aberto, setAberto] = useState<keyof Dados | null>(null);
  const router = useRouter();
  useFocusEffect(useCallback(() => { api<Dados>(`/office/clientes/${cid}/servicos`).then(setD).catch(() => setD({ contratados: [], pendentes: [], realizados: [] })); }, [cid]));
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const lista = aberto ? (d[aberto] as Sv[]) : [];
  return (
    <View style={{ gap: spacing.xs }} testID={`cli-servicos-${cid}`}>
      <View style={s.row}>
        {GRUPOS.map(([k, t, cor]) => {
          const n = (d[k] as Sv[]).length, on = aberto === k;
          return (
            <Pressable key={k} onPress={() => setAberto(on ? null : k)} style={[s.box, on && { borderColor: (colors as any)[cor] }]} testID={`cli-servicos-${k}`} accessibilityRole="button" accessibilityState={{ expanded: on }}>
              <Text style={[s.n, { color: (colors as any)[cor] }]}>{n}</Text>
              <Text style={s.t}>{t}</Text>
            </Pressable>
          );
        })}
      </View>
      {aberto ? (lista.length ? lista.map((x) => (
        <Pressable key={x.slug} onPress={() => router.push({ pathname: "/espaco-servico/[slug]", params: { slug: x.slug, ...(d.caso_id ? { caso: d.caso_id } : {}) } } as any)} style={s.item} testID={`cli-servico-${aberto}-${x.slug}`} accessibilityRole="button">
          <Text style={s.itemT} numberOfLines={2}>{x.nome}</Text>
          {x.em ? <Text style={s.p}>{data(x.em)}</Text> : null}
        </Pressable>
      )) : <Text style={s.p}>Nada aqui ainda.</Text>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", gap: spacing.xs },
  box: { flex: 1, alignItems: "center", minHeight: 64, justifyContent: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  n: { fontSize: fontSize.xl, fontWeight: "800" },
  t: { fontSize: 12, fontWeight: "700", color: colors.muted },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  itemT: { flex: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: 12, color: colors.muted },
});
