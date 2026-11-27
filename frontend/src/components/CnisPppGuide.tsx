import { useCallback, useState } from "react";
import { Linking, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";

export type Req = { need_cnis: boolean; need_ppp: boolean; has_cnis: boolean; has_ppp: boolean; missing: string[]; in128?: { atualizada_em?: string; ultima_norma?: string; status?: string } };

const GUIDE: Record<string, { title: string; why: string; steps: string[] }> = {
  cnis: {
    title: "Envie o seu CNIS (extrato de contribuições)",
    why: "A sua análise tem contribuição ou vínculo de trabalho. O CNIS mostra os vínculos, salários e pendências que contam para o benefício.",
    steps: ["Entre no Meu INSS (site ou app) com a sua conta gov.br.", "Toque em “Extrato de Contribuição (CNIS)”.", "Escolha “Baixar PDF” (ou tire foto de todas as páginas).", "Volte aqui e envie em Documentos > CNIS."],
  },
  ppp: {
    title: "Envie o seu PPP (Perfil Profissiográfico Previdenciário)",
    why: "A sua análise tem tempo especial (trabalho insalubre ou perigoso). Sem o PPP, esse tempo não pode ser contado como especial.",
    steps: ["Peça o PPP ao RH de cada empresa em que trabalhou exposto (a empresa é obrigada a entregar).", "Para períodos a partir de 2023, veja também o PPP eletrônico no Meu INSS ou na Carteira de Trabalho Digital.", "Confira se tem assinatura, NIT, responsável técnico e o agente nocivo.", "Envie em Documentos > PPP (foto ou PDF)."],
  },
};

/** Orienta o cliente sempre que a análise precisar do CNIS ou do PPP. */
export function CnisPppGuide({ onReq, testID = "cnis-ppp-guide" }: { onReq?: (r: Req) => void; testID?: string }) {
  const router = useRouter();
  const [r, setR] = useState<Req | null>(null);
  useFocusEffect(useCallback(() => { api<Req>("/conference/requirements").then((x) => { setR(x); onReq?.(x); }).catch(() => {}); }, [onReq]));
  if (!r || !r.missing.length) return null;
  return (
    <View style={styles.wrap} testID={testID}>
      {r.missing.map((k) => (
        <View key={k} style={styles.card} testID={`${testID}-${k}`}>
          <View style={styles.head}>
            <MaterialCommunityIcons name="file-alert" size={28} color={colors.warning} />
            <Text style={styles.h}>{GUIDE[k].title}</Text>
          </View>
          <Text style={styles.t}>{GUIDE[k].why}</Text>
          {GUIDE[k].steps.map((s, i) => <Text key={i} style={styles.t}>{i + 1}. {s}</Text>)}
          <View style={styles.row}>
            {k === "cnis" ? <View style={{ flex: 1 }}><PrimaryButton testID={`${testID}-meuinss`} title="Abrir Meu INSS" variant="outline" onPress={() => Linking.openURL("https://meu.inss.gov.br")} /></View> : null}
            <View style={{ flex: 1 }}><PrimaryButton testID={`${testID}-send-${k}`} title="Enviar agora" onPress={() => router.push("/documents")} /></View>
          </View>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  h: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  row: { flexDirection: "row", gap: spacing.sm, marginTop: 4 },
});
