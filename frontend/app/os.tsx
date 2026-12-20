import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "@/src/components/office/crm/estilo";
import { parseNum } from "@/src/utils/numero";

const num = (t: string) => parseNum(t);
const ST: Record<string, [string, string]> = { aberta: ["Com o funcionário", colors.warning], realizada: ["Aguardando conferência", colors.brandPrimary], liberada: ["Cobrança liberada", colors.success], cancelada: ["Cancelada", colors.muted] };
const FILTROS: [string, string][] = [["", "Todas"], ["aberta", "Com o funcionário"], ["realizada", "Para conferir"], ["liberada", "Liberadas"]];

/** Ordens de serviço: indica quem realiza, o funcionário dá o ok no app e a empresa confere antes de cobrar. Relatório de pendentes e ranking do mês. */
export default function OrdensServico() {
  const [aba, setAba] = useState<"os" | "rel">("os");
  const [d, setD] = useState<any>(null);
  const [rel, setRel] = useState<any>(null);
  const [filtro, setFiltro] = useState("");
  const [novo, setNovo] = useState<any>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [obs, setObs] = useState<Record<string, string>>({});
  const load = useCallback(() => {
    api<any>(`/office/os${filtro ? `?status=${filtro}` : ""}`).then(setD).catch((e) => setMsg({ ok: false, t: msgErro(e) }));
    api<any>("/office/os/relatorio").then(setRel).catch(() => {});
  }, [filtro]);
  useFocusEffect(load);
  const [busy, setBusy] = useState(false);  // toque duplo não cobra duas vezes
  const run = async (f: () => Promise<any>, ok: string) => { if (busy) return; setBusy(true); setMsg(null); try { await f(); setMsg({ ok: true, t: ok }); load(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); } };
  const criar = () => run(() => api("/office/os", { method: "POST", body: JSON.stringify({ cliente: novo.cliente, descricao: novo.descricao, valor: num(novo.valor), func_id: novo.func_id }) }).then(() => setNovo(null)), "OS aberta: o funcionário foi avisado no app.");
  const acao = (o: any, a: string, extra: any = {}) => run(() => api(`/office/os/${o.os_id}`, { method: "PATCH", body: JSON.stringify({ acao: a, obs: obs[o.os_id] || "", ...extra }) }),
    a === "liberar" ? "Conferida: a cobrança entrou em “a receber” no Financeiro." : a === "devolver" ? "Devolvida ao funcionário." : a === "cancelar" ? "OS cancelada." : "Responsável trocado.");
  return (
    <View style={s.root}>
      <ScreenHeader title="Ordens de serviço" />
      <ScrollView contentContainerStyle={s.body} keyboardShouldPersistTaps="handled">
        <View style={s.row}>
          {([["os", "Ordens"], ["rel", "Relatório"]] as const).map(([k, t]) => (
            <Pressable key={k} testID={`os-aba-${k}`} onPress={() => setAba(k)} style={[s.chip, aba === k && s.chipOn]}><Text style={[s.chipT, aba === k && s.chipTOn]}>{t}</Text></Pressable>
          ))}
        </View>
        {msg ? <Text style={msg.ok ? s.ok : s.err} testID="os-msg">{msg.t}</Text> : null}
        {aba === "rel" ? (!rel ? <ActivityIndicator color={colors.brandPrimary} /> : (
          <View style={{ gap: spacing.md }} testID="os-relatorio">
            <View style={s.card}>
              <Text style={s.h}>Pendentes agora</Text>
              <Text style={s.t} testID="os-rel-pend">{rel.aguardando_funcionario} com o funcionário · {rel.aguardando_conferencia} para conferir</Text>
              {rel.pendentes.map((o: any) => <Text key={o.os_id} style={s.p}>Nº {o.numero} · {o.cliente} · {o.func_nome} · {ST[o.status][0]}</Text>)}
            </View>
            <View style={s.card}>
              <Text style={s.h}>Quem mais realizou serviços em {rel.mes.split("-").reverse().join("/")}</Text>
              {!rel.ranking.length ? <Text style={s.p}>Nenhum serviço realizado neste mês ainda.</Text> : rel.ranking.map((r: any, i: number) => (
                <Text key={r.func_id} style={i === 0 ? s.t : s.p} testID={`os-rank-${i}`}>{i + 1}º {r.nome}: {r.servicos} serviço(s) · {money(r.valor)}</Text>
              ))}
            </View>
          </View>
        )) : (<>
          {novo ? (
            <View style={s.card} testID="os-form">
              <Text style={s.h}>Nova ordem de serviço</Text>
              <TextInput testID="os-cliente" style={s.in} value={novo.cliente} onChangeText={(v) => setNovo({ ...novo, cliente: v })} placeholder="Cliente" placeholderTextColor={colors.muted} />
              <TextInput testID="os-descricao" style={[s.in, { minHeight: 80 }]} multiline value={novo.descricao} onChangeText={(v) => setNovo({ ...novo, descricao: v })} placeholder="Serviço a realizar" placeholderTextColor={colors.muted} />
              <TextInput testID="os-valor" style={s.in} value={novo.valor} onChangeText={(v) => setNovo({ ...novo, valor: v })} placeholder="Valor do serviço (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
              <Text style={s.p}>Quem vai realizar:</Text>
              <View style={s.row}>
                {(d?.funcionarios || []).map((f: any) => (
                  <Pressable key={f.func_id} testID={`os-func-${f.func_id}`} onPress={() => setNovo({ ...novo, func_id: f.func_id })} style={[s.chip, novo.func_id === f.func_id && s.chipOn]}><Text style={[s.chipT, novo.func_id === f.func_id && s.chipTOn]}>{f.nome}</Text></Pressable>
                ))}
              </View>
              {!d?.funcionarios?.length ? <Text style={s.p}>Cadastre os funcionários na Folha para indicar quem realiza.</Text> : null}
              <Pressable testID="os-salvar" disabled={!novo.func_id || novo.cliente.length < 2 || novo.descricao.length < 2} onPress={criar} style={[s.btnOn, (!novo.func_id || novo.cliente.length < 2 || novo.descricao.length < 2) && { opacity: 0.5 }]}><Text style={s.btnOnT}>Abrir OS</Text></Pressable>
              <Pressable onPress={() => setNovo(null)} style={s.btn}><Text style={s.btnT}>Cancelar</Text></Pressable>
            </View>
          ) : <Pressable testID="os-nova" onPress={() => setNovo({ cliente: "", descricao: "", valor: "", func_id: "" })} style={s.btnOn}><Text style={s.btnOnT}>+ Nova ordem de serviço</Text></Pressable>}
          <View style={s.row}>
            {FILTROS.map(([k, t]) => <Pressable key={k} testID={`os-filtro-${k || "todas"}`} onPress={() => setFiltro(k)} style={[s.chip, filtro === k && s.chipOn]}><Text style={[s.chipT, filtro === k && s.chipTOn]}>{t}</Text></Pressable>)}
          </View>
          {!d ? <ActivityIndicator color={colors.brandPrimary} /> : !d.os.length ? <Text style={s.p}>Nenhuma OS aqui.</Text> : d.os.map((o: any) => (
            <View key={o.os_id} style={s.card} testID={`os-${o.os_id}`}>
              <Text style={s.t}>Nº {o.numero} · {o.cliente} · {money(o.valor)}</Text>
              <Text style={s.p}>{o.descricao}</Text>
              <Text style={[s.p, { color: ST[o.status][1], fontWeight: "800" }]} testID={`os-status-${o.os_id}`}>{ST[o.status][0]} · {o.func_nome}{o.realizada_em ? ` · ok em ${o.realizada_em}` : ""}</Text>
              {o.obs_funcionario ? <Text style={s.p}>Funcionário: “{o.obs_funcionario}”</Text> : null}
              {o.status === "realizada" ? (<>
                <TextInput testID={`os-obs-${o.os_id}`} style={s.in} value={obs[o.os_id] || ""} onChangeText={(v) => setObs({ ...obs, [o.os_id]: v })} placeholder="Observação (opcional; motivo se devolver)" placeholderTextColor={colors.muted} />
                <View style={s.row}>
                  <Pressable testID={`os-liberar-${o.os_id}`} disabled={busy} onPress={() => acao(o, "liberar")} style={[s.chip, s.chipOn, busy && { opacity: 0.5 }]}><Text style={[s.chipT, s.chipTOn]}>Conferido: liberar cobrança</Text></Pressable>
                  <Pressable testID={`os-devolver-${o.os_id}`} onPress={() => acao(o, "devolver")} style={s.chip}><Text style={s.chipT}>Devolver ao funcionário</Text></Pressable>
                </View>
              </>) : null}
              {o.status === "aberta" ? (
                <View style={s.row}>
                  {(d.funcionarios || []).filter((f: any) => f.func_id !== o.func_id).map((f: any) => (
                    <Pressable key={f.func_id} testID={`os-trocar-${o.os_id}-${f.func_id}`} onPress={() => acao(o, "trocar", { func_id: f.func_id })} style={s.chip}><Text style={s.chipT}>Passar para {f.nome}</Text></Pressable>
                  ))}
                  <Pressable testID={`os-cancelar-${o.os_id}`} onPress={() => (obs[`c${o.os_id}`] ? acao(o, "cancelar") : setObs({ ...obs, [`c${o.os_id}`]: "1" }))} style={s.chip}><Text style={[s.chipT, { color: colors.error }]}>{obs[`c${o.os_id}`] ? "Confirmar cancelamento" : "Cancelar"}</Text></Pressable>
                </View>
              ) : null}
            </View>
          ))}
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl * 2, maxWidth: 760, width: "100%", alignSelf: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.divider, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.divider, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  row: { flexDirection: "row", gap: spacing.xs, flexWrap: "wrap" },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.divider, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  chipTOn: { color: colors.onBrandPrimary },
  btn: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  btnOn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
});
