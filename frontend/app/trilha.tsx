import { useLocalSearchParams, useRouter } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { AposenteiTelaServicosTrilha, type PerfilAposentei } from "@/src/screens/AposenteiTelaServicosTrilha";

const PERFIS: PerfilAposentei[] = ["consumidor", "escritorio_advogado", "contador", "empresa"];

/** Serviços e Trilha de um atendimento: o caso vem sempre da rota (cada caso tem trilha, campos e protocolos próprios). */
export default function Trilha() {
  const { caso, perfil, servico } = useLocalSearchParams<{ caso?: string; perfil?: string; servico?: string }>();
  const router = useRouter();
  if (!caso) {
    return (
      <View style={s.vazio} testID="trilha-sem-caso">
        <Text style={s.t}>Escolha um atendimento</Text>
        <Text style={s.p}>A trilha é sempre de um caso. Abra a partir da lista de casos do escritório ou do seu Início.</Text>
        <Pressable onPress={() => router.back()} style={s.btn} accessibilityRole="button" testID="trilha-voltar"><Text style={s.btnT}>Voltar</Text></Pressable>
      </View>
    );
  }
  const p = PERFIS.includes(perfil as PerfilAposentei) ? (perfil as PerfilAposentei) : "consumidor";
  return <AposenteiTelaServicosTrilha key={caso} casoId={caso} perfilInicial={p} servicoInicial={servico} jaPossuiContaCadastrada />;
}

const s = StyleSheet.create({
  vazio: { flex: 1, justifyContent: "center", padding: spacing.lg, gap: spacing.md, backgroundColor: colors.surface },
  t: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.base, color: colors.muted },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
});
