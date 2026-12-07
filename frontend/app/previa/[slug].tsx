import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ServicoBeneficios } from "@/src/components/ServicoBeneficios";
import { GRATIS_SEM_CONTA } from "@/src/components/home/Vitrine";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".").replace(",00", "")}`;
const NOME: Record<string, string> = { escritorio: "advogados e escritórios", contabil: "contadores", empresa: "empresas" };
const CICLO: Record<string, string> = { mensal: "Mensal", trimestral: "Trimestral", semestral: "Semestral", anual: "Anual" };

/** Prévia do serviço profissional para o visitante: o que faz, o que entrega e em quais planos entra, antes de criar a conta. */
export default function Previa() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { slug, perfil: perfilParam } = useLocalSearchParams<{ slug: string; perfil?: string }>();
  const [perfil, setPerfil] = useState<string | null>(perfilParam || null);
  const [it, setIt] = useState<any | null | false>(null);
  const [planos, setPlanos] = useState<any[]>([]);
  const [teste, setTeste] = useState<string | null>(null);
  const [avulso, setAvulso] = useState(0);
  // link sem perfil: usa o perfil escolhido pelo visitante
  useEffect(() => { if (!perfilParam) AsyncStorage.getItem("perfil_visitante").then((p) => setPerfil(p && p !== "consumidor" ? p : "escritorio")); }, [perfilParam]);
  useEffect(() => {
    if (!perfil) return;
    api<any>(`/catalogo?perfil=${perfil}`).then((r) => {
      setPlanos(r.planos || []); setTeste(r.teste_gratis || null); setAvulso(Number(r.credito_avulso) || 0);
      setIt((r.itens || []).find((i: any) => i.slug === slug) || false);
    }).catch(() => setIt(false));
  }, [slug, perfil]);
  const semConta = GRATIS_SEM_CONTA.includes(slug as string);
  const criar = () => router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any);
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
          <ServicoBeneficios item={it} />
          {it.saida_permitida ? <Text style={s.d}>Entrega: {it.saida_permitida}.</Text> : null}
          {semConta ? (
            <View style={s.box} testID="previa-gratis">
              <Text style={s.preco}>Grátis, sem conta</Text>
              <Text style={s.d}>Use agora. A conta só é pedida se você quiser guardar o resultado ou seguir para os serviços do plano.</Text>
              <Pressable testID="previa-usar-gratis" accessibilityRole="button" onPress={() => router.push({ pathname: "/(onboarding)/quiz", params: perfil === "escritorio" ? { modo: "advogado" } : {} } as any)} style={({ pressed }) => [s.cta, pressed && { opacity: 0.8 }]}>
                <Text style={s.ctaT}>Usar agora, sem conta</Text>
              </Pressable>
            </View>
          ) : (<>
            <View style={s.box} testID="previa-preco">
              <Text style={s.lbl}>Quanto custa</Text>
              {it.adicional_mensal ? <Text style={s.preco} testID="previa-adicional">+ {brl(it.adicional_mensal)}/mês no plano Recorrente</Text> : slug === teste ? <Text style={s.preco} testID="previa-teste">Primeiro uso grátis</Text> : <Text style={s.preco}>Incluído no plano Recorrente</Text>}
              <Text style={s.d}>{slug === teste ? "É o seu teste grátis: depois de criar a conta, use uma vez sem custo. Depois, fica incluído no plano Recorrente." : "Acesso a qualquer serviço do seu perfil, sem cobrar por serviço. O processamento com IA tem limite mensal por uso de dados, com pacote de usos adicionais."}</Text>
            </View>
            {(() => {  // individual × Recorrente: só aparece quando o Recorrente sai mais barato por uso
              const ind = !it.adicional_mensal && it.creditos && avulso ? it.creditos * avulso : 0;
              const vant = ind ? planos.filter((p: any) => p.preco_uso && p.preco_uso < ind) : [];
              return vant.length ? (
                <View style={s.box} testID="previa-comparativo">
                  <Text style={s.t}>Individual ou Recorrente?</Text>
                  <View style={s.linha}><Text style={[s.d, { flex: 1 }]}>Este serviço avulso</Text><Text style={s.v} testID="previa-comp-individual">{brl(ind)}</Text></View>
                  {vant.map((p: any) => (
                    <View key={p.plano} style={s.linha}><Text style={[s.d, { flex: 1 }]}>No {p.nome}, por uso</Text><Text style={[s.v, { color: colors.success }]}>{brl(p.preco_uso)}</Text></View>
                  ))}
                  <Text style={s.d}>No Recorrente cada uso sai {Math.round((1 - Math.min(...vant.map((p: any) => p.preco_uso)) / ind) * 100)}% mais barato, e você usa qualquer serviço do perfil.</Text>
                </View>
              ) : null;
            })()}
            {planos.length ? (
              <View style={{ gap: spacing.sm }} testID="previa-planos">
                <Text style={s.h2}>Compare os planos</Text>
                {planos.map((p: any) => (
                  <View key={p.plano} style={s.box} testID={`previa-plano-${p.plano}`}>
                    <Text style={s.t}>{p.nome} · {p.assentos} usuário{p.assentos > 1 ? "s" : ""}</Text>
                    {p.ciclos.map((c: any) => (
                      <View key={c.ciclo} style={s.linha}>
                        <Text style={[s.d, { flex: 1 }]}>{CICLO[c.ciclo]}{c.desconto ? ` (−${c.desconto}%)` : ""}</Text>
                        <Text style={s.v}>{brl(c.por_mes)}/mês</Text>
                      </View>
                    ))}
                    <Text style={s.d}>Até {p.limite_mes} usos com IA por mês · uso adicional {brl(p.preco_uso)} (pacotes de 10, 25 e 50).</Text>
                    <Text style={s.d}>Usuário adicional: {brl(p.assento_extra)} por mês.</Text>
                  </View>
                ))}
              </View>
            ) : null}
            <Pressable testID="previa-entrar" accessibilityRole="button" onPress={criar} style={({ pressed }) => [s.cta, pressed && { opacity: 0.8 }]}>
              <Text style={s.ctaT}>Criar conta para usar</Text>
            </Pressable>
          </>)}
        </ScrollView>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 900, alignSelf: "center" },
  tag: { alignSelf: "flex-start", backgroundColor: colors.brandTertiary, color: colors.onBrandTertiary, fontWeight: "700", fontSize: 14, borderRadius: 999, paddingHorizontal: spacing.sm, paddingVertical: 4 },
  h1: { fontSize: 26, lineHeight: 34, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  v: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  linha: { flexDirection: "row", alignItems: "center", minHeight: 32 },
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  preco: { fontSize: 22, fontWeight: "800", color: colors.onBrandTertiary },
  cta: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
