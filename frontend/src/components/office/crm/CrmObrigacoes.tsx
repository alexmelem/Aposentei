import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Opcoes } from "./Folha";
import { cs } from "./estilo";

export const ST: Record<string, { t: string; fg: string; bg: string; icon: string }> = {
  pendente: { t: "Pendente", fg: colors.warning, bg: "#FFF4D6", icon: "clock-outline" },
  atrasada: { t: "Em atraso", fg: colors.error, bg: "#FDECEA", icon: "alert" },
  feito: { t: "Entregue", fg: colors.success, bg: colors.brandTertiary, icon: "check-circle-outline" },
  dispensado: { t: "Dispensada", fg: colors.muted, bg: colors.surfaceTertiary, icon: "minus-circle-outline" },
};
const mesTxt = (m: string) => `${m.slice(5)}/${m.slice(0, 4)}`;
const somar = (m: string, n: number) => { const d = new Date(Number(m.slice(0, 4)), Number(m.slice(5)) - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };

/** Obrigações da competência de cada cliente (geradas pelo regime e porte): o contador marca entregue, dispensa ou anota. */
export function CrmObrigacoes({ clientId }: { clientId?: string }) {
  const [mes, setMes] = useState<string | null>(null);
  const [d, setD] = useState<any>(null);
  const [filtro, setFiltro] = useState("abertas");
  const [nota, setNota] = useState<{ id: string; t: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    const q = [mes ? `mes=${mes}` : "", clientId ? `client_id=${clientId}` : ""].filter(Boolean).join("&");
    api<any>(`/office/crm/obrigacoes${q ? `?${q}` : ""}`).then((r) => { setD(r); setErr(null); if (!mes) setMes(r.mes); }).catch((e) => setErr(msgErro(e)));
  }, [mes, clientId]);
  useEffect(() => { load(); }, [load]);
  const marcar = async (id: string, body: any) => {
    try { await api(`/office/crm/obrigacoes/${id}`, { method: "PATCH", body: JSON.stringify(body) }); setNota(null); load(); } catch (e) { setErr(msgErro(e)); }
  };
  const [conf, setConf] = useState<{ busy: boolean; t?: string }>({ busy: false });
  const conferir = async () => {
    setConf({ busy: true }); setErr(null);
    try {
      const r = await api<any>("/office/crm/obrigacoes/conferir-serpro", { method: "POST", body: JSON.stringify({ mes: d?.mes, client_id: clientId || null }) });
      setConf({ busy: false, t: r.sem_creditos ? "Os créditos acabaram no meio da conferência. Compre créditos para continuar." : `${r.conferidas} conferida(s) no Serpro · ${r.confirmadas} confirmada(s) e marcada(s) como entregue${r.sem_procuracao ? ` · ${r.sem_procuracao} sem procuração ativa` : ""}${r.ainda_nao ? ` · ${r.ainda_nao} ainda sem pagamento para conferir (competência em curso)` : ""}${r.erros ? ` · ${r.erros} sem resposta` : ""}. O que não foi confirmado continua pendente para você decidir.` });
      load();
    } catch (e) { setConf({ busy: false }); setErr(msgErro(e)); }
  };
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const lista = d.obrigacoes.filter((o: any) => filtro === "todas" || (filtro === "abertas" ? ["pendente", "atrasada"].includes(o.status) : o.status === filtro));
  const grupos: Record<string, any[]> = {};
  lista.forEach((o: any) => { (grupos[o.client_id] ||= []).push(o); });

  return (
    <View style={{ gap: spacing.sm }} testID="crm-obrig">
      <View style={[cs.row, { justifyContent: "space-between" }]}>
        <Pressable testID="crm-obrig-ant" onPress={() => setMes(somar(d.mes, -1))} style={cs.icone} accessibilityLabel="Mês anterior"><MaterialCommunityIcons name="chevron-left" size={28} color={colors.onSurface} /></Pressable>
        <Text style={[cs.nome, { textAlign: "center" }]} testID="crm-obrig-comp">Competência {mesTxt(d.mes)}</Text>
        <Pressable testID="crm-obrig-prox" onPress={() => setMes(somar(d.mes, 1))} style={cs.icone} accessibilityLabel="Próximo mês"><MaterialCommunityIcons name="chevron-right" size={28} color={colors.onSurface} /></Pressable>
      </View>
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        {Object.entries(d.resumo).map(([k, n]: any) => (
          <View key={k} style={[cs.badge, { backgroundColor: ST[k].bg }]} testID={`crm-obrig-resumo-${k}`}><MaterialCommunityIcons name={ST[k].icon as any} size={16} color={ST[k].fg} /><Text style={[cs.badgeT, { color: ST[k].fg }]}>{n} {ST[k].t.toLowerCase()}</Text></View>
        ))}
      </View>
      <Opcoes itens={[["abertas", "Em aberto"], ["feito", "Entregues"], ["todas", "Todas"]]} valor={filtro} onMudar={setFiltro} prefixo="crm-obrig-filtro" />
      {d.obrigacoes.some((o: any) => o.confere_serpro && ["pendente", "atrasada"].includes(o.status)) ? (
        <View style={{ gap: 4 }}>
          <Pressable testID="crm-obrig-serpro" disabled={conf.busy} onPress={conferir} style={[cs.chip, cs.row, { justifyContent: "center", borderColor: colors.brandPrimary }, conf.busy && { opacity: 0.6 }]} accessibilityRole="button">
            {conf.busy ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="cloud-check-outline" size={20} color={colors.brandPrimary} />}
            <Text style={[cs.chipT, { color: colors.brandPrimary }]}>Conferir DAS e DCTFWeb no Serpro</Text>
          </Pressable>
          <Text style={cs.p}>Usa créditos do plano. Também roda sozinho todo dia para o que já venceu.</Text>
          {conf.t ? <Text style={[cs.p, { color: colors.onSurface }]} testID="crm-obrig-serpro-msg">{conf.t}</Text> : null}
        </View>
      ) : null}
      {d.sem_regime && !clientId ? <Text style={cs.p} testID="crm-obrig-sem-regime">{d.sem_regime} cliente(s) sem regime: escolha o regime na ficha do cliente para as obrigações aparecerem aqui.</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {!lista.length ? <View style={cs.vazio}><Text style={cs.p}>{d.obrigacoes.length ? "Nada neste filtro." : "Nenhuma obrigação: cadastre clientes na Carteira com o regime definido."}</Text></View> : null}
      {Object.entries(grupos).map(([id, obs]) => (
        <View key={id} style={cs.card} testID="crm-obrig-cliente">
          {!clientId ? <Text style={cs.nome}>{obs[0].cliente_nome}</Text> : null}
          {obs.map((o: any) => (
            <View key={o.ob_id} style={{ gap: 4, paddingVertical: 6, borderTopWidth: 1, borderTopColor: colors.divider }} testID={`crm-obrig-${o.chave}`}>
              <View style={cs.row}>
                <Text style={[cs.t, { flex: 1 }]}>{o.nome}</Text>
                <View style={[cs.badge, { backgroundColor: ST[o.status].bg }]}><Text style={[cs.badgeT, { color: ST[o.status].fg }]}>{o.confirmado_serpro && o.status === "feito" ? "Confirmado no Serpro" : ST[o.status].t}</Text></View>
              </View>
              <Text style={cs.p}>Vence {o.vencimento_br}{o.feito_em_br ? ` · marcada em ${o.feito_em_br}` : ""}{o.responsavel_nome ? ` · ${o.responsavel_nome}` : ""}{o.integra ? " · dá para conferir no Integra Contador" : ""}</Text>
              {o.nota ? <Text style={cs.p}>Obs.: {o.nota}</Text> : null}
              {nota?.id === o.ob_id ? (
                <View style={{ gap: spacing.xs }}>
                  <TextInput testID="crm-obrig-nota-txt" value={nota.t} onChangeText={(t) => setNota({ id: o.ob_id, t })} maxLength={500} style={cs.input} placeholder="Ex.: cliente sem movimento no mês" placeholderTextColor={colors.muted} />
                  <Pressable testID="crm-obrig-nota-salvar" onPress={() => marcar(o.ob_id, { nota: nota.t })} style={[cs.chip, cs.chipOn]} accessibilityRole="button"><Text style={[cs.chipT, cs.chipTOn]}>Salvar observação</Text></Pressable>
                </View>
              ) : (
                <View style={cs.chips}>
                  {o.status === "feito" || o.status === "dispensado" ? <Pressable testID="crm-obrig-reabrir" onPress={() => marcar(o.ob_id, { status: "pendente" })} style={cs.chip} accessibilityRole="button"><Text style={cs.chipT}>Reabrir</Text></Pressable> : <>
                    <Pressable testID="crm-obrig-feito" onPress={() => marcar(o.ob_id, { status: "feito" })} style={[cs.chip, cs.chipOn]} accessibilityRole="button"><Text style={[cs.chipT, cs.chipTOn]}>✓ Entregue / pago</Text></Pressable>
                    <Pressable testID="crm-obrig-dispensar" onPress={() => marcar(o.ob_id, { status: "dispensado" })} style={cs.chip} accessibilityRole="button"><Text style={cs.chipT}>Não se aplica</Text></Pressable>
                  </>}
                  <Pressable testID="crm-obrig-nota" onPress={() => setNota({ id: o.ob_id, t: o.nota })} style={cs.chip} accessibilityRole="button"><Text style={cs.chipT}>Observação</Text></Pressable>
                </View>
              )}
            </View>
          ))}
        </View>
      ))}
      <Text style={cs.p}>Prazos pelo calendário geral (dia útil ajustado). Confira regras próprias do cliente e do município.</Text>
    </View>
  );
}
