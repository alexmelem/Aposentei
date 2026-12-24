import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ConsultasLista } from "@/src/components/consultas/ConsultasLista";
import { colors, fontSize, spacing } from "@/src/theme";

/** Consultas em andamento do cliente: documentos enviados, leituras e relatórios, para continuar de onde parou. */
export default function Consultas() {
  const insets = useSafeAreaInsets();
  return (
    <View style={s.root}>
      <ScreenHeader title="Consultas em andamento" />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]} testID="consultas-tela">
        <Text style={s.lead}>Os documentos que você enviou e as leituras ficam guardados aqui, mesmo se fechar ou atualizar a página. Toque para continuar.</Text>
        <ConsultasLista modo="consumidor" vazio="Nenhuma consulta em andamento. Ao enviar documentos num serviço, ela aparece aqui." />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
});
