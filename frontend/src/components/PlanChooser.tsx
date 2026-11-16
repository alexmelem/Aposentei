import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { plans, useConfig } from "@/src/utils/config";

/** Escolha única após a análise: guia grátis, plano de apoio do App ou apoio jurídico. */
export function PlanChooser({ title = "Como você quer seguir?" }: { title?: string }) {
  const router = useRouter();
  const p = plans(useConfig());
  const pick = (path: string, go: () => void) => { api("/path-choice", { method: "POST", body: JSON.stringify({ path }) }).catch(() => {}); go(); };
  const opts = [
    { id: "self", icon: "map-marker-path", title: "Guia para fazer sozinho", price: "Grátis", text: "Passo a passo para pedir no Meu INSS.",
      go: () => pick("sozinho", () => router.push("/govbr")) },
    { id: "app", icon: "cellphone-check", title: "Plano de Apoio do App", price: `${p.n}x de ${p.self}`, text: "O App confere tudo e acompanha seu pedido.",
      go: () => pick("app", () => router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: "0" } })) },
    { id: "lawyer", icon: "scale-balance", title: "Apoio Jurídico", price: `${p.n}x de ${p.lawyer}`, text: "Um advogado cuida de tudo, até recurso e Justiça.",
      go: () => pick("advogado", () => router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: "1" } })) },
  ];
  return (
    <View style={styles.wrap} testID="plan-chooser">
      <Text style={styles.h}>{title}</Text>
      {opts.map((o) => (
        <Pressable key={o.id} testID={`plan-choose-${o.id}`} onPress={o.go} accessibilityRole="button"
          style={({ pressed }) => [styles.card, o.id === "lawyer" && styles.cardStrong, pressed && { opacity: 0.85 }]}>
          <View style={styles.icon}><MaterialCommunityIcons name={o.icon as any} size={28} color={colors.brandPrimary} /></View>
          <View style={styles.body}>
            <Text style={styles.title}>{o.title}</Text>
            <Text style={styles.price}>{o.price}</Text>
            <Text style={styles.text}>{o.text}</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
        </Pressable>
      ))}
      <View style={styles.note}>
        <MaterialCommunityIcons name="piggy-bank" size={22} color={colors.success} />
        <Text style={styles.noteText}>Nos planos pagos, você só paga se o benefício sair.</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 88, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  cardStrong: { borderColor: colors.brandPrimary },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  body: { flex: 1, gap: 2 },
  title: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  price: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  text: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  note: { flexDirection: "row", alignItems: "center", gap: spacing.xs, justifyContent: "center" },
  noteText: { flexShrink: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.success },
});
