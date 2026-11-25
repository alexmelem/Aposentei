import { View, StyleSheet } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { MedChat } from "@/src/components/MedChat";
import { colors } from "@/src/theme";

/** Equipe vê a conversa do cliente com o advogado (somente leitura). */
export default function AdminLegalChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Chat jurídico" />
      <MedChat orderId={String(id)} base="/legal-chat" kind="legal" />
    </View>
  );
}

const styles = StyleSheet.create({ root: { flex: 1, backgroundColor: colors.surface } });
