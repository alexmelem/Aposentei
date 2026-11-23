import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Balão chamativo: só paga quando receber o benefício. */
export function NoPayBubble({ testID = "no-pay-bubble" }: { testID?: string }) {
  return (
    <View testID={testID} accessibilityRole="summary">
      <View style={styles.bubble}>
        <MaterialCommunityIcons name="piggy-bank" size={44} color={colors.onSuccess} />
        <View style={{ flex: 1 }}>
          <Text style={styles.big}>INSS negou? Você não paga nada!</Text>
          <Text style={styles.text}>Você só paga depois que o INSS conceder o seu benefício e você começar a receber. Se o INSS recusar, você fica isento de qualquer custo.</Text>
        </View>
      </View>
      <View style={styles.tail} />
    </View>
  );
}

const styles = StyleSheet.create({
  bubble: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.success, borderWidth: 3, borderColor: colors.warning },
  big: { color: colors.onSuccess, fontSize: fontSize.xl, fontWeight: "900" },
  text: { color: colors.onSuccess, fontSize: fontSize.base, fontWeight: "600", lineHeight: 24, marginTop: 2 },
  tail: { position: "absolute", bottom: -12, right: 48, width: 0, height: 0, borderLeftWidth: 14, borderRightWidth: 14, borderTopWidth: 14, borderLeftColor: "transparent", borderRightColor: "transparent", borderTopColor: colors.warning },
});
