import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Opcoes } from "./Folha";
import { cs } from "./estilo";

/** Agenda de vencimentos: tudo que está em aberto, atrasado primeiro, por dia. O responsável recebe aviso 3 dias antes, no dia e se atrasar. */
export function CrmAgenda() {
  const [dias, setDias] = useState("15");
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>(`/office/crm/agenda?dias=${dias}`).then((r) => { setD(r); setErr(null); }).catch((e) => setErr(msgErro(e))), [dias]);
  useEffect(() => { load(); }, [load]);
  const feito = async (id: string) => { try { await api(`/office/crm/obrigacoes/${id}`, { method: "PATCH", body: JSON.stringify({ status: "feito" }) }); load(); } catch (e) { setErr(msgErro(e)); } };
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={{ gap: spacing.md }} testID="crm-agenda">
      <Opcoes itens={[["7", "7 dias"], ["15", "15 dias"], ["30", "30 dias"]]} valor={dias} onMudar={setDias} prefixo="crm-agenda-dias" />
      {d.atrasadas ? <Text style={cs.err} testID="crm-agenda-atrasadas">{d.atrasadas} obrigação(ões) em atraso.</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {!d.dias.length ? <View style={cs.vazio}><Text style={cs.p}>Nenhum vencimento em aberto neste período.</Text></View> : null}
      {d.dias.map((g: any) => (
        <View key={g.data} style={[cs.card, g.atrasado && { borderColor: colors.error }, g.hoje && { borderColor: colors.warning, borderWidth: 2 }]} testID={`crm-agenda-dia-${g.data}`}>
          <Text style={[cs.nome, g.atrasado && { color: colors.error }]}>{g.hoje ? "Hoje · " : g.atrasado ? "Atrasado · " : ""}{g.data_br} ({g.itens.length})</Text>
          {g.itens.map((o: any) => (
            <View key={o.ob_id} style={[cs.row, { borderTopWidth: 1, borderTopColor: colors.divider, paddingVertical: spacing.sm }]}>
              <View style={{ flex: 1 }}>
                <Text style={cs.t}>{o.cliente_nome}</Text>
                <Text style={cs.p}>{o.nome} · {o.competencia}{o.responsavel_nome ? ` · ${o.responsavel_nome}` : ""}</Text>
              </View>
              <Pressable testID="crm-agenda-feito" onPress={() => feito(o.ob_id)} style={[cs.chip, cs.chipOn]} accessibilityRole="button" accessibilityLabel={`Marcar ${o.nome} de ${o.cliente_nome} como entregue`}><Text style={[cs.chipT, cs.chipTOn]}>✓ Feito</Text></Pressable>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}
