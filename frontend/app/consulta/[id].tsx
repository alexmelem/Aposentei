import { View, StyleSheet } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { MedChat } from "@/src/components/MedChat";
import { colors } from "@/src/theme";

/** Paciente conversa com o médico (texto, fotos e exames). */
export default function ConsultaChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Conversa com o médico" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <MedChat orderId={String(id)} />
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({ root: { flex: 1, backgroundColor: colors.surface } });
