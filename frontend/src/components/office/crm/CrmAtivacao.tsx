import { Pressable, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useRouter } from "expo-router";
import { useState } from "react";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { cs } from "./estilo";

/** CRM incluído (sem custo) nas assinaturas Intermediário e Pró; no Básico, convite para subir de plano. */
export function CrmAtivacao({ estado, onMudou }: { estado: any; onMudou: () => void }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const subir = () => router.push({ pathname: "/planos", params: { nivel: "inter", office: estado.office_id } } as any);
  const testar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/crm/teste", { method: "POST" }); onMudou(); } catch (e) { setErr(msgErro(e, "Não foi possível começar o teste.")); } finally { setBusy(false); }
  };
  if (estado.ativo && estado.teste) {
    const ate = new Date(estado.teste_ate);
    const dias = Math.max(0, Math.ceil((ate.getTime() - Date.now()) / 86400000));
    if (dias <= 2) {  // reta final do teste: aviso em destaque com o botão de mudar de plano
      return (
        <View style={[cs.card, { borderColor: colors.warning, borderWidth: 2, gap: spacing.sm }]} testID="crm-teste-acabando">
          <View style={[cs.row, { flexWrap: "wrap" }]}>
            <MaterialCommunityIcons name="timer-sand-complete" size={22} color={colors.warning} />
            <Text style={[cs.p, { flex: 1, minWidth: 180, fontWeight: "800" }]}>Seu teste grátis do CRM acaba em {dias <= 1 ? "1 dia" : `${dias} dias`} ({ate.toLocaleDateString("pt-BR")}).</Text>
          </View>
          <Text style={cs.p}>Para não perder o acesso aos clientes, funis, tarefas e conversas, mude para o Intermediário: o CRM vem incluído, sem custo à parte.</Text>
          {estado.pode ? <PrimaryButton testID="crm-teste-acabando-subir" title="Mudar para o Intermediário" onPress={subir} />
            : <Text style={cs.p}>Peça ao proprietário do espaço para mudar de plano.</Text>}
        </View>
      );
    }
    return (
      <View style={[cs.row, { flexWrap: "wrap" }]} testID="crm-teste">
        <MaterialCommunityIcons name="timer-sand" size={20} color={colors.warning} />
        <Text style={[cs.p, { flex: 1, minWidth: 180 }]}>Teste grátis do CRM até {ate.toLocaleDateString("pt-BR")} ({dias} dia{dias === 1 ? "" : "s"}). Depois, o CRM fica no Intermediário, no Pró e no Volume.</Text>
        {estado.pode ? <Pressable testID="crm-teste-subir" onPress={subir} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button">
          <Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" }]}>Mudar para o Intermediário</Text>
        </Pressable> : null}
      </View>
    );
  }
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
        <Text style={cs.nome}>CRM nos planos Intermediário, Pró e Volume</Text>
      </View>
      <Text style={cs.t}>Funil de clientes, tarefas com lembrete, histórico de contatos e caixa do WhatsApp para toda a equipe.</Text>
      <Text style={cs.p}>Já vem incluído, sem custo, nas assinaturas <Text style={cs.b}>Intermediário</Text> e <Text style={cs.b}>Pró</Text>. Os serviços com IA dentro do CRM gastam crédito.</Text>
      {estado.pode ? <>
        {estado.teste_disponivel ? <PrimaryButton testID="crm-testar" title="Testar 7 dias grátis" loading={busy} onPress={testar} /> : null}
        {!estado.teste_disponivel && estado.teste_ate ? <Text style={cs.p} testID="crm-teste-acabou">O teste grátis de 7 dias já foi usado.</Text> : null}
        <PrimaryButton testID="crm-subir-inter" title="Mudar para o Intermediário" variant={estado.teste_disponivel ? "outline" : undefined} onPress={subir} />
        <Pressable testID="crm-ver-planos" onPress={() => router.push({ pathname: "/planos", params: { office: estado.office_id } } as any)} style={{ minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityRole="button">
          <Text style={[cs.p, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" }]}>Comparar os planos</Text>
        </Pressable>
      </>
        : <Text style={cs.p}>Peça ao proprietário do espaço para mudar de plano.</Text>}
      {err ? <Text style={cs.err}>{err}</Text> : null}
    </View>
  );
}
