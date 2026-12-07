import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".").replace(",00", "")}`;
const NOME: Record<string, string> = { escritorio: "advogados e escritórios", contabil: "contadores", empresa: "empresas" };

/** Prévia do serviço profissional para o visitante: o que faz, o que entrega e quanto custa, antes de criar a conta. */
export default function Previa() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { slug, perfil: perfilParam } = useLocalSearchParams<{ slug: string; perfil?: string }>();
  const [perfil, setPerfil] = useState<string | null>(perfilParam || null);
  const [avulso, setAvulso] = useState(7);
  const [it, setIt] = useState<any | null | false>(null);
  const [planos, setPlanos] = useState<any[]>([]);
  // link sem perfil: usa o perfil escolhido pelo visitante
  useEffect(() => { if (!perfilParam) AsyncStorage.getItem("perfil_visitante").then((p) => setPerfil(p && p !== "consumidor" ? p : "escritorio")); }, [perfilParam]);
  useEffect(() => {
    if (!perfil) return;
    api<any>(`/catalogo?perfil=${perfil}`).then((r) => { if (r.credito_avulso) setAvulso(r.credito_avulso); setIt((r.itens || []).find((i: any) => i.slug === slug) || false); }).catch(() => setIt(false));
    api<any>("/catalogo?perfil=escritorio").then((r) => setPlanos((r.faixas_planos || []).flatMap((f: any) => f.opcoes || []))).catch(() => {});
  }, [slug, perfil]);
  return (
    <View style={s.root}>
      <ScreenHeader title="Detalhe do serviço" />
      {it === null ? <ActivityIndicator style={{ marginTop: spacing.xl }} color={colors.brandPrimary} /> : it === false ? (
        <Text style={[s.d, { padding: spacing.lg }]} testID="previa-nao-encontrado">Serviço não encontrado para este perfil.</Text>
      ) : (
        <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]}>
          {it.grupo ? <Text style={s.tag}>{it.grupo}</Text> : null}
          <Text style={s.h1} testID="previa-nome" accessibilityRole="header">{it.nome}</Text>
          <Text style={s.d}>Serviço para {NOME[perfil as string] || "profissionais"}.</Text>
          {it.descricao ? <Text style={s.body} testID="previa-descricao">{it.descricao}</Text> : null}
          {it.saida_permitida ? <Text style={s.d}>Entrega: {it.saida_permitida}.</Text> : null}
          <View style={s.box} testID="previa-preco">
            <Text style={s.lbl}>Quanto custa</Text>
            {it.creditos ? (<>
              <Text style={s.preco}>{it.creditos} créditos</Text>
              <Text style={s.d}>Avulso: {brl(it.creditos * avulso)} ({brl(avulso)} por crédito). No plano mensal, o crédito sai mais barato.</Text>
              {it.regra_condicional ? <Text style={s.d}>Desconto: {it.regra_condicional}.</Text> : null}
            </>) : <Text style={s.preco}>Sem custo</Text>}
          </View>
          {planos.length ? <Text style={s.d}>Planos a partir de {brl(Math.min(...planos.map((p: any) => p.mensal)))} por mês. Veja em Planos depois de entrar.</Text> : null}
          <Pressable testID="previa-entrar" accessibilityRole="button" onPress={() => router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any)} style={({ pressed }) => [s.cta, pressed && { opacity: 0.8 }]}>
            <Text style={s.ctaT}>Criar conta ou entrar para usar</Text>
          </Pressable>
        </ScrollView>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 640, alignSelf: "center" },
  tag: { alignSelf: "flex-start", backgroundColor: colors.brandTertiary, color: colors.onBrandTertiary, fontWeight: "700", fontSize: 14, borderRadius: 999, paddingHorizontal: spacing.sm, paddingVertical: 4 },
  h1: { fontSize: 26, lineHeight: 34, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  preco: { fontSize: 24, fontWeight: "800", color: colors.onBrandTertiary },
  cta: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
