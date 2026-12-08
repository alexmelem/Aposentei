import { useCallback, useState } from "react";
import { Linking, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";
import { EnviarDoc } from "./servico/EnviarDoc";

export type Req = { need_cnis: boolean; need_ppp: boolean; has_cnis: boolean; has_ppp: boolean; missing: string[]; in128?: { atualizada_em?: string; ultima_norma?: string; status?: string } };

const GUIDE: Record<string, { title: string; why: string; steps: string[] }> = {
  cnis: {
    title: "Envie o seu CNIS (extrato de contribuições)",
    why: "A sua análise tem contribuição ou vínculo de trabalho. O CNIS mostra os vínculos, salários e pendências que contam para o benefício.",
    steps: ["Entre no Meu INSS (site ou app) com a sua conta gov.br.", "Toque em “Extrato de Contribuição (CNIS)”.", "Escolha “Baixar PDF” (ou tire foto de todas as páginas).", "Envie aqui mesmo, logo abaixo."],
  },
  ppp: {
    title: "Envie o seu PPP (Perfil Profissiográfico Previdenciário)",
    why: "A sua análise tem tempo especial (trabalho insalubre ou perigoso). Sem o PPP, esse tempo não pode ser contado como especial.",
    steps: ["Peça o PPP ao RH de cada empresa em que trabalhou exposto (a empresa é obrigada a entregar).", "Para períodos a partir de 2023, veja também o PPP eletrônico no Meu INSS ou na Carteira de Trabalho Digital.", "Confira se tem assinatura, NIT, responsável técnico e o agente nocivo.", "Envie aqui mesmo, logo abaixo (foto ou PDF)."],
  },
};

/** Orienta o cliente sempre que a análise precisar do CNIS ou do PPP. */
export function CnisPppGuide({ onReq, testID = "cnis-ppp-guide" }: { onReq?: (r: Req) => void; testID?: string }) {
  const [r, setR] = useState<Req | null>(null);
  const [enviou, setEnviou] = useState(false);
  const recarregar = useCallback(() => { setEnviou(true); api<Req>("/conference/requirements").then((x) => { setR(x); onReq?.(x); }).catch(() => {}); }, [onReq]);
  useFocusEffect(useCallback(() => { api<Req>("/conference/requirements").then((x) => { setR(x); onReq?.(x); }).catch(() => {}); }, [onReq]));
  const falta = r ? (r.missing.length ? r.missing : !r.has_cnis && !r.has_ppp ? ["cnis"] : []) : [];  // sem CNIS/PPP lido: pede o CNIS
  if (!r || (!falta.length && !enviou)) return null;
  return (
    <View style={styles.wrap} testID={testID}>
      {falta.map((k) => (
        <View key={k} style={styles.card} testID={`${testID}-${k}`}>
          <View style={styles.head}>
            <MaterialCommunityIcons name="file-alert" size={28} color={colors.warning} />
            <Text style={styles.h}>{GUIDE[k].title}</Text>
          </View>
          <Text style={styles.t}>{r.missing.includes(k) ? GUIDE[k].why : "O relatório é feito a partir do seu CNIS. Envie aqui para começar."}</Text>
          {GUIDE[k].steps.map((s, i) => <Text key={i} style={styles.t}>{i + 1}. {s}</Text>)}
          {k === "cnis" ? <PrimaryButton testID={`${testID}-meuinss`} title="Abrir Meu INSS" variant="outline" onPress={() => Linking.openURL("https://meu.inss.gov.br")} /> : null}
          <EnviarDoc kind={k} onSent={recarregar} testID={`${testID}-send-${k}`} />
        </View>
      ))}
      {falta.length ? null : <Text style={styles.t}>Documentos recebidos. Pode gerar o relatório.</Text>}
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
