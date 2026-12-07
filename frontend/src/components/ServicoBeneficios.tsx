import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

// Texto comercial do serviço: vantagem do plano e resultado esperado para o cliente e para o profissional.
export function ServicoBeneficios({ item }: { item: any }) {
  const linhas = [
    { ico: "star-circle-outline", rot: item?.rotulo_plano, txt: item?.vantagem_plano, id: "plano" },
    { ico: "account-heart-outline", rot: item?.rotulo_cliente, txt: item?.resultado_cliente, id: "cliente" },
    { ico: "trending-up", rot: item?.rotulo_profissional, txt: item?.resultado_profissional, id: "profissional" },
  ].filter((l) => l.rot && l.txt);
  if (!linhas.length) return null;
  return (
    <View style={s.box} testID="servico-beneficios">
      {linhas.map((l) => (
        <View key={l.id} style={s.row} testID={`servico-beneficio-${l.id}`}>
          <MaterialCommunityIcons name={l.ico as any} size={22} color={colors.brandPrimary} />
          <View style={{ flex: 1 }}>
            <Text style={s.rot}>{l.rot}</Text>
            <Text style={s.txt}>{l.txt}</Text>
          </View>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, backgroundColor: colors.surfaceSecondary, borderRadius: radius.md, padding: spacing.md, borderWidth: 1, borderColor: colors.border },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  rot: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  txt: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
});
