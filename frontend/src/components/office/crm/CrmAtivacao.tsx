import { Pressable, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useRouter } from "expo-router";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { cs } from "./estilo";

/** CRM incluído (sem custo) nas assinaturas Intermediário e Pró; no Básico, convite para subir de plano. */
export function CrmAtivacao({ estado }: { estado: any; onMudou?: () => void }) {
  const router = useRouter();
  if (estado.ativo) {
    return (
      <View style={[cs.row, { flexWrap: "wrap" }]} testID="crm-ativo">
        <MaterialCommunityIcons name="check-decagram" size={20} color={colors.success} />
        <Text style={[cs.p, { flex: 1, minWidth: 180 }]}>CRM incluído na assinatura{estado.nivel && !estado.isento ? ` ${estado.nivel}` : ""}. Os serviços com IA dentro do CRM gastam crédito.</Text>
      </View>
    );
  }
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="crm-ativar-card">
      <View style={cs.row}>
        <MaterialCommunityIcons name="view-column-outline" size={28} color={colors.warning} />
        <Text style={cs.nome}>CRM nos planos Intermediário e Pró</Text>
      </View>
      <Text style={cs.t}>Funil de clientes, tarefas com lembrete, histórico de contatos e caixa do WhatsApp para toda a equipe.</Text>
      <Text style={cs.p}>Já vem incluído, sem custo, nas assinaturas <Text style={cs.b}>Intermediário</Text> e <Text style={cs.b}>Pró</Text>. Os serviços com IA dentro do CRM gastam crédito.</Text>
      {estado.pode ? <>
        <PrimaryButton testID="crm-subir-inter" title="Mudar para o Intermediário" onPress={() => router.push({ pathname: "/planos", params: { nivel: "inter", office: estado.office_id } } as any)} />
        <Pressable testID="crm-ver-planos" onPress={() => router.push({ pathname: "/planos", params: { office: estado.office_id } } as any)} style={{ minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityRole="button">
          <Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" }]}>Comparar os planos</Text>
        </Pressable>
      </>
        : <Text style={cs.p}>Peça ao proprietário do espaço para mudar de plano.</Text>}
    </View>
  );
}
