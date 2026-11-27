import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { OfficialLinks } from "./OfficialNotice";

const ITEMS = [
  "Informar a senha do gov.br é OPCIONAL. Você pode usar o app sem ela.",
  "Só informe se contratar o suporte técnico para baixar o seu CNIS. O guia grátis ensina a baixar sozinho.",
  "A senha fica só na memória do sistema, criptografada, por no máximo 2 dias úteis, e é destruída quando o CNIS é anexado. Ela não vai para banco de dados nem é repassada a terceiros.",
  "Assim que o CNIS chegar, troque a sua senha no gov.br.",
  "Prefere não informar? Faça o pedido você mesmo pelo passo a passo do app, ou cadastre um procurador direto no Meu INSS.",
  "O Aposentei! não é um app do governo e não tem ligação com o INSS ou o gov.br.",
];

/** Aviso bem visível antes de o cliente informar o acesso do gov.br (Play Store / LGPD). */
export function GovWarning({ testID = "gov-warning" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID}>
      <View style={styles.head}>
        <MaterialCommunityIcons name="alert-octagon" size={36} color={colors.warning} />
        <Text style={styles.h}>Aviso importante — leia antes</Text>
      </View>
      {ITEMS.map((t, i) => (
        <View key={i} style={styles.row}>
          <MaterialCommunityIcons name="check-bold" size={22} color={colors.warning} />
          <Text style={styles.t}>{t}</Text>
        </View>
      ))}
      <OfficialLinks testID={`${testID}-links`} />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 3, borderColor: colors.warning, backgroundColor: colors.surfaceSecondary },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  t: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
