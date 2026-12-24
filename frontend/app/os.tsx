import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { Dica } from "@/src/components/ui/Dica";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "@/src/components/office/crm/estilo";
import { parseNum } from "@/src/utils/numero";
import { imprimirCupom } from "@/src/utils/cupom";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { enfileirar, onSincronizou, semRede, SyncStatusBanner } from "@/src/utils/filaOffline";
import { useEffect } from "react";

const num = (t: string) => parseNum(t);
const ST: Record<string, [string, string]> = { aberta: ["Com o funcionário", colors.warning], realizada: ["Aguardando conferência (ou cobre no PDV)", colors.brandPrimary], liberada: ["Cobrança liberada", colors.success],
  faturada: ["Paga no caixa", colors.success], liberando: ["Liberando...", colors.muted], faturando: ["Sendo cobrada no caixa...", colors.muted], cancelada: ["Cancelada", colors.muted] };
const FILTROS: [string, string][] = [["", "Todas"], ["aberta", "Com o funcionário"], ["realizada", "Para conferir"], ["liberada", "Liberadas"], ["faturada", "Pagas no caixa"]];

/** Ordens de serviço: indica quem realiza, o funcionário dá o ok no app e a empresa confere antes de cobrar. Relatório de pendentes e ranking do mês. */
export default function OrdensServico() {
  const [aba, setAba] = useState<"os" | "rel">("os");
  const [d, setD] = useState<any>(null);
  const [rel, setRel] = useState<any>(null);
  const { filtro: filtroIni } = useLocalSearchParams<{ filtro?: string }>();
  const [filtro, setFiltro] = useState(FILTROS.some(([k]) => k === filtroIni) ? String(filtroIni) : "");
  const [novo, setNovo] = useState<any>(null);
  const router = useRouter();
  const [clientes, setClientes] = useState<any[]>([]);
  useEffect(() => { if (novo && !clientes.length) api<any[]>("/office/clients").then((x) => setClientes(Array.isArray(x) ? x : [])).catch(() => {}); }, [novo, clientes.length]);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [obs, setObs] = useState<Record<string, string>>({});
  const [mes, setMes] = useState(() => { const h = new Date(); return `${h.getFullYear()}-${String(h.getMonth() + 1).padStart(2, "0")}`; });
  const [cat, setCat] = useState<any[]>([]);
  const [buscaP, setBuscaP] = useState("");
  const load = useCallback(() => {
    const k = `os_lista_${filtro}`;
    api<any>(`/office/os${filtro ? `?status=${filtro}` : ""}`).then((r) => { setD(r); AsyncStorage.setItem(k, JSON.stringify(r)).catch(() => {}); })
      .catch((e) => (semRede(e) ? AsyncStorage.getItem(k).then((v) => v && setD(JSON.parse(v))) : setMsg({ ok: false, t: msgErro(e) })));  // sem internet: última lista guardada
    api<any>(`/office/os/relatorio?mes=${mes}`).then(setRel).catch(() => {});
    api<any>("/office/gestao/estoque").then((r) => { setCat(r.itens || []); AsyncStorage.setItem("pdv_catalogo", JSON.stringify(r.itens || [])).catch(() => {}); })
      .catch(() => AsyncStorage.getItem("pdv_catalogo").then((v) => v && setCat(JSON.parse(v))).catch(() => {}));
  }, [filtro, mes]);
  const mudarMes = (n: number) => { const [y, m] = mes.split("-").map(Number); const d0 = new Date(y, m - 1 + n, 1); setMes(`${d0.getFullYear()}-${String(d0.getMonth() + 1).padStart(2, "0")}`); };
  useFocusEffect(load);
  useEffect(() => onSincronizou(load), [load]);
  const [busy, setBusy] = useState(false);  // toque duplo não cobra duas vezes
  const run = async (f: () => Promise<any>, ok: string) => { if (busy) return; setBusy(true); setMsg(null); try { await f(); setMsg({ ok: true, t: ok }); load(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); } };
  const criar = async () => {
    const corpo = { cliente: novo.cliente, descricao: novo.descricao, valor: num(novo.valor), func_id: novo.func_id, client_uuid: novo.uuid, pecas: novo.pecas.map((p: any) => ({ item_id: p.item_id, qtd: p.qtd })) };
    setMsg(null);
    try { await api("/office/os", { method: "POST", body: JSON.stringify(corpo) }); setNovo(null); setMsg({ ok: true, t: "OS aberta: o funcionário foi avisado no app." }); load(); }
    catch (e) {
      if (semRede(e)) { await enfileirar("OS", "/office/os", corpo); setNovo(null); setMsg({ ok: true, t: "Sem internet: a OS foi guardada e será aberta sozinha quando a conexão voltar." }); }
      else setMsg({ ok: false, t: msgErro(e) });
    }
  };
  const addPeca = (i: any) => { setBuscaP(""); setNovo((n: any) => { const k = n.pecas.findIndex((p: any) => p.item_id === i.item_id); const pecas = [...n.pecas]; if (k >= 0) pecas[k] = { ...pecas[k], qtd: pecas[k].qtd + 1 }; else pecas.push({ item_id: i.item_id, nome: i.nome, preco: Number(i.preco || 0), qtd: 1 }); return { ...n, pecas }; }); };
  const acao = (o: any, a: string, extra: any = {}) => run(() => api(`/office/os/${o.os_id}`, { method: "PATCH", body: JSON.stringify({ acao: a, obs: obs[o.os_id] || "", ...extra }) }),
    a === "liberar" ? "Conferida: a cobrança entrou em “a receber” no Financeiro." : a === "devolver" ? "Devolvida ao funcionário." : a === "cancelar" ? "OS cancelada." : "Responsável trocado.");
  return (
    <View style={s.root}>
      <ScreenHeader title="Ordens de serviço" />
      <ScrollView contentContainerStyle={s.body} keyboardShouldPersistTaps="handled">
        <Dica rotulo="Como funciona a OS" testID="os-dica" t="Abra a OS com o cliente, o serviço e o funcionário que vai fazer. Peças do estoque saem só quando a OS é concluída. O funcionário dá o ok no app dele, a empresa confere e libera a cobrança, que vai direto para o caixa do PDV. No Relatório você vê as pendentes e o valor feito por funcionário em cada mês." />
        <View style={s.row}>
          {([["os", "Ordens"], ["rel", "Relatório"]] as const).map(([k, t]) => (
            <Pressable key={k} testID={`os-aba-${k}`} onPress={() => setAba(k)} style={[s.chip, aba === k && s.chipOn]}><Text style={[s.chipT, aba === k && s.chipTOn]}>{t}</Text></Pressable>
          ))}
        </View>
        <SyncStatusBanner />
        {msg ? <Text style={msg.ok ? s.ok : s.err} testID="os-msg">{msg.t}</Text> : null}
        {aba === "rel" ? (!rel ? <ActivityIndicator color={colors.brandPrimary} /> : (
          <View style={{ gap: spacing.md }} testID="os-relatorio">
            <View style={s.card}>
              <Text style={s.h}>Pendentes agora</Text>
              <Text style={s.t} testID="os-rel-pend">{rel.aguardando_funcionario} com o funcionário · {rel.aguardando_conferencia} para conferir</Text>
              {rel.pendentes.map((o: any) => <Text key={o.os_id} style={s.p}>Nº {o.numero} · {o.cliente} · {o.func_nome} · {(ST[o.status] || [o.status])[0]}</Text>)}
            </View>
            <View style={s.card}>
              <View style={[s.row, { alignItems: "center" }]}>
                <Pressable testID="os-mes-ant" onPress={() => mudarMes(-1)} style={[s.chip, { minWidth: 48, alignItems: "center" }]}><Text style={s.chipT}>‹</Text></Pressable>
                <Text style={[s.h, { flex: 1, textAlign: "center" }]} testID="os-mes">{rel.mes.split("-").reverse().join("/")}</Text>
                <Pressable testID="os-mes-prox" onPress={() => mudarMes(1)} style={[s.chip, { minWidth: 48, alignItems: "center" }]}><Text style={s.chipT}>›</Text></Pressable>
              </View>
              <Text style={s.h}>Quem mais realizou serviços no mês · faturado {money(rel.faturado_total)}</Text>
              {!rel.ranking.length ? <Text style={s.p}>Nenhum serviço realizado neste mês ainda.</Text> : rel.ranking.map((r: any, i: number) => (
                <Text key={r.func_id} style={i === 0 ? s.t : s.p} testID={`os-rank-${i}`}>{i + 1}º {r.nome}: {r.servicos} serviço(s) · {money(r.valor)} em serviços · faturado {money(r.faturado)}</Text>
              ))}
            </View>
          </View>
        )) : (<>
          {novo ? (
            <View style={s.card} testID="os-form">
              <Text style={s.h}>Nova ordem de serviço</Text>
              <Text style={s.lb}>Cliente</Text>
              <TextInput testID="os-cliente" style={s.in} value={novo.cliente} onChangeText={(v) => setNovo({ ...novo, cliente: v })} placeholder="Nome do cliente" placeholderTextColor={colors.muted} />
              {novo.cliente.trim().length >= 2 ? clientes.filter((c) => String(c.name || "").toLowerCase().includes(novo.cliente.trim().toLowerCase()) && c.name !== novo.cliente).slice(0, 4).map((c) => (
                <Pressable key={c.client_id} testID={`os-cliente-sug-${c.client_id}`} onPress={() => setNovo({ ...novo, cliente: c.name })} style={s.chip}><Text style={s.chipT}>{c.name}</Text></Pressable>
              )) : null}
              <Text style={s.lb}>Serviço a realizar</Text>
              <TextInput testID="os-descricao" style={[s.in, { minHeight: 80 }]} multiline value={novo.descricao} onChangeText={(v) => setNovo({ ...novo, descricao: v })} placeholder="Ex.: troca do motor do portão" placeholderTextColor={colors.muted} />
              <Text style={s.lb}>Valor do serviço (R$)</Text>
              <TextInput testID="os-valor" style={s.in} value={novo.valor} onChangeText={(v) => setNovo({ ...novo, valor: v })} placeholder="Valor do serviço (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
              <Text style={s.p}>Peças do estoque (opcional; saem do estoque quando a OS for cobrada):</Text>
              <TextInput testID="os-peca-busca" style={s.in} value={buscaP} onChangeText={setBuscaP} placeholder="Buscar peça pelo nome ou código" placeholderTextColor={colors.muted} />
              {buscaP.trim().length >= 2 ? cat.filter((i) => i.nome.toLowerCase().includes(buscaP.toLowerCase()) || i.codigo_barras === buscaP.trim() || i.sku === buscaP.trim()).slice(0, 6).map((i) => (
                <Pressable key={i.item_id} testID={`os-peca-add-${i.item_id}`} onPress={() => addPeca(i)} style={s.chip}><Text style={s.chipT}>+ {i.nome} · {money(i.preco)} · saldo {i.saldo}</Text></Pressable>
              )) : null}
              {novo.pecas.map((p: any, k: number) => (
                <View key={p.item_id} style={[s.row, { alignItems: "center" }]} testID={`os-peca-${p.item_id}`}>
                  <Text style={[s.t, { flex: 1 }]} numberOfLines={2}>{p.qtd} x {p.nome} · {money(p.preco * p.qtd)}</Text>
                  <Pressable testID={`os-peca-menos-${p.item_id}`} onPress={() => setNovo({ ...novo, pecas: novo.pecas.flatMap((x: any, i: number) => (i !== k ? [x] : x.qtd > 1 ? [{ ...x, qtd: x.qtd - 1 }] : [])) })} style={s.chip}><Text style={s.chipT}>−</Text></Pressable>
                </View>
              ))}
              {novo.pecas.length ? <Text style={s.t} testID="os-total">Total: {money(num(novo.valor) + novo.pecas.reduce((t: number, p: any) => t + p.preco * p.qtd, 0))}</Text> : null}
              <Text style={s.p}>Quem vai realizar:</Text>
              <View style={s.row}>
                {(d?.funcionarios || []).map((f: any) => (
                  <Pressable key={f.func_id} testID={`os-func-${f.func_id}`} onPress={() => setNovo({ ...novo, func_id: f.func_id })} style={[s.chip, novo.func_id === f.func_id && s.chipOn]}><Text style={[s.chipT, novo.func_id === f.func_id && s.chipTOn]}>{f.nome}</Text></Pressable>
                ))}
              </View>
              {!d?.funcionarios?.length ? (
                <Pressable testID="os-ir-folha" onPress={() => router.push("/escritorio" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Cadastrar funcionários na Folha</Text></Pressable>
              ) : null}
              {!novo.func_id || novo.cliente.trim().length < 2 || novo.descricao.trim().length < 2 ? (
                <Text style={s.p} testID="os-falta">Falta: {[novo.cliente.trim().length < 2 && "cliente", novo.descricao.trim().length < 2 && "serviço", !novo.func_id && "quem vai realizar"].filter(Boolean).join(", ")}.</Text>
              ) : null}
              <Pressable testID="os-salvar" disabled={!novo.func_id || novo.cliente.length < 2 || novo.descricao.length < 2} onPress={criar} style={[s.btnOn, (!novo.func_id || novo.cliente.length < 2 || novo.descricao.length < 2) && { opacity: 0.5 }]}><Text style={s.btnOnT}>Abrir OS</Text></Pressable>
              <Pressable testID="os-form-cancelar" onPress={() => setNovo(null)} style={s.btn}><Text style={s.btnT}>Cancelar</Text></Pressable>
            </View>
          ) : <Pressable testID="os-nova" onPress={() => setNovo({ cliente: "", descricao: "", valor: "", func_id: "", pecas: [], uuid: `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}` })} style={s.btnOn}><Text style={s.btnOnT}>+ Nova ordem de serviço</Text></Pressable>}
          <View style={s.row}>
            {FILTROS.map(([k, t]) => <Pressable key={k} testID={`os-filtro-${k || "todas"}`} onPress={() => setFiltro(k)} style={[s.chip, filtro === k && s.chipOn]}><Text style={[s.chipT, filtro === k && s.chipTOn]}>{t}</Text></Pressable>)}
          </View>
          {!d ? <ActivityIndicator color={colors.brandPrimary} /> : !d.os.length ? (
            <View style={[s.card, { alignItems: "center" }]} testID="os-vazio">
              <Text style={s.t}>Nenhuma OS {filtro ? "com esse filtro" : "ainda"}</Text>
              <Text style={[s.p, { textAlign: "center" }]}>{filtro ? "Toque em Todas para ver as outras." : "Toque em + Nova ordem de serviço para abrir a primeira."}</Text>
            </View>
          ) : d.os.map((o: any) => (
            <View key={o.os_id} style={s.card} testID={`os-${o.os_id}`}>
              <Text style={s.t}>Nº {o.numero} · {o.cliente} · {money(Number(o.valor_cobrado ?? (Number(o.valor || 0) + Number(o.total_pecas || 0))))}</Text>
              {o.pecas?.length ? <Text style={s.p}>Peças: {o.pecas.map((p: any) => `${p.qtd} ${p.nome}`).join(", ")}</Text> : null}
              <Pressable testID={`os-imprimir-${o.os_id}`} onPress={() => imprimirCupom(`Ordem de serviço nº ${o.numero}`, [`Cliente: ${o.cliente}`, `Responsável: ${o.func_nome}`, `Aberta: ${o.criada_em || ""}`, "", o.descricao, "",
                `Serviço: ${money(o.valor)}`, ...(o.pecas || []).map((p: any) => `${p.qtd} x ${p.nome} — ${money(p.subtotal)}`), `Total: ${money(Number(o.valor || 0) + Number(o.total_pecas || 0))}`, "", "Assinatura do cliente:", "", "______________________"], "").catch((e) => setMsg({ ok: false, t: msgErro(e) }))}
                style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>Imprimir OS</Text></Pressable>
              <Text style={s.p}>{o.descricao}</Text>
              <Text style={[s.p, { color: (ST[o.status] || ["", colors.muted])[1], fontWeight: "800" }]} testID={`os-status-${o.os_id}`}>{(ST[o.status] || [o.status])[0]} · {o.func_nome}{o.realizada_em ? ` · ok em ${o.realizada_em}` : ""}</Text>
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
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl * 2, maxWidth: "100%", width: "100%", alignSelf: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.divider, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lb: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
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
