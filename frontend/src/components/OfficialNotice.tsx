import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { router } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { DISCLAIMER_URL } from "./AiNotice";

export const INSS_URL = "https://www.gov.br/inss/pt-br";
export const MEU_INSS_URL = "https://meu.inss.gov.br";

/** Fontes oficiais (domínios .gov.br) das informações mostradas no app — exigência da Google Play. */
export const OFFICIAL_SOURCES = [
  { name: "INSS — Instituto Nacional do Seguro Social", url: INSS_URL },
  { name: "Meu INSS — pedidos e consultas oficiais", url: MEU_INSS_URL },
  { name: "Ministério da Previdência Social", url: "https://www.gov.br/previdencia/pt-br" },
  { name: "Lei 8.213/1991 — Planos de Benefícios da Previdência", url: "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm" },
  { name: "Decreto 3.048/1999 — Regulamento da Previdência Social", url: "https://www.planalto.gov.br/ccivil_03/decreto/d3048.htm" },
  { name: "Lei 8.742/1993 — LOAS (BPC)", url: "https://www.planalto.gov.br/ccivil_03/leis/l8742.htm" },
  { name: "Emenda Constitucional 103/2019 — Reforma da Previdência", url: "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc103.htm" },
  { name: "Conselho Federal de Medicina — Resolução 2.314/2022 (telemedicina)", url: "https://portal.cfm.org.br" },
  { name: "ANPD — Autoridade Nacional de Proteção de Dados", url: "https://www.gov.br/anpd/pt-br" },
];

/** Links oficiais do governo para o cliente consultar, se quiser. */
export function OfficialLinks({ testID = "official-links" }: { testID?: string }) {
  return (
    <Text style={styles.t} testID={testID}>
      Para informações oficiais, acesse o site do INSS:{" "}
      <Text style={styles.link} onPress={() => Linking.openURL(INSS_URL)} accessibilityRole="link" testID={`${testID}-inss`}>www.gov.br/inss</Text>
      {" "}ou o{" "}
      <Text style={styles.link} onPress={() => Linking.openURL(MEU_INSS_URL)} accessibilityRole="link" testID={`${testID}-meuinss`}>meu.inss.gov.br</Text>.
    </Text>
  );
}

/** Faixa curta, no topo das telas principais: app privado, não oficial, com acesso às fontes oficiais. */
export function OfficialBanner({ testID = "official-banner" }: { testID?: string }) {
  return (
    <Pressable onPress={() => router.push("/fontes")} style={styles.banner} accessibilityRole="link" testID={testID}>
      <MaterialCommunityIcons name="alert-circle" size={20} color={colors.warning} />
      <Text style={styles.bannerT}><Text style={styles.b}>App privado, não é do governo nem do INSS.</Text> Ver fontes oficiais (.gov.br)</Text>
      <MaterialCommunityIcons name="chevron-right" size={20} color={colors.muted} />
    </Pressable>
  );
}

/** Aviso de que o app é privado e não tem vínculo com o governo/INSS (política de Representação enganosa da Google Play). */
export function OfficialNotice({ testID = "official-notice" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID} accessibilityRole="text">
      <MaterialCommunityIcons name="alert-circle" size={24} color={colors.warning} />
      <View style={{ flex: 1, gap: 4 }}>
        <Text style={styles.h}>Aviso: este não é um app do governo</Text>
        <Text style={styles.t}>
          O Aposentei! é um serviço privado de apoio administrativo e acessibilidade. <Text style={styles.b}>Não representa nenhum órgão do governo</Text> e não tem vínculo com o INSS. Quem decide os pedidos é o INSS.
        </Text>
        <OfficialLinks testID={`${testID}-links`} />
        <Text style={[styles.link, styles.linkBlock]} onPress={() => Linking.openURL(DISCLAIMER_URL)} accessibilityRole="link" testID={`${testID}-termo`}>Termo de Isenção de Vínculo com o Governo</Text>
        <Text style={[styles.link, styles.linkBlock]} onPress={() => router.push("/fontes")} accessibilityRole="link" testID={`${testID}-fontes`}>Ver aviso legal e todas as fontes oficiais</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.warning },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  banner: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.surfaceSecondary },
  bannerT: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  t: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  b: { fontWeight: "800", color: colors.onSurface },
  link: { color: colors.brandPrimary, fontWeight: "800", textDecorationLine: "underline" },
  linkBlock: { paddingVertical: spacing.sm, minHeight: 44 },
});
