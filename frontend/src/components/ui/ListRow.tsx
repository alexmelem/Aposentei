import { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";

/** Linha das telas de referência: título, apoio em cinza, divisória fina e seta à direita. Alvo de toque mínimo de 64. */
export function ListRow({ title, sub, right, onPress, testID, chevron = true, danger }: {
  title: string; sub?: string; right?: ReactNode; onPress?: () => void; testID?: string; chevron?: boolean; danger?: boolean;
}) {
  return (
    <Pressable testID={testID} onPress={onPress} disabled={!onPress} accessibilityRole={onPress ? "button" : undefined} accessibilityLabel={sub ? `${title}. ${sub}` : title}
      style={({ pressed }) => [s.row, pressed && { backgroundColor: colors.surfaceTertiary }]}>
      <View style={s.txt}>
        <Text style={[s.title, danger && { color: colors.error }]}>{title}</Text>
        {sub ? <Text style={s.sub}>{sub}</Text> : null}
      </View>
      {right}
      {chevron && onPress ? <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} /> : null}
    </Pressable>
  );
}

export function SectionLabel({ children, testID }: { children: string; testID?: string }) {
  return <Text testID={testID} style={s.label}>{children.toUpperCase()}</Text>;
}

export function Avatar({ size = 48, name }: { size?: number; name?: string }) {
  return (
    <View style={[s.avatar, { width: size, height: size, borderRadius: size / 2 }]}>
      {name ? <Text style={[s.avatarT, { fontSize: size * 0.42 }]}>{name.charAt(0).toUpperCase()}</Text>
        : <MaterialCommunityIcons name="account" size={size * 0.62} color={colors.accent} />}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, paddingVertical: spacing.md, paddingHorizontal: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.divider },
  txt: { flex: 1, minWidth: 0, gap: 2 },
  title: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  label: { fontSize: 14, fontWeight: "600", letterSpacing: 1.2, color: colors.muted, marginTop: spacing.md },
  avatar: { backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center", overflow: "hidden" },
  avatarT: { fontWeight: "800", color: colors.onBrandTertiary },
});
