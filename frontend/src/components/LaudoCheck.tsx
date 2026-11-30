import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { ListenButton } from "./ListenButton";

export type LaudoCheckData = { items: { key: string; label: string; ok: boolean; hint: string }[]; missing: string[]; ok: boolean };

/** Lista do que o laudo tem e do que falta (CID, data, assinatura, CRM, origem do acidente). */
export function LaudoCheck({ check, testID = "laudo-check" }: { check: LaudoCheckData; testID?: string }) {
  const title = check.ok ? "O laudo tem tudo o que o INSS pede" : "Falta algo no laudo";
  const speak = check.ok ? title : `${title}. ${check.items.filter((i) => !i.ok).map((i) => i.hint).join(" ")}`;
  return (
    <View style={[styles.box, { borderColor: check.ok ? colors.success : colors.warning }]} testID={testID}>
      <View style={styles.row}>
        <MaterialCommunityIcons name={check.ok ? "check-decagram" : "alert-decagram"} size={30} color={check.ok ? colors.success : colors.warning} />
        <Text style={styles.h}>{title}</Text>
      </View>
      {check.items.map((i) => (
        <View key={i.key} style={{ gap: 2 }} testID={`${testID}-${i.key}`}>
          <View style={styles.row}>
            <MaterialCommunityIcons name={i.ok ? "check-circle" : "close-circle"} size={24} color={i.ok ? colors.success : colors.error} />
            <Text style={styles.t}>{i.label}</Text>
          </View>
          {!i.ok && i.hint ? <Text style={styles.hint}>{i.hint}</Text> : null}
        </View>
      ))}
      {!check.ok ? <Text style={styles.small}>Você pode marcar uma consulta com um médico cadastrado pelo app para receber um laudo completo.</Text> : null}
      <ListenButton text={speak} testID={`${testID}-listen`} />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, backgroundColor: colors.surface, gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  hint: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22, marginLeft: 32 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
});
