import { Switch, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useState } from "react";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./estilo";

/** Ativação do CRM: 2 créditos por mês do saldo único do espaço, com renovação automática. */
export function CrmAtivacao({ estado, onMudou }: { estado: any; onMudou: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const ativar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/crm/ativar", { method: "POST" }); onMudou(); }
    catch (e) { setErr(msgErro(e, "Não foi possível ativar.")); } finally { setBusy(false); }
  };
  const renovar = async (v: boolean) => {
    try { await api("/office/crm/renovacao", { method: "POST", body: JSON.stringify({ renovar: v }) }); onMudou(); } catch (e) { setErr(msgErro(e)); }
  };
  if (estado.ativo) {
    return (
      <View style={[cs.row, { flexWrap: "wrap" }]} testID="crm-ativo">
        <MaterialCommunityIcons name="check-decagram" size={20} color={colors.success} />
        <Text style={[cs.p, { flex: 1, minWidth: 180 }]}>CRM ativo até {new Date(estado.ate).toLocaleDateString("pt-BR")}{estado.isento ? "" : ` · ${estado.custo} créditos por mês`}</Text>
        {estado.pode && !estado.isento ? <View style={cs.row}>
          <Text style={cs.p}>Renovar sozinho</Text>
          <Switch testID="crm-renovar" value={estado.renovar} onValueChange={renovar} trackColor={{ true: colors.brandPrimary, false: colors.border }} />
        </View> : null}
        {err ? <Text style={cs.err}>{err}</Text> : null}
      </View>
    );
  }
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="crm-ativar-card">
      <View style={cs.row}>
        <MaterialCommunityIcons name="view-column-outline" size={28} color={colors.warning} />
        <Text style={cs.nome}>{estado.ate ? "O CRM venceu" : "Ative o CRM do espaço"}</Text>
      </View>
      <Text style={cs.t}>Funil de clientes, tarefas com lembrete, histórico de contatos e caixa do WhatsApp para toda a equipe.</Text>
      <Text style={cs.p}>Custo: <Text style={cs.b}>{estado.custo} créditos por mês</Text>, descontados do saldo do espaço. Saldo atual: {estado.saldo} crédito(s).</Text>
      {estado.pode ? <PrimaryButton testID="crm-ativar" title={`Ativar por ${estado.custo} créditos`} loading={busy} onPress={ativar} />
        : <Text style={cs.p}>Peça ao proprietário do espaço para ativar.</Text>}
      {err ? <Text style={cs.err}>{err}</Text> : null}
    </View>
  );
}
