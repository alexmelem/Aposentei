import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, Switch, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Folha, Opcoes } from "./Folha";
import { cs, seloPrazo, TERMOS_PADRAO, type OnTermos } from "./estilo";

const DIAS: [string, string][] = [["0", "Hoje"], ["1", "Amanhã"], ["2", "Em 2 dias"], ["7", "Em 7 dias"], ["outro", "Outra data"]];
const pad = (n: number) => String(n).padStart(2, "0");

/** Prazos e tarefas da equipe por categoria, com lembrete no app e por e-mail. */
export function CrmTarefas({ wide, onFab, onTermos }: { wide: boolean; onFab?: (a: { label: string; onPress: () => void } | null) => void; onTermos?: OnTermos }) {
  const [d, setD] = useState<any>(null);
  const [cat, setCat] = useState("todas");
  const [verFeitas, setVerFeitas] = useState(false);
  const [nova, setNova] = useState(false);
  const [clientes, setClientes] = useState<any[]>([]);
  const [f, setF] = useState({ titulo: "", categoria: "peticao", client_id: "", processo: "", responsavel: "", dia: "0", data: "", hora: "18:00", email: true });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>("/office/crm/tarefas").then((r) => { setD(r); setErr(null); if (r.termos) onTermos?.(r.termos); }).catch((e) => setErr(msgErro(e))), [onTermos]);
  const T = d?.termos || TERMOS_PADRAO;
  useEffect(() => { load(); }, [load]);
  const abrirNova = useCallback(() => { setNova(true); api<any>("/office/crm/funil").then((r) => setClientes(r.clientes)).catch(() => setClientes([])); }, []);
  useEffect(() => { onFab?.({ label: "Nova tarefa", onPress: abrirNova }); return () => onFab?.(null); }, [onFab, abrirNova]);

  const prazoIso = () => {
    const [h, m] = (f.hora.match(/^(\d{1,2}):?(\d{2})$/) || []).slice(1).map(Number);
    let dt: Date;
    if (f.dia === "outro") {
      const p = f.data.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
      if (!p) return null;
      dt = new Date(Number(p[3]), Number(p[2]) - 1, Number(p[1]));
    } else { dt = new Date(); dt.setDate(dt.getDate() + Number(f.dia)); }
    if (h === undefined || h > 23 || m > 59) return null;
    dt.setHours(h, m, 0, 0);
    return isNaN(dt.getTime()) ? null : dt.toISOString();
  };
  const criar = async () => {
    const prazo = prazoIso();
    if (!prazo) { setErr("Confira a data (dd/mm/aaaa) e a hora (hh:mm)."); return; }
    setBusy(true); setErr(null);
    try {
      await api("/office/crm/tarefas", { method: "POST", body: JSON.stringify({ titulo: f.titulo, categoria: f.categoria, client_id: f.client_id || null, processo: f.processo,
        responsavel: f.responsavel || null, prazo, lembrete_email: f.email }) });
      setNova(false); setF({ ...f, titulo: "", client_id: "", processo: "" }); load();
    } catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  const marcar = async (t: any) => {
    setD({ ...d, tarefas: d.tarefas.map((x: any) => (x.tarefa_id === t.tarefa_id ? { ...x, feito: !t.feito } : x)) });
    try { await api(`/office/crm/tarefas/${t.tarefa_id}`, { method: "PATCH", body: JSON.stringify({ feito: !t.feito }) }); load(); } catch (e) { setErr(msgErro(e)); load(); }
  };
  const apagar = async (t: any) => { try { await api(`/office/crm/tarefas/${t.tarefa_id}`, { method: "DELETE" }); load(); } catch (e) { setErr(msgErro(e)); } };

  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const lista = d.tarefas.filter((t: any) => (cat === "todas" || t.categoria === cat) && (verFeitas ? t.feito : !t.feito));
  const abertas = d.tarefas.filter((t: any) => !t.feito).length;

  return (
    <View style={{ gap: spacing.md }} testID="crm-tarefas">
      {d.atrasadas || d.hoje ? <View style={[cs.card, cs.row, { borderColor: colors.error, backgroundColor: "#FDECEA" }]} testID="crm-alerta-prazos">
        <MaterialCommunityIcons name="bell-alert-outline" size={24} color={colors.error} />
        <Text style={[cs.t, { flex: 1, color: colors.error, fontWeight: "700" }]}>{[d.atrasadas ? `${d.atrasadas} atrasada(s)` : "", d.hoje ? `${d.hoje} vence(m) hoje` : ""].filter(Boolean).join(" · ")}</Text>
      </View> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={cs.tabs}>
        {[{ key: "todas", label: "Todas", count: abertas }, ...d.categorias].map((c: any) => (
          <Pressable key={c.key} testID={`crm-cat-${c.key}`} onPress={() => setCat(c.key)} style={[cs.tab, cat === c.key && cs.tabOn]} accessibilityRole="tab" accessibilityState={{ selected: cat === c.key }}>
            <Text style={[cs.tabT, cat === c.key && cs.tabTOn]}>{c.label}</Text>
            <View style={[cs.count, cat === c.key && cs.countOn]}><Text style={cs.countT}>{c.count}</Text></View>
          </Pressable>
        ))}
      </ScrollView>
      <Opcoes itens={[["abertas", "Em aberto"], ["feitas", "Concluídas"]]} valor={verFeitas ? "feitas" : "abertas"} onMudar={(v) => setVerFeitas(v === "feitas")} prefixo="crm-tarefas-ver" />
      {err ? <Text style={cs.err}>{err}</Text> : null}
      <View style={wide ? { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm } : { gap: spacing.sm }}>
        {lista.length ? lista.map((t: any) => {
          const s = seloPrazo(t.prazo, t.feito);
          return (
            <View key={t.tarefa_id} style={[cs.card, wide && { width: "32%", minWidth: 300 }]} testID={`crm-tarefa-${t.tarefa_id}`}>
              <Pressable testID={`crm-tarefa-feito-${t.tarefa_id}`} onPress={() => marcar(t)} style={[cs.row, { alignItems: "flex-start", minHeight: 44 }]} accessibilityRole="checkbox" accessibilityState={{ checked: !!t.feito }}>
                <MaterialCommunityIcons name={t.feito ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={t.feito ? colors.success : colors.muted} />
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={[cs.nome, t.feito && { textDecorationLine: "line-through", color: colors.muted }]}>{t.titulo}</Text>
                  {t.cliente_nome ? <Text style={cs.p}>{t.cliente_nome}</Text> : null}
                  {t.processo ? <Text style={cs.p}>Proc. {t.processo}</Text> : null}
                </View>
              </Pressable>
              <View style={cs.row}>
                <MaterialCommunityIcons name="account-circle-outline" size={22} color={colors.muted} />
                <Text style={[cs.p, { flex: 1 }]} numberOfLines={1}>{t.responsavel_nome}</Text>
                <View style={[cs.badge, { backgroundColor: s.bg }]}>
                  <MaterialCommunityIcons name={s.icon as any} size={16} color={s.fg} />
                  <Text style={[cs.badgeT, { color: s.fg }]}>{s.t}</Text>
                </View>
              </View>
              {t.feito ? <Pressable testID={`crm-tarefa-apagar-${t.tarefa_id}`} onPress={() => apagar(t)} style={[cs.mover, { marginLeft: 0 }]} accessibilityRole="button">
                <MaterialCommunityIcons name="trash-can-outline" size={20} color={colors.error} /><Text style={[cs.moverT, { color: colors.error }]}>Remover</Text>
              </Pressable> : null}
            </View>
          );
        }) : <View style={cs.vazio}><Text style={cs.p}>{verFeitas ? "Nenhuma tarefa concluída." : "Nenhuma tarefa em aberto aqui."}</Text></View>}
      </View>
      {!onFab ? <Pressable testID="crm-nova-tarefa" style={cs.fab} onPress={abrirNova} accessibilityRole="button">
        <MaterialCommunityIcons name="plus" size={22} color={colors.accent} />
        <Text style={cs.fabT}>Nova tarefa</Text>
      </Pressable> : null}
      <Folha visivel={nova} titulo="Nova tarefa" sub="Prazo com lembrete para o responsável" onFechar={() => setNova(false)} testID="crm-tarefa-form">
        <View style={cs.card}>
          <Text style={cs.label}>O que fazer</Text>
          <TextInput testID="crm-tarefa-titulo" style={cs.input} value={f.titulo} onChangeText={(v) => setF({ ...f, titulo: v })} placeholder={T.tarefa_ex} placeholderTextColor={colors.muted} />
          <Text style={cs.label}>Tipo</Text>
          <Opcoes itens={d.categorias.map((c: any) => [c.key, c.label])} valor={f.categoria} onMudar={(v) => setF({ ...f, categoria: v })} prefixo="crm-tarefa-cat" />
          <Text style={cs.label}>Prazo</Text>
          <Opcoes itens={DIAS} valor={f.dia} onMudar={(v) => setF({ ...f, dia: v, data: v === "outro" && !f.data ? (() => { const x = new Date(); return `${pad(x.getDate())}/${pad(x.getMonth() + 1)}/${x.getFullYear()}`; })() : f.data })} prefixo="crm-tarefa-dia" />
          <View style={cs.row}>
            {f.dia === "outro" ? <TextInput testID="crm-tarefa-data" style={[cs.input, { flex: 2 }]} value={f.data} onChangeText={(v) => setF({ ...f, data: v })} placeholder="dd/mm/aaaa" keyboardType="numbers-and-punctuation" placeholderTextColor={colors.muted} /> : null}
            <TextInput testID="crm-tarefa-hora" style={[cs.input, { flex: 1 }]} value={f.hora} onChangeText={(v) => setF({ ...f, hora: v })} placeholder="hh:mm" keyboardType="numbers-and-punctuation" placeholderTextColor={colors.muted} />
          </View>
          {clientes.length ? <>
            <Text style={cs.label}>{T.pessoa} (opcional)</Text>
            <Opcoes itens={[["", "Nenhum"], ...clientes.slice(0, 30).map((c: any) => [c.client_id, c.name] as [string, string])]} valor={f.client_id}
              onMudar={(v) => setF({ ...f, client_id: v, processo: clientes.find((c: any) => c.client_id === v)?.processo || f.processo })} prefixo="crm-tarefa-cli" />
          </> : null}
          <Text style={cs.label}>{T.processo} (opcional)</Text>
          <TextInput testID="crm-tarefa-processo" style={cs.input} value={f.processo} onChangeText={(v) => setF({ ...f, processo: v })} placeholder={T.processo} placeholderTextColor={colors.muted} />
          {d.ve_tudo && d.equipe.length > 1 ? <>
            <Text style={cs.label}>Responsável</Text>
            <Opcoes itens={d.equipe.map((e: any) => [e.user_id, e.nome])} valor={f.responsavel || d.eu} onMudar={(v) => setF({ ...f, responsavel: v })} prefixo="crm-tarefa-resp" />
          </> : null}
          <View style={[cs.row, { minHeight: 48 }]}>
            <Text style={[cs.t, { flex: 1 }]}>Avisar também por e-mail no dia do prazo</Text>
            <Switch testID="crm-tarefa-email" value={f.email} onValueChange={(v) => setF({ ...f, email: v })} trackColor={{ true: colors.brandPrimary, false: colors.border }} />
          </View>
          {err ? <Text style={cs.err}>{err}</Text> : null}
        </View>
        <PrimaryButton testID="crm-tarefa-salvar" title="Salvar tarefa" loading={busy} disabled={f.titulo.trim().length < 2} onPress={criar} />
      </Folha>
    </View>
  );
}
