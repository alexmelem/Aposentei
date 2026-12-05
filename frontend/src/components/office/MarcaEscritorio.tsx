import { Image, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Cabeçalho com a marca própria do escritório (logo, nome e cor) nas telas que o cliente dele vê. */
export function MarcaEscritorio({ marca, legenda, testID }: { marca: { nome: string; cor?: string | null; logo?: string | null } | null | undefined; legenda?: string; testID: string }) {
  if (!marca) return null;
  const cor = marca.cor || colors.brandPrimary;
  return (
    <View style={[s.box, { borderLeftColor: cor }]} testID={testID}>
      {marca.logo ? <Image source={{ uri: marca.logo }} style={s.logo} resizeMode="contain" accessibilityLabel={`Logo de ${marca.nome}`} /> : null}
      <View style={{ flex: 1 }}>
        <Text style={[s.nome, { color: cor }]} numberOfLines={2}>{marca.nome}</Text>
        {legenda ? <Text style={s.leg}>{legenda}</Text> : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  box: { flexDirection: "row", alignItems: "center", gap: spacing.sm, borderLeftWidth: 5, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, backgroundColor: colors.surface },
  logo: { width: 48, height: 48 },
  nome: { fontSize: fontSize.base, fontWeight: "800" },
  leg: { fontSize: 14, color: colors.onSurface },
});
