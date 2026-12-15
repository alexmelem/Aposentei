import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { cs } from "./crm/estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const SEMANA = ["D", "S", "T", "Q", "Q", "S", "S"];
const COR: Record<string, string> = { vencido: colors.error, urgente: colors.warning, atencao: colors.brandSecondary, tranquilo: colors.brandPrimary, feito: colors.success };
const LEGENDA: [string, string][] = [["vencido", "Vencido"], ["urgente", "Até 3 dias"], ["atencao", "Até 7 dias"], ["tranquilo", "Mais de 7 dias"], ["feito", "Feito"]];
const ORDEM = ["vencido", "urgente", "atencao", "tranquilo", "feito"];
const somaMes = (mes: string, n: number) => { const [a, m] = mes.split("-").map(Number); const d = new Date(a, m - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };

/** Calendário do mês com os prazos criados a partir do DJEN, coloridos pela urgência. */
export function DjenCalendario() {
  const [mes, setMes] = useState("");
  const [d, setD] = useState<any>(null);
  const [dia, setDia] = useState<string | null>(null);
  const [salvando, setSalvando] = useState<string | null>(null);
  const [erro, setErro] = useState<{ id: string; t: string } | null>(null);
  const load = useCallback(() => api<any>(`/office/djen/prazos${mes ? `?mes=${mes}` : ""}`).then(setD).catch(() => setD({ mes: mes || "", prazos: [] })), [mes]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const marcar = async (p: any) => {
    setSalvando(p.tarefa_id); setErro(null);
    try {
      await api(`/office/djen/prazos/${p.tarefa_id}/feito`, { method: "POST", body: JSON.stringify({ feito: !p.feito }) });
      await load();
    } catch {
      setErro({ id: p.tarefa_id, t: "Não deu para salvar. Confira a internet e tente de novo." });
    } finally { setSalvando(null); }
  };
  if (!d?.mes) return <ActivityIndicator color={colors.brandPrimary} />;
  const [ano, m] = d.mes.split("-").map(Number);
  const inicio = new Date(ano, m - 1, 1).getDay();
  const dias = new Date(ano, m, 0).getDate();
  const porDia: Record<string, any[]> = {};
  d.prazos.forEach((p: any) => { (porDia[p.dia] ||= []).push(p); });
  const celulas = [...Array(inicio).fill(null), ...Array.from({ length: dias }, (_, i) => i + 1)];
  const iso = (n: number) => `${d.mes}-${String(n).padStart(2, "0")}`;
  const hojeIso = new Date().toISOString().slice(0, 10);
  const doDia = dia ? porDia[dia] || [] : [];
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="djen-calendario">
      <View style={[cs.row, { justifyContent: "space-between" }]}>
        <Pressable testID="djen-cal-ant" onPress={() => { setDia(null); setMes(somaMes(d.mes, -1)); }} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Mês anterior">
          <MaterialCommunityIcons name="chevron-left" size={26} color={colors.onSurface} />
        </Pressable>
        <Text style={cs.nome}>Prazos do DJEN · {MESES[m - 1]} de {ano}</Text>
        <Pressable testID="djen-cal-prox" onPress={() => { setDia(null); setMes(somaMes(d.mes, 1)); }} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Próximo mês">
          <MaterialCommunityIcons name="chevron-right" size={26} color={colors.onSurface} />
        </Pressable>
      </View>
      <View style={{ flexDirection: "row" }}>{SEMANA.map((x, i) => <Text key={i} style={[cs.label, { flex: 1, textAlign: "center" }]}>{x}</Text>)}</View>
      <View style={{ flexDirection: "row", flexWrap: "wrap" }}>
        {celulas.map((n, i) => {
          if (!n) return <View key={`v${i}`} style={{ width: `${100 / 7}%`, aspectRatio: 1 }} />;
          const lista = porDia[iso(n)] || [];
          const pior = lista.map((p) => p.urgencia).sort((a, b) => ORDEM.indexOf(a) - ORDEM.indexOf(b))[0];
          const sel = dia === iso(n);
          return (
            <Pressable key={n} testID={`djen-cal-${n}`} onPress={() => setDia(sel ? null : iso(n))} accessibilityLabel={`Dia ${n}${lista.length ? `, ${lista.length} prazo(s)` : ""}`}
              style={{ width: `${100 / 7}%`, aspectRatio: 1, padding: 2 }}>
              <View style={{ flex: 1, alignItems: "center", justifyContent: "center", borderRadius: radius.sm, backgroundColor: pior ? COR[pior] : "transparent",
                borderWidth: sel || iso(n) === hojeIso ? 2 : 0, borderColor: colors.onSurface }}>
                <Text style={{ fontSize: fontSize.sm, fontWeight: pior ? "800" : "500", color: pior ? colors.onBrandPrimary : colors.onSurface }}>{n}</Text>
                {lista.length > 1 ? <Text style={{ fontSize: 10, color: colors.onBrandPrimary, fontWeight: "700" }}>{lista.length}</Text> : null}
              </View>
            </Pressable>
          );
        })}
      </View>
      <View style={[cs.row, { flexWrap: "wrap", gap: spacing.sm }]}>
        {LEGENDA.map(([k, t]) => <View key={k} style={cs.row}><View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: COR[k] }} /><Text style={cs.label}>{t}</Text></View>)}
      </View>
      {!d.prazos.length ? <Text style={cs.p}>Nenhum prazo do DJEN neste mês. Os prazos aparecem aqui depois que você confirma o vencimento de uma publicação.</Text> : null}
      {dia && doDia.length ? <Text style={cs.label}>Toque em “Marcar como feito” para concluir o prazo.</Text> : null}
      {doDia.map((p) => (
        <View key={p.tarefa_id} style={[cs.card, { borderLeftWidth: 6, borderLeftColor: COR[p.urgencia], gap: spacing.xs }]} testID={`djen-cal-item-${p.tarefa_id}`}>
          <Text style={[cs.nome, p.feito && { textDecorationLine: "line-through" }]}>{p.titulo}</Text>
          <Text style={cs.p}>{p.feito ? "Feito" : p.faltam < 0 ? `Venceu há ${-p.faltam} dia(s)` : p.faltam === 0 ? "Vence hoje" : `Faltam ${p.faltam} dia(s)`} · veja em CRM &gt; Acompanhamento</Text>
          <View style={cs.row} testID={`djen-cal-resp-${p.tarefa_id}`}>
            <MaterialCommunityIcons name="account-tie" size={18} color={colors.muted} />
            <Text style={[cs.p, { flex: 1 }]}>Responsável: <Text style={{ fontWeight: "700", color: colors.onSurface }}>{p.responsavel_nome}</Text></Text>
          </View>
          {p.feito && p.feito_por_nome ? (
            <View style={cs.row} testID={`djen-cal-feitopor-${p.tarefa_id}`}>
              <MaterialCommunityIcons name="check-decagram" size={18} color={colors.success} />
              <Text style={[cs.p, { flex: 1 }]}>Feito por <Text style={{ fontWeight: "700", color: colors.onSurface }}>{p.feito_por_nome}</Text>{p.feito_em ? ` em ${p.feito_em.split("-").reverse().join("/")}` : ""}</Text>
            </View>
          ) : null}
          {erro && salvando === null && erro.id === p.tarefa_id ? <Text style={[cs.p, { color: colors.error }]}>{erro.t}</Text> : null}
          <BotaoAcao testID={`djen-cal-feito-${p.tarefa_id}`} title={p.feito ? "Desfazer" : "Marcar como feito"} icon={p.feito ? "undo" : "check-circle"}
            loading={salvando === p.tarefa_id} disabled={!!salvando} onPress={() => marcar(p)} />
        </View>
      ))}
    </View>
  );
}
