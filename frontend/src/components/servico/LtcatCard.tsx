import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type L = { enviado: boolean; efeito: string; motivo: string; base_legal: string; pontos: { texto: string; favoravel: boolean | null; base_legal: string }[] };

/** LTCAT no relatório do tempo especial: favorável ou prejudicial, por quê e com qual lei. */
export function LtcatCard({ l, testID = "ltcat" }: { l?: L; testID?: string }) {
  const [aberto, setAberto] = useState(false);
  if (!l) return null;
  const fav = l.efeito === "Favorável";
  const prej = l.efeito === "Prejudicial";
  const cor = fav ? colors.success : prej ? colors.error : colors.warning;
  return (
    <View style={[s.card, { borderColor: cor }]} testID={testID}>
      <Pressable testID={`${testID}-toggle`} onPress={() => setAberto(!aberto)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: aberto }}>
        <Text style={[s.t, { flex: 1 }]} accessibilityRole="header">LTCAT (laudo das condições do trabalho)</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
      </Pressable>
      <View style={[s.selo, { borderColor: cor }]}>
        <MaterialCommunityIcons name={fav ? "check-circle" : prej ? "close-circle" : "minus-circle-outline"} size={18} color={cor} />
        <Text style={[s.seloT, { color: cor }]} testID={`${testID}-efeito`}>{l.enviado ? `${l.efeito} ao tempo especial` : "LTCAT não enviado"}</Text>
      </View>
      {aberto ? (<>
      {l.motivo ? <Text style={s.p}><Text style={s.b}>Por quê: </Text>{l.motivo}</Text> : null}
      {l.base_legal ? <Text style={s.small}>Base legal: {l.base_legal}</Text> : null}
      {l.pontos?.map((x, i) => (
        <View key={i} style={s.linha}>
          <MaterialCommunityIcons name={x.favoravel ? "check" : x.favoravel === false ? "alert-outline" : "help-circle-outline"} size={18} color={x.favoravel ? colors.success : x.favoravel === false ? colors.error : colors.muted} />
          <Text style={[s.p, { flex: 1 }]}>{x.texto}{x.base_legal ? <Text style={s.small}> ({x.base_legal})</Text> : null}</Text>
        </View>
      ))}
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  selo: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.sm, borderWidth: 1 },
  seloT: { fontSize: 15, fontWeight: "800" },
  linha: { flexDirection: "row", gap: 6, alignItems: "flex-start" },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  b: { fontWeight: "800" },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
});
