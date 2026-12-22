import { useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { guiaDoc } from "@/src/utils/docGuia";

/** Lâmpada ao lado do documento pedido: o que é e como emitir, com o passo a passo e o site oficial. */
export function DocLampada({ kind, nome, testID }: { kind: string; nome?: string; testID?: string }) {
  const [aberto, setAberto] = useState(false);
  const g = guiaDoc(kind, nome);
  const id = testID || `lampada-${kind}`;
  return (
    <View style={{ gap: spacing.xs }}>
      <Pressable testID={id} onPress={() => setAberto(!aberto)} style={s.btn} accessibilityRole="button" accessibilityLabel={`O que é e como emitir: ${g.nome}`} accessibilityState={{ expanded: aberto }}>
        <MaterialCommunityIcons name={aberto ? "lightbulb-on" : "lightbulb-on-outline"} size={20} color={colors.warning} />
        <Text style={s.btnT}>O que é e como emitir</Text>
      </Pressable>
      {aberto ? (
        <View style={s.box} testID={`${id}-conteudo`}>
          <Text style={s.p}>{g.oQue}</Text>
          <Text style={[s.p, s.cred]} testID={`${id}-credito`}>{kind === "cnis"
            ? "Crédito: o CNIS em PDF baixado do Meu INSS é lido pelo motor do app: uso livre, não gasta crédito. Foto ou escaneado é lido por IA: 1 leitura do saldo (1 crédito cobre várias leituras) (o mesmo arquivo não cobra de novo)."
            : "Crédito: enviar e guardar não gasta. Se o app ler o documento para preencher sozinho, a leitura usa IA: 1 leitura do saldo (1 crédito cobre várias leituras), só quando dá certo (o mesmo arquivo não cobra de novo)."}</Text>
          {g.passos.map((p, i) => (
            <View key={i} style={s.row}><View style={s.num}><Text style={s.numT}>{i + 1}</Text></View><Text style={[s.p, { flex: 1 }]}>{p}</Text></View>
          ))}
          {g.site ? <Pressable testID={`${id}-site`} onPress={() => Linking.openURL(g.site!.url)} style={s.site} accessibilityRole="link"><Text style={s.siteT}>{g.site.rotulo}</Text><MaterialCommunityIcons name="open-in-new" size={18} color={colors.brandPrimary} /></Pressable> : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, alignSelf: "flex-start" },
  btnT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  box: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, borderLeftWidth: 3, borderLeftColor: colors.warning, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  p: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  cred: { borderLeftWidth: 3, borderLeftColor: colors.warning, paddingLeft: spacing.xs },
  row: { flexDirection: "row", gap: spacing.xs, alignItems: "flex-start" },
  num: { width: 22, height: 22, borderRadius: 11, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  numT: { fontSize: 12, fontWeight: "800", color: colors.brandPrimary },
  site: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44 },
  siteT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textDecorationLine: "underline" },
});
