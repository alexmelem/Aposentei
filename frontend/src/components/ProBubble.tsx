import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const BUBBLES = [
  { key: "lawyer", icon: "scale-balance", who: "Advogado(a) cadastrado(a)", text: "Oi! Posso cuidar do seu pedido no INSS, do recurso ou da ação. Fale comigo pelo mural e contrate direto comigo, pelo app." },
  { key: "doctor", icon: "stethoscope", who: "Médico(a) cadastrado(a)", text: "Oi! Posso avaliar o seu caso por vídeo e fazer o laudo médico para o seu pedido. Fale comigo pelo mural e contrate direto comigo, pelo app." },
] as const;

/** Balões de chamada, na voz do profissional cadastrado: um para advogado e outro para médico, só enquanto o cliente ainda não contratou. */
export function ProBubble({ testID = "pro-bubble" }: { testID?: string }) {
  const router = useRouter();
  const [st, setSt] = useState<{ has_lawyer: boolean; has_doctor: boolean } | null>(null);
  useFocusEffect(useCallback(() => { api<any>("/me/pros-status").then(setSt).catch(() => setSt({ has_lawyer: false, has_doctor: false })); }, []));
  if (!st) return null;
  const show = BUBBLES.filter((b) => (b.key === "lawyer" ? !st.has_lawyer : !st.has_doctor));
  if (!show.length) return null;
  return (
    <View style={{ gap: spacing.sm }} testID={testID}>
      {show.map((b) => (
        <Pressable key={b.key} testID={`${testID}-${b.key}`} onPress={() => router.push(`/profissionais?tipo=${b.key}` as any)} accessibilityRole="button"
          style={({ pressed }) => [styles.bubble, pressed && { opacity: 0.85 }]}>
          <View style={styles.icon}><MaterialCommunityIcons name={b.icon} size={28} color={colors.brandPrimary} /></View>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={styles.who}>{b.who}</Text>
            <Text style={styles.t}>{b.text}</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  bubble: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 80, borderRadius: 20, borderBottomLeftRadius: radius.sm, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  who: { fontSize: fontSize.sm, fontWeight: "900", color: colors.brandPrimary },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 22 },
});
