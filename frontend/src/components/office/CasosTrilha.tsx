import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, spacing } from "@/src/theme";
import { cs } from "./crm/estilo";

const PERFIL: Record<string, string> = { escritorio: "escritorio_advogado", contabil: "contador", empresa: "empresa" };

/** Serviços e Trilha do escritório: escolha o atendimento aberto e siga a trilha de Início, Meio e Fim só daquele caso. */
export function CasosTrilha({ kind, casos: todos }: { kind: string; casos: any[] }) {
  const router = useRouter();
  const casos = todos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const abrir = (caso: string) => router.push({ pathname: "/trilha", params: { caso, perfil: PERFIL[kind] || "escritorio_advogado" } } as any);
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="office-casos-trilha">
      <Text style={cs.nome}>Serviços e Trilha por caso</Text>
      <Text style={cs.p}>Cada atendimento tem a própria trilha: campos, conferência e protocolos não se misturam entre casos.</Text>
      {casos.length === 0 ? <Text style={cs.p} testID="office-casos-vazio">Nenhum caso aberto. Abra um caso no CRM do cliente para começar a trilha.</Text> : null}
      {casos.slice(0, 40).map((c) => (
        <Pressable key={c.case_id} onPress={() => abrir(c.case_id)} testID={`office-caso-${c.case_id}`} accessibilityRole="button"
          style={({ pressed }) => [{ minHeight: 48, paddingVertical: spacing.sm, borderBottomWidth: 1, borderColor: colors.border, flexDirection: "row", alignItems: "center", gap: spacing.sm }, pressed && { opacity: 0.8 }]}>
          <Text style={[cs.p, { flex: 1, color: colors.onSurface, fontWeight: "700" }]} numberOfLines={2}>{c.title || c.processo || "Caso sem título"}</Text>
          <Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "800" }]}>Abrir trilha</Text>
        </Pressable>
      ))}
    </View>
  );
}
