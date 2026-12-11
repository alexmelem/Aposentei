import { Modal, Pressable, ScrollView, Text, View } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { cs } from "./estilo";

/** Folha que sobe de baixo (formulários e detalhes do CRM), com cabeçalho azul e botão fechar. */
export function Folha({ visivel, titulo, sub, onFechar, children, testID }: { visivel: boolean; titulo: string; sub?: string; onFechar: () => void; children: React.ReactNode; testID?: string }) {
  const insets = useSafeAreaInsets();
  return (
    <Modal visible={visivel} transparent animationType="slide" onRequestClose={onFechar}>
      <KeyboardAvoidingView behavior="padding" style={cs.modalBg}>
        <Pressable style={{ flex: 1 }} onPress={onFechar} accessibilityLabel="Fechar" />
        <View style={cs.sheet} testID={testID}>
          <View style={cs.sheetHead}>
            <View style={{ flex: 1 }}>
              <Text style={cs.headT}>{titulo}</Text>
              {sub ? <Text style={cs.headS}>{sub}</Text> : null}
            </View>
            <Pressable testID={`${testID || "folha"}-fechar`} onPress={onFechar} style={cs.icone} accessibilityRole="button" accessibilityLabel="Fechar">
              <MaterialCommunityIcons name="close" size={26} color={colors.onSurfaceInverse} />
            </Pressable>
          </View>
          <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }}>
            {children}
          </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

/** Lista de opções em pílulas (uma escolhida). */
export function Opcoes({ itens, valor, onMudar, prefixo }: { itens: [string, string][]; valor: string; onMudar: (v: string) => void; prefixo: string }) {
  return (
    <View style={cs.chips}>
      {itens.map(([k, l]) => (
        <Pressable key={k} testID={`${prefixo}-${k}`} onPress={() => onMudar(k)} style={[cs.chip, valor === k && cs.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: valor === k }}>
          <Text style={[cs.chipT, valor === k && cs.chipTOn]}>{valor === k ? "✓ " : ""}{l}</Text>
        </Pressable>
      ))}
    </View>
  );
}
