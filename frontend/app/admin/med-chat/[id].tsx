import { View, StyleSheet } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { MedChat } from "@/src/components/MedChat";
import { colors } from "@/src/theme";

/** Equipe vê a conversa completa do atendimento médico (somente leitura; o acesso fica registrado). */
export default function AdminMedChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Atendimento médico" />
      <MedChat orderId={String(id)} />
    </View>
  );
}

const styles = StyleSheet.create({ root: { flex: 1, backgroundColor: colors.surface } });
