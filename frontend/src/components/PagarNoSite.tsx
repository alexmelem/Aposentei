import { Linking, Platform, StyleSheet, Text, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL } from "@/src/utils/api";

/** Modalidade que a loja do celular não vende: explica isso ao cliente e oferece o pagamento pelo site (Asaas: Pix, boleto ou cartão). */
export function PagarNoSite({ rota = "ilimitado", texto, testID = "pagar-no-site" }: { rota?: string; texto?: string; testID?: string }) {
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Pagar pelo site</Text>
      <Text style={s.p}>{texto || "Esta opção não está disponível pela loja do celular. Você pode contratar pelo site do Aposentei! com Pix, boleto ou cartão."}</Text>
      {Platform.OS === "ios" ? (
        // iPhone (Brasil, iOS 26.5): só texto, sem link acionável — o link exige a autorização de compra externa da Apple
        <Text style={s.end} testID={`${testID}-endereco`} selectable>Acesse no navegador: {SITE_TXT}</Text>
      ) : (
        <PrimaryButton testID={`${testID}-abrir`} title="Abrir o site para pagar" variant="outline" onPress={() => Linking.openURL(`${API_URL}/api/web/${rota}`)} />
      )}
    </View>
  );
}

// endereço mostrado como texto no iPhone (sem link)
const SITE_TXT = API_URL.replace(/^https?:\/\//, "");

const s = StyleSheet.create({
  end: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, lineHeight: 24 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, width: "100%" },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, lineHeight: 28 },
  p: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
});
