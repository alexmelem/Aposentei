import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { FolhaModal, OpcoesPilula, PassoTitulo, etapasEstilo as es } from "@/src/components/ui/Etapas";
import { cs } from "./crm/estilo";
import { CalendarioMes } from "@/src/components/ui/CalendarioMes";

const HORAS = Array.from({ length: 48 }, (_, i) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);  // 24 horas, de 30 em 30 minutos
const TIPOS_AG: [string, string, string][] = [["tarefa", "Tarefa", "checkbox-marked-outline"], ["audiencia", "Audiência", "gavel"], ["reuniao", "Reunião", "account-group-outline"], ["atendimento", "Atendimento", "account-voice"], ["prazo", "Prazo", "timer-alert-outline"], ["pericia", "Perícia", "stethoscope"], ["outro", "Outro", "dots-horizontal-circle-outline"]];
const TIPO_NOME: Record<string, string> = Object.fromEntries(TIPOS_AG.map(([k, n]) => [k, n]));

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const hojeIso = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" });
const somaMes = (m: string, n: number) => { const d = new Date(Number(m.slice(0, 4)), Number(m.slice(5, 7)) - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
const COR: Record<string, string> = { marcado: colors.brandPrimary, feito: colors.success, cancelado: colors.muted };

/** Agenda do escritório: compromissos que a empresa cadastrada marca com os clientes dela (atendimento, reunião, retorno). */
export function AgendaEscritorio({ clients, clienteAtivo, onNovoCliente }: { clients: { client_id: string; name: string }[]; clienteAtivo?: string | null; onNovoCliente?: (nome: string) => Promise<string | null> }) {
  const [mes, setMes] = useState(hojeIso().slice(0, 7));
  const [d, setD] = useState<any>(null);
  const [novo, setNovo] = useState(false);
  const [f, setF] = useState({ titulo: "", data: hojeIso(), hora: "09:00", duracao_min: 60, client_id: clienteAtivo || "", local: "", avisar: true, tipo: "atendimento", tipo_outro: "", pessoa_nome: "" });
  const [modoCli, setModoCli] = useState<"ativo" | "buscar" | "novo" | "nome">(clienteAtivo ? "ativo" : "buscar");
  const [mesCal, setMesCal] = useState(hojeIso().slice(0, 7));
  const [aviso, setAviso] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { api<any>(`/office/agenda?mes=${mes}`).then(setD).catch((e) => setD({ itens: [], erro: msgErro(e) })); }, [mes]);
  useEffect(() => { load(); }, [load]);
  const salvar = async () => {
    setBusy("salvar"); setErr(null);
    try { const r = await api<any>("/office/agenda", { method: "POST", body: JSON.stringify({ ...f, titulo: f.titulo.trim() || (f.tipo === "outro" ? f.tipo_outro : TIPO_NOME[f.tipo]) || "Compromisso", client_id: modoCli === "nome" ? null : f.client_id || null, pessoa_nome: modoCli === "nome" || (modoCli === "novo" && !f.client_id) ? f.pessoa_nome.trim() || null : null, tipo_outro: f.tipo === "outro" ? f.tipo_outro.trim() || null : null, local: f.local || null }) }); setNovo(false);
      setAviso(r.avisado ? "Compromisso marcado. O cliente recebeu o aviso por e-mail." : f.client_id && f.avisar ? "Compromisso marcado. O cliente não tem e-mail cadastrado, então não foi avisado." : "Compromisso marcado."); setF({ ...f, titulo: "", local: "" }); setMes(f.data.slice(0, 7)); load(); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(null); }
  };
  const status = async (id: string, st: string) => { setBusy(id); try { await api(`/office/agenda/${id}/status`, { method: "PUT", body: JSON.stringify({ status: st }) }); load(); } catch (e) { setErr(msgErro(e)); } finally { setBusy(null); } };
  const dias: [string, any[]][] = [];
  for (const it of d?.itens || []) { const g = dias.find(([k]) => k === it.data); if (g) g[1].push(it); else dias.push([it.data, [it]]); }
  const pronto = (f.tipo !== "outro" || f.tipo_outro.trim().length >= 2) && ((modoCli !== "nome" && modoCli !== "novo") || !!f.client_id || f.pessoa_nome.trim().length >= 2);
  const achados = q.trim() ? clients.filter((c) => c.name.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 5) : [];
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="agenda-escritorio">
      <Text style={cs.nome}>Agenda de atendimentos</Text>
      <View style={{ flexDirection: "row", alignItems: "center" }}>
        <Pressable testID="agenda-mes-anterior" onPress={() => setMes(somaMes(mes, -1))} style={{ width: 48, height: 48, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Mês anterior"><MaterialCommunityIcons name="chevron-left" size={32} color={colors.brandPrimary} /></Pressable>
        <Text style={[cs.nome, { flex: 1, textAlign: "center", color: colors.brandPrimary }]}>{MESES[Number(mes.slice(5)) - 1]} de {mes.slice(0, 4)}</Text>
        <Pressable testID="agenda-mes-proximo" onPress={() => setMes(somaMes(mes, 1))} style={{ width: 48, height: 48, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Próximo mês"><MaterialCommunityIcons name="chevron-right" size={32} color={colors.brandPrimary} /></Pressable>
      </View>
      {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={cs.err}>{d.erro}</Text> : !dias.length ? (
        <View style={{ alignItems: "center", gap: 4, padding: spacing.md }} testID="agenda-vazia">
          <MaterialCommunityIcons name="calendar-blank-outline" size={36} color={colors.muted} />
          <Text style={cs.t}>Nenhum compromisso neste mês</Text>
          <Text style={cs.p}>Marque atendimentos e retornos com seus clientes.</Text>
        </View>
      ) : dias.map(([dia, its]) => (
        <View key={dia} style={{ gap: spacing.xs }}>
          <Text style={cs.label}>{its[0].data_br}</Text>
          {its.map((a) => (
            <View key={a.ag_id} style={[cs.row, { gap: spacing.sm, padding: spacing.sm, borderRadius: 12, borderWidth: 1, borderColor: colors.border }]} testID={`agenda-${a.ag_id}`}>
              <Text style={[cs.t, { color: COR[a.status], minWidth: 52 }]}>{a.hora}</Text>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={[cs.t, { wordBreak: "break-word" } as any, a.status === "cancelado" && { textDecorationLine: "line-through" }]}>{a.tipo && a.tipo !== "outro" && a.titulo !== TIPO_NOME[a.tipo] ? `${TIPO_NOME[a.tipo]} · ` : ""}{a.titulo}{a.avisado ? " ✉" : ""}</Text>
                <Text style={cs.p}>{[a.cliente, a.local, a.responsavel_nome].filter(Boolean).join(" · ") || "Sem cliente"}</Text>
              </View>
              {a.status === "marcado" ? (<>
                <Pressable testID={`agenda-feito-${a.ag_id}`} onPress={() => status(a.ag_id, "feito")} style={{ width: 48, height: 48, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Marcar como feito">
                  {busy === a.ag_id ? <ActivityIndicator color={colors.success} /> : <MaterialCommunityIcons name="check-circle-outline" size={26} color={colors.success} />}
                </Pressable>
                <Pressable testID={`agenda-cancelar-${a.ag_id}`} onPress={() => status(a.ag_id, "cancelado")} style={{ width: 48, height: 48, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Cancelar compromisso">
                  <MaterialCommunityIcons name="close-circle-outline" size={26} color={colors.error} />
                </Pressable>
              </>) : <Text style={[cs.p, { color: COR[a.status] }]}>{a.status === "feito" ? "Feito" : "Cancelado"}</Text>}
            </View>
          ))}
        </View>
      ))}
      {aviso ? <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]} testID="agenda-aviso">{aviso}</Text> : null}
      <Pressable testID="agenda-novo" onPress={() => { setErr(null); setAviso(null); setNovo(true); }} style={es.principal} accessibilityRole="button"><Text style={es.principalT}>Marcar compromisso</Text></Pressable>
      <FolhaModal visivel={novo} titulo="Novo compromisso" onFechar={() => setNovo(false)} testID="agenda-folha">
        <PassoTitulo n={1}>O quê</PassoTitulo>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }} testID="agenda-tipos">
          {TIPOS_AG.map(([k, n, ic]) => { const on = f.tipo === k; return (
            <Pressable key={k} testID={`agenda-tipo-${k}`} onPress={() => setF({ ...f, tipo: k })} accessibilityRole="radio" accessibilityState={{ selected: on }} aria-checked={on}
              style={[cs.chip, { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48 }, on && { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary }]}>
              <MaterialCommunityIcons name={ic as any} size={18} color={on ? colors.onBrandPrimary : colors.brandPrimary} /><Text style={[cs.chipT, on && { color: colors.onBrandPrimary }]}>{n}</Text>
            </Pressable>); })}
        </View>
        {f.tipo === "outro" ? <TextInput testID="agenda-tipo-outro" value={f.tipo_outro} onChangeText={(t) => setF({ ...f, tipo_outro: t })} maxLength={60} placeholder="Qual é o compromisso?" placeholderTextColor={colors.muted} style={cs.input} /> : null}
        <TextInput testID="agenda-titulo" value={f.titulo} onChangeText={(t) => setF({ ...f, titulo: t })} placeholder="Descrição (opcional)" placeholderTextColor={colors.muted} style={cs.input} />
        <PassoTitulo n={2}>Com quem</PassoTitulo>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }} testID="agenda-modo-cliente">
          {([...(clienteAtivo ? [["ativo", `Cliente ativo: ${clients.find((c) => c.client_id === clienteAtivo)?.name || ""}`]] : []), ["buscar", "Escolher cliente"], ["novo", "Cadastrar novo"], ["nome", "Ainda não é cliente (só o nome)"]] as [string, string][]).map(([k, n]) => { const on = modoCli === k; return (
            <Pressable key={k} testID={`agenda-modo-${k}`} onPress={() => { setModoCli(k as any); if (k === "ativo") setF({ ...f, client_id: clienteAtivo || "" }); if (k === "nome" || k === "novo") setF({ ...f, client_id: "" }); }}
              style={[cs.chip, { minHeight: 48, justifyContent: "center" }, on && { backgroundColor: colors.brandTertiary, borderColor: colors.brandPrimary }]} accessibilityRole="radio" accessibilityState={{ selected: on }}>
              <Text style={cs.chipT} numberOfLines={1}>{n}</Text>
            </Pressable>); })}
        </View>
        {modoCli === "buscar" ? (<>
          <TextInput testID="agenda-cliente-busca" value={q} onChangeText={setQ} placeholder="Cliente (digite para buscar)" placeholderTextColor={colors.muted} style={cs.input} />
          {achados.map((c) => (
            <Pressable key={c.client_id} testID={`agenda-cliente-${c.client_id}`} onPress={() => { setF({ ...f, client_id: c.client_id }); setQ(c.name); }} style={[cs.chip, f.client_id === c.client_id && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]}>
              <Text style={cs.chipT}>{c.name}</Text>
            </Pressable>
          ))}
        </>) : null}
        {modoCli === "nome" || modoCli === "novo" ? <TextInput testID="agenda-pessoa-nome" value={f.pessoa_nome} onChangeText={(t) => setF({ ...f, pessoa_nome: t })} maxLength={120} placeholder="Nome da pessoa" placeholderTextColor={colors.muted} style={cs.input} /> : null}
        {modoCli === "novo" && onNovoCliente ? (
          <Pressable testID="agenda-cadastrar" disabled={f.pessoa_nome.trim().length < 2} onPress={async () => { const id = await onNovoCliente(f.pessoa_nome.trim()); if (id) { setF({ ...f, client_id: id }); setModoCli("buscar"); setQ(f.pessoa_nome.trim()); } }}
            style={[cs.chip, { minHeight: 48, justifyContent: "center", borderColor: colors.brandPrimary }, f.pessoa_nome.trim().length < 2 && { opacity: 0.5 }]} accessibilityRole="button">
            <Text style={[cs.chipT, { color: colors.brandPrimary, fontWeight: "800" }]}>Cadastrar e escolher</Text>
          </Pressable>
        ) : null}
        <PassoTitulo n={3}>Quando</PassoTitulo>
        <CalendarioMes valor={f.data} mes={mesCal} onMes={setMesCal} onEscolher={(v) => setF({ ...f, data: v })} minimo={hojeIso()} />
        <Text style={cs.label}>Horário</Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
          {HORAS.map((h) => (
            <Pressable key={h} testID={`agenda-hora-${h}`} onPress={() => setF({ ...f, hora: h })} accessibilityRole="radio" accessibilityState={{ selected: f.hora === h }}
              style={[cs.chip, { minWidth: 72, minHeight: 48, alignItems: "center" }, f.hora === h && { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary }]}>
              <Text style={[cs.chipT, f.hora === h && { color: colors.onBrandPrimary }]}>{h}</Text>
            </Pressable>
          ))}
        </View>
        <OpcoesPilula testID="agenda-duracao" valor={f.duracao_min} onEscolher={(v) => setF({ ...f, duracao_min: v })} opcoes={[30, 60, 90].map((n) => ({ valor: n, titulo: `${n} min` }))} />
        <TextInput testID="agenda-local" value={f.local} onChangeText={(t) => setF({ ...f, local: t })} placeholder="Local ou link da chamada (opcional)" placeholderTextColor={colors.muted} style={cs.input} />
        {f.client_id ? (
          <Pressable testID="agenda-avisar" onPress={() => setF({ ...f, avisar: !f.avisar })} style={[cs.row, { minHeight: 48, gap: spacing.sm }]} accessibilityRole="checkbox" accessibilityState={{ checked: f.avisar }}>
            <MaterialCommunityIcons name={f.avisar ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={colors.brandPrimary} />
            <Text style={[cs.p, { flex: 1 }]}>Avisar o cliente por e-mail (data, hora e local)</Text>
          </Pressable>
        ) : null}
        {err ? <Text style={cs.err} testID="agenda-erro">{err}</Text> : null}
        <Pressable testID="agenda-salvar" disabled={busy === "salvar" || !pronto} onPress={salvar} style={[es.principal, !pronto && { opacity: 0.5 }]} accessibilityRole="button">
          {busy === "salvar" ? <ActivityIndicator color={colors.onBrandPrimary} /> : null}
          <Text style={es.principalT}>Salvar compromisso</Text>
        </Pressable>
      </FolhaModal>
    </View>
  );
}
