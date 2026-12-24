import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

/** Serviços gratuitos que abrem sem conta, reunidos num lugar só (link para o site e para o visitante). */
const ITENS: { id: string; icon: string; t: string; d: string; rota: any }[] = [
  { id: "direito", icon: "account-search-outline", t: "Descobrir o meu direito", d: "Responda algumas perguntas e veja qual benefício pode valer para você. Grátis e sem cadastro.", rota: "/(onboarding)/quiz" },
  { id: "meuinss", icon: "shield-account-outline", t: "Como usar o Meu INSS", d: "Passo a passo para entrar no Meu INSS e baixar o CNIS, o extrato com todo o seu tempo de trabalho.", rota: "/govbr" },
  { id: "servicos", icon: "view-grid-outline", t: "Conhecer os serviços", d: "Veja o que cada serviço faz e o que entrega antes de criar a conta.", rota: "/(tabs)" },
  { id: "profissional", icon: "briefcase-outline", t: "Para escritórios, contadores e empresas", d: "Prévia dos serviços profissionais: o que fazem e em quais planos entram.", rota: "/perfil-inicial" },
  { id: "fontes", icon: "book-open-page-variant-outline", t: "Leis e normas usadas pelo app", d: "As fontes oficiais que o app usa nos cálculos e nos relatórios.", rota: "/fontes" },
];

export default function Gratis() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth();
  return (
    <View style={s.root}>
      <ScreenHeader title="Grátis e sem conta" />
      <ScrollView contentContainerStyle={[s.body, { paddingBottom: insets.bottom + spacing.xl }]} testID="gratis-page">
        <Text style={s.lead}>Use à vontade, sem cadastro e sem pagar nada. Se quiser ir além, crie a sua conta depois.</Text>
        {ITENS.map((x) => (
          <Pressable key={x.id} testID={`gratis-${x.id}`} onPress={() => router.push(x.rota)} style={({ pressed }) => [s.card, pressed && { opacity: 0.85 }]} accessibilityRole="button">
            <MaterialCommunityIcons name={x.icon as any} size={34} color={colors.brandPrimary} />
            <View style={{ flex: 1, gap: 4 }}>
              <Text style={s.t}>{x.t}</Text>
              <Text style={s.d}>{x.d}</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
          </Pressable>
        ))}
        {!user ? (
          <Pressable testID="gratis-criar-conta" onPress={() => router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any)} style={s.cta} accessibilityRole="button">
            <Text style={s.ctaT}>Criar minha conta</Text>
          </Pressable>
        ) : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 26 },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 88, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, lineHeight: 28 },
  d: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  cta: { minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
});
