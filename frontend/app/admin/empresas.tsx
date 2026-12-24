import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const FILTROS: [string, string][] = [["todas", "Todas"], ["risco", "Em risco"], ["implantacao", "Implantação"], ["contato", "Contatar hoje"]];
const PUBLICO: [string, string][] = [["todas", "Todas as empresas"], ["risco", "Em risco"], ["implantacao", "Implantação abaixo de 60%"], ["sem_uso", "Sem uso há 30 dias"]];
const isoDe = (br: string) => { const m = br.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
const brDe = (iso?: string | null) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");
const corSaude = (n: number) => (n >= 80 ? colors.success : n >= 60 ? colors.warning : colors.error);

/** Equipe: ferramentas para gerir as empresas — saúde da carteira, risco, implantação, aviso segmentado e acompanhamento. */
export default function AdminEmpresas() {
  const [d, setD] = useState<any>(null);
  const [filtro, setFiltro] = useState("todas");
  const [aberta, setAberta] = useState<string | null>(null);
  const load = useCallback(() => { api<any>("/admin/empresas/gestao").then(setD).catch((e) => setD({ erro: msgErro(e) })); }, []);
  useFocusEffect(load);
  const ag = new Date();
  const hoje = `${ag.getFullYear()}-${String(ag.getMonth() + 1).padStart(2, "0")}-${String(ag.getDate()).padStart(2, "0")}`;
  const lista = (d?.empresas || []).filter((x: any) => filtro === "todas" || (filtro === "risco" && x.risco) || (filtro === "implantacao" && x.implantacao_pct < 60)
    || (filtro === "contato" && x.acompanhamento.proximo_contato && x.acompanhamento.proximo_contato <= hoje));
  return (
    <View style={s.root}>
      <ScreenHeader title="Gestão das empresas" />
      <ScrollView contentContainerStyle={s.scroll} testID="admin-empresas"><Blocos>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err}>{d.erro}</Text> : (<>
          <View style={s.kpis}>
            <Kpi rot="Empresas" v={String(d.total)} id="emp-total" />
            <Kpi rot="Saúde média" v={`${d.saude_media}`} cor={corSaude(d.saude_media)} id="emp-saude" />
            <Kpi rot="Em risco" v={String(d.em_risco)} cor={d.em_risco ? colors.error : undefined} id="emp-risco" />
            <Kpi rot="Implantação média" v={`${d.implantacao_media}%`} id="emp-impl" />
            <Kpi rot="Contatar hoje" v={String(d.contatos_hoje)} id="emp-contatos" />
          </View>
          <Aviso />
          <View style={s.row}>
            {FILTROS.map(([k, t]) => <Pressable key={k} testID={`emp-filtro-${k}`} onPress={() => setFiltro(k)} style={[s.chip, filtro === k && s.chipOn]}><Text style={[s.chipT, filtro === k && s.chipTOn]}>{t}</Text></Pressable>)}
          </View>
          {!lista.length ? <Text style={s.p} testID="emp-vazio">Nenhuma empresa neste filtro.</Text> : lista.map((x: any) => (
            <View key={x.office_id} style={[s.card, { borderLeftWidth: 5, borderLeftColor: corSaude(x.saude) }]} testID={`emp-${x.office_id}`}>
              <Pressable onPress={() => setAberta(aberta === x.office_id ? null : x.office_id)} accessibilityRole="button" testID={`emp-abrir-${x.office_id}`} style={{ gap: 4 }}>
                <View style={s.lin}><Text style={[s.h, { flex: 1 }]} numberOfLines={1}>{x.nome}</Text><Text style={[s.h, { color: corSaude(x.saude) }]}>{x.saude}</Text></View>
                <Text style={s.p}>{x.plano || "sem plano"} · {x.creditos} créditos · {x.uso_30_dias} uso(s) em 30 dias{x.dias_sem_uso != null ? ` · último há ${x.dias_sem_uso} dia(s)` : ""} · implantação {x.implantacao_pct}%</Text>
                {x.motivos.length ? <Text style={[s.p, { color: colors.error }]}>{x.motivos.join(" · ")}</Text> : <Text style={[s.p, { color: colors.success }]}>Tudo em dia</Text>}
                {x.acompanhamento.proximo_contato ? <Text style={s.p}>Próximo contato: {brDe(x.acompanhamento.proximo_contato)}</Text> : null}
              </Pressable>
              {aberta === x.office_id ? <Detalhe x={x} onSalvo={load} /> : null}
            </View>
          ))}
        </>)}
      </Blocos></ScrollView>
    </View>
  );
}

function Kpi({ rot, v, cor, id }: { rot: string; v: string; cor?: string; id: string }) {
  return <View style={s.kpi} testID={id}><Text style={s.rot}>{rot}</Text><Text style={[s.val, cor ? { color: cor } : null]}>{v}</Text></View>;
}

function Detalhe({ x, onSalvo }: { x: any; onSalvo: () => void }) {
  const [nota, setNota] = useState(x.acompanhamento.nota || "");
  const [data, setData] = useState(brDe(x.acompanhamento.proximo_contato));
  const [msg, setMsg] = useState("");
  const salvar = async () => {
    const iso = data.trim() ? isoDe(data.trim()) : "";
    if (data.trim() && !iso) return setMsg("Use a data no formato dd/mm/aaaa.");
    try { await api(`/admin/empresas/${x.office_id}/acompanhamento`, { method: "PUT", body: JSON.stringify({ nota, proximo_contato: iso || null }) }); setMsg("Acompanhamento salvo."); onSalvo(); }
    catch (e) { setMsg(msgErro(e)); }
  };
  return (
    <View style={{ gap: spacing.sm, marginTop: spacing.sm }} testID={`emp-detalhe-${x.office_id}`}>
      <Text style={s.label}>Implantação</Text>
      {Object.entries(x.implantacao).map(([k, ok]) => <Text key={k} style={[s.p, { color: ok ? colors.success : colors.muted }]}>{ok ? "✓" : "○"} {k}</Text>)}
      {x.financeiro_vencidos ? <Text style={s.p}>{x.financeiro_vencidos} conta(s) a receber vencida(s) no Financeiro da empresa.</Text> : null}
      <Text style={s.label}>Acompanhamento da equipe</Text>
      {x.acompanhamento.por ? <Text style={s.p}>Última anotação de {x.acompanhamento.por}{x.acompanhamento.em ? ` em ${new Date(x.acompanhamento.em).toLocaleDateString("pt-BR")}` : ""}</Text> : null}
      <TextInput testID={`emp-nota-${x.office_id}`} value={nota} onChangeText={setNota} multiline placeholder="Anotação (ex.: ligar para o dono sobre a implantação)" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 72 }]} />
      <TextInput testID={`emp-data-${x.office_id}`} value={data} onChangeText={setData} keyboardType="number-pad" placeholder="Próximo contato (dd/mm/aaaa)" placeholderTextColor={colors.muted} style={s.input} />
      {msg ? <Text style={[s.p, msg === "Acompanhamento salvo." && { color: colors.success, fontWeight: "700" }]} testID={`emp-msg-${x.office_id}`}>{msg}</Text> : null}
      <Pressable testID={`emp-salvar-${x.office_id}`} onPress={salvar} style={s.bt} accessibilityRole="button"><Text style={s.btT}>Salvar acompanhamento</Text></Pressable>
    </View>
  );
}

function Aviso() {
  const [aberto, setAberto] = useState(false);
  const [f, setF] = useState({ titulo: "", texto: "", publico: "risco", email: false });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const enviar = async () => {
    if (f.titulo.trim().length < 3 || f.texto.trim().length < 5) return setMsg("Preencha o título e a mensagem.");
    setBusy(true); setMsg("");
    try { const r = await api<any>("/admin/empresas/aviso", { method: "POST", body: JSON.stringify(f) }); setMsg(`Aviso enviado a ${r.destinatarios} dono(s) de ${r.empresas} empresa(s).`); setF({ ...f, titulo: "", texto: "" }); }
    catch (e) { setMsg(msgErro(e)); } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="emp-aviso">
      <Pressable onPress={() => setAberto(!aberto)} testID="emp-aviso-abrir" accessibilityRole="button" style={s.lin}><Text style={[s.h, { flex: 1 }]}>Aviso para um grupo de empresas</Text><Text style={s.h}>{aberto ? "−" : "+"}</Text></Pressable>
      {aberto ? (<>
        <View style={s.row}>{PUBLICO.map(([k, t]) => <Pressable key={k} testID={`emp-publico-${k}`} onPress={() => setF({ ...f, publico: k })} style={[s.chip, f.publico === k && s.chipOn]}><Text style={[s.chipT, f.publico === k && s.chipTOn]}>{t}</Text></Pressable>)}</View>
        <TextInput testID="emp-aviso-titulo" value={f.titulo} onChangeText={(v) => setF({ ...f, titulo: v })} placeholder="Título" placeholderTextColor={colors.muted} style={s.input} maxLength={80} />
        <TextInput testID="emp-aviso-texto" value={f.texto} onChangeText={(v) => setF({ ...f, texto: v })} placeholder="Mensagem" placeholderTextColor={colors.muted} multiline style={[s.input, { minHeight: 80 }]} maxLength={400} />
        <View style={s.lin}><Text style={[s.p, { flex: 1 }]}>Enviar também por e-mail</Text><Switch testID="emp-aviso-email" value={f.email} onValueChange={(v) => setF({ ...f, email: v })} /></View>
        {msg ? <Text style={[s.p, msg.startsWith("Aviso enviado") && { color: colors.success, fontWeight: "700" }]} testID="emp-aviso-msg">{msg}</Text> : null}
        <Pressable testID="emp-aviso-enviar" disabled={busy} onPress={enviar} style={s.bt} accessibilityRole="button"><Text style={s.btT}>{busy ? "Enviando…" : "Enviar aviso"}</Text></Pressable>
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  kpis: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, minWidth: 100, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, gap: 2 },
  rot: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  val: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, gap: spacing.xs },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 32 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  chipTOn: { color: colors.onBrandPrimary },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  err: { color: colors.error, fontWeight: "700" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, color: colors.onSurface, fontSize: fontSize.base, backgroundColor: colors.surface },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
});
