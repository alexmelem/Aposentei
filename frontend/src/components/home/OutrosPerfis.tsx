import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { iconeDe } from "@/src/components/home/Vitrine";

const PERFIS: [string, string, string][] = [["escritorio", "Aposentei! Jurídico", "scale-balance"],
  ["contabil", "Aposentei! Contador", "calculator-variant-outline"], ["empresa", "Aposentei! Empresa", "domain"]];

/** Serviços dos outros perfis, recolhidos. Cada perfil tem a sua assinatura (2º perfil com 10% e 3º com 20% de desconto). */
export function OutrosPerfis({ atual, testID = "outros-perfis" }: { atual: string; testID?: string }) {
  const router = useRouter();
  const { refresh } = useAuth();
  const [aberto, setAberto] = useState<string | null>(null);
  const [itens, setItens] = useState<Record<string, any[] | false>>({});
  const [busy, setBusy] = useState("");
  const abrir = (p: string) => {
    setAberto(aberto === p ? null : p);
    if (!itens[p]) api<any>(`/catalogo?perfil=${p}`).then((r) => setItens((x) => ({ ...x, [p]: (r.itens || []).filter((i: any) => i.slug && i.nivel !== "bloqueado") }))).catch(() => setItens((x) => ({ ...x, [p]: false })));
  };
  const usar = async (p: string, slug: string) => {
    setBusy(slug);
    try {
      const r = await api<any>("/me/perfil-inicial", { method: "POST", body: JSON.stringify({ perfil: p }) });
      await refresh();
      if (p === "consumidor") router.push({ pathname: "/servico/[slug]", params: { slug } } as any);
      else if (r.espaco) router.push({ pathname: "/espaco-servico/[slug]", params: { slug } } as any);
      else router.push({ pathname: "/escritorio", params: { perfil: p, servico: slug } } as any);  // ainda sem espaço desse tipo: cria e abre o serviço sozinho
    } catch { /* fica na tela */ } finally { setBusy(""); }
  };
  return (
    <View style={{ gap: spacing.sm }} testID={testID}>
      <Text style={s.h}>Serviços dos outros perfis</Text>
      <Text style={s.p}>Cada perfil tem a sua assinatura: o 2º perfil sai com 10% e o 3º com 20% de desconto. Abra para ver os serviços.</Text>
      {PERFIS.filter(([k]) => k !== atual && !(atual === "membro" && k === "escritorio")).map(([k, nome, icon]) => {
        const on = aberto === k;
        const lista = itens[k];
        return (
          <View key={k} style={s.grupo} testID={`${testID}-${k}`}>
            <Pressable testID={`${testID}-${k}-abrir`} onPress={() => abrir(k)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: on }}>
              <MaterialCommunityIcons name={icon as any} size={22} color={colors.brandPrimary} />
              <Text style={[s.t, { flex: 1 }]}>{nome}</Text>
              <MaterialCommunityIcons name={on ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
            </Pressable>
            {on ? (lista === undefined ? <ActivityIndicator color={colors.brandPrimary} /> : lista === false ? <Text style={s.p}>Não foi possível carregar.</Text> : (
              <View style={{ gap: spacing.xs }}>
                {lista.map((i: any) => (
                  <View key={i.slug} style={s.item}>
                    <MaterialCommunityIcons name={iconeDe(i) as any} size={20} color={colors.brandPrimary} />
                    <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>{String(i.nome || "").split(" — ")[0]}</Text>
                    <Pressable testID={`${testID}-usar-${i.slug}`} onPress={() => usar(k, i.slug)} disabled={!!busy} style={s.btn} accessibilityRole="button">
                      {busy === i.slug ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnT}>Usar</Text>}
                    </Pressable>
                  </View>
                ))}
              </View>
            )) : null}
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  grupo: { borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, padding: spacing.sm, gap: spacing.sm },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.xs },
  btn: { minHeight: 44, minWidth: 72, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
