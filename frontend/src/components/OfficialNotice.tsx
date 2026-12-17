import { useState } from "react";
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
  { name: "Receita Federal do Brasil", url: "https://www.gov.br/receitafederal/pt-br", tema: "fiscal" },
  { name: "e-CAC — Centro Virtual de Atendimento da Receita", url: "https://cav.receita.fazenda.gov.br", tema: "fiscal" },
  { name: "Simples Nacional e MEI (PGDAS-D, DEFIS, DASN-SIMEI)", url: "https://www8.receita.fazenda.gov.br/SimplesNacional/", tema: "fiscal" },
  { name: "eSocial", url: "https://www.gov.br/esocial/pt-br", tema: "fiscal" },
  { name: "Portal Nacional da NFS-e", url: "https://www.gov.br/nfse/pt-br", tema: "fiscal" },
  { name: "Portal Nacional da NF-e (SEFAZ)", url: "https://www.nfe.fazenda.gov.br/portal/principal.aspx", tema: "fiscal" },
  { name: "Integra Contador — Serpro (API oficial da Receita)", url: "https://www.gov.br/conecta/catalogo/apis/integra-contador", tema: "fiscal" },
  { name: "Lei Complementar 123/2006 — Simples Nacional", url: "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp123.htm", tema: "fiscal" },
  { name: "DJEN — Diário de Justiça Eletrônico Nacional (CNJ)", url: "https://comunica.pje.jus.br", tema: "djen" },
  { name: "CNJ — Conselho Nacional de Justiça", url: "https://www.cnj.jus.br", tema: "djen" },
  { name: "Emenda Constitucional 20/1998", url: "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc20.htm" },
  { name: "Emenda Constitucional 41/2003", url: "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc41.htm" },
  { name: "Emenda Constitucional 47/2005", url: "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc47.htm" },
  { name: "Lei Complementar 142/2013 — aposentadoria da pessoa com deficiência", url: "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp142.htm" },
] as { name: string; url: string; tema?: string }[];

/** Fontes oficiais do assunto da tela em área própria: uma linha discreta que abre a lista com os endereços (.gov.br). */
export function FontesTema({ tema = "inss", testID = "fontes-tema" }: { tema?: "inss" | "fiscal" | "djen"; testID?: string }) {
  const [aberto, setAberto] = useState(false);
  const lista = tema === "inss" ? OFFICIAL_SOURCES.filter((x) => !x.tema).slice(0, 4) : OFFICIAL_SOURCES.filter((x) => x.tema === tema);
  return (
    <View style={styles.fontes} testID={testID}>
      <Pressable onPress={() => setAberto(!aberto)} style={styles.fontesCab} accessibilityRole="button" accessibilityState={{ expanded: aberto }} testID={`${testID}-abrir`}>
        <MaterialCommunityIcons name="bank-outline" size={20} color={colors.muted} />
        <Text style={styles.fontesT}>Fontes oficiais desta área (.gov.br)</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
      </Pressable>
      {aberto ? (
        <View style={{ gap: 4, paddingHorizontal: spacing.sm, paddingBottom: spacing.sm }}>
          <Text style={styles.t}>O Aposentei! é privado e não é do governo. Esta área segue estas fontes oficiais:</Text>
          {lista.map((x) => (
            <Text key={x.url} style={styles.t} onPress={() => Linking.openURL(x.url)} accessibilityRole="link">
              {x.name}: <Text style={styles.link}>{x.url.replace(/^https?:\/\//, "")}</Text>
            </Text>
          ))}
          <Text style={[styles.link, styles.linkBlock]} onPress={() => router.push("/fontes")} accessibilityRole="link" testID={`${testID}-todas`}>Ver o aviso legal e todas as fontes oficiais</Text>
        </View>
      ) : null}
    </View>
  );
}

/** Links oficiais do governo para o cliente consultar, se quiser. */
export function OfficialLinks({ testID = "official-links" }: { testID?: string }) {
  return (
    <View testID={testID}>
      <Text style={styles.t}>Para informações oficiais, acesse o site do INSS ou o Meu INSS:</Text>
      <View style={{ flexDirection: "row", flexWrap: "wrap", columnGap: spacing.md }}>
        <Pressable onPress={() => Linking.openURL(INSS_URL)} accessibilityRole="link" testID={`${testID}-inss`} style={styles.alvo}><Text style={styles.link}>www.gov.br/inss</Text></Pressable>
        <Pressable onPress={() => Linking.openURL(MEU_INSS_URL)} accessibilityRole="link" testID={`${testID}-meuinss`} style={styles.alvo}><Text style={styles.link}>meu.inss.gov.br</Text></Pressable>
      </View>
    </View>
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
          O Aposentei! é um software privado (tecnologia). <Text style={styles.b}>Não representa nenhum órgão do governo</Text> e não tem vínculo com o INSS. Quem decide os pedidos é o INSS.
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
  fontes: { borderTopWidth: 1, borderColor: colors.border, marginTop: spacing.sm },
  fontesCab: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44, paddingHorizontal: spacing.sm },
  fontesT: { flex: 1, fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  link: { color: colors.brandPrimary, fontWeight: "800", textDecorationLine: "underline" },
  alvo: { minHeight: 44, justifyContent: "center" },
  linkBlock: { paddingVertical: spacing.sm, minHeight: 44 },
});
