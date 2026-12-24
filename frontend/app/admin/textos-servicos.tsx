import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const PERFIS: [string, string][] = [["consumidor", "Você e família"], ["escritorio", "Advogados"], ["contabil", "Contadores"], ["empresa", "Empresas"]];
const EST: Record<string, string> = { padrao: "Texto padrão", rascunho: "Rascunho aguardando aprovação", aprovado: "Aprovado e publicado", recusado: "Rascunho recusado" };
const ACAO: Record<string, string> = { aprovar: "Aprovou", recusar: "Recusou o rascunho", rascunho: "Salvou rascunho", restaurar: "Voltou ao texto padrão" };

/** Textos comerciais de cada serviço: o responsável edita, salva rascunho e aprova. O aprovado aparece no app e na página web na hora. */
export default function TextosServicos() {
  const [perfil, setPerfil] = useState("consumidor");
  const [d, setD] = useState<any>(null);
  const [busca, setBusca] = useState("");
  const load = useCallback(() => {
    setD(null);
    api<any>(`/admin/textos-servicos?perfil=${perfil}`).then(setD).catch(() => setD(false));
  }, [perfil]);
  useFocusEffect(load);
  const b = busca.trim().toLowerCase();
  const itens = d ? d.itens.filter((x: any) => !b || x.slug.includes(b) || x.atual.nome.toLowerCase().includes(b)) : [];
  return (
    <View style={s.root}>
      <ScreenHeader title="Textos dos serviços" />
      <ScrollView style={{ flex: 1 }} contentContainerStyle={s.body} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="textos-servicos" keyboardShouldPersistTaps="handled">
      <View style={s.card}>
        <Text style={s.h}>Edite e aprove os textos</Text>
        <Text style={s.p}>Cada serviço tem título, descrição, vantagem do plano e o resultado para o cliente e para o profissional. Salve como rascunho para revisar; ao aprovar, o texto aparece no app e na página web na hora, com o seu nome registrado.</Text>
      </View>
      <View style={s.row}>
        {PERFIS.map(([k, t]) => (
          <Pressable key={k} testID={`textos-perfil-${k}`} onPress={() => setPerfil(k)} style={[s.chip, perfil === k && s.chipOn]} accessibilityRole="button">
            <Text style={[s.p, perfil === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <TextInput testID="textos-busca" value={busca} onChangeText={setBusca} placeholder="Buscar serviço" placeholderTextColor={colors.muted} style={s.input} />
      {d === null ? <ActivityIndicator color={colors.brandPrimary} /> : d === false ? <Text style={s.p}>Não foi possível abrir os textos.</Text>
        : itens.length ? itens.map((x: any) => <Item key={`${perfil}-${x.slug}`} perfil={perfil} x={x} onDone={load} />) : <Text style={s.p}>Nenhum serviço encontrado.</Text>}
      </ScrollView>
    </View>
  );
}

function Item({ perfil, x, onDone }: { perfil: string; x: any; onDone: () => void }) {
  const [f, setF] = useState<Record<string, string>>(x.proposta);
  const [a, setA] = useState({ curador: x.autorizacao?.curador || "", registro: "", parecer: "" });
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [alertas, setAlertas] = useState<string[]>(x.alertas || []);
  const [aberto, setAberto] = useState(false);
  const campos: [string, string][] = [["nome", "Título (função — ganho)"], ["descricao", "O que o serviço faz"], ["vantagem_plano", x.rotulos?.plano || "Vantagem do plano"],
    ["resultado_cliente", x.rotulos?.cliente || "Resultado para o cliente"], ...(x.rotulos?.profissional ? [["resultado_profissional", x.rotulos.profissional] as [string, string]] : [])];
  const decidir = async (acao: string) => {
    setBusy(acao); setMsg(null);
    try {
      const r = await api<any>(`/admin/textos-servicos/${perfil}/${x.slug}`, { method: "POST", body: JSON.stringify({ acao, campos: f, autorizacao: a }) });
      const n = r.itens?.[0];
      if (n) { setAlertas(n.alertas || []); if (acao !== "rascunho") setF(n.proposta); }
      setMsg({ ok: true, t: { rascunho: "Rascunho salvo. Ainda não aparece para os clientes.", aprovar: "Aprovado e publicado no app e na página web.", recusar: "Rascunho descartado; o texto publicado continua.", restaurar: "Voltou ao texto padrão." }[acao] || "Salvo." });
      if (acao !== "rascunho") setTimeout(onDone, 2000);
    } catch (e: any) { let m = String(e?.message || "Não foi possível salvar."); try { m = JSON.parse(m).texto || m; } catch {} setMsg({ ok: false, t: m }); } finally { setBusy(""); }
  };
  const ok = x.estado === "aprovado";
  return (
    <View style={[s.card, ok && { borderColor: colors.success }]} testID={`texto-${x.slug}`}>
      <Pressable onPress={() => setAberto(!aberto)} accessibilityRole="button" testID={`texto-${x.slug}-abrir`} style={{ gap: 4, minHeight: 44 }}>
        <Text style={s.t}>{x.atual.nome} {aberto ? "▴" : "▾"}</Text>
        <Text style={[s.tag, { color: ok ? colors.success : x.estado === "rascunho" ? colors.warning : colors.brandPrimary }]}>{EST[x.estado] || x.estado}</Text>
        {x.autorizacao?.curador && x.estado !== "rascunho" ? <Text style={s.p}>Por {x.autorizacao.curador}{x.autorizacao.em ? ` em ${new Date(x.autorizacao.em).toLocaleDateString("pt-BR")}` : ""}</Text> : null}
        {x.rascunho_recusado && x.estado !== "rascunho" ? <Text style={s.p} testID={`texto-${x.slug}-recusado`}>O último rascunho foi recusado; o texto publicado continua valendo.</Text> : null}
      </Pressable>
      {aberto ? (<>
        {campos.map(([k, rot]) => (
          <View key={k} style={{ gap: 4 }}>
            <Text style={s.lbl}>{rot}</Text>
            <TextInput testID={`texto-${x.slug}-${k}`} value={f[k] || ""} onChangeText={(v) => setF({ ...f, [k]: v })} multiline={k !== "nome"} maxLength={400}
              style={[s.input, k !== "nome" && { minHeight: 80, textAlignVertical: "top" }]} placeholderTextColor={colors.muted} placeholder="Escreva aqui" />
          </View>
        ))}
        {alertas.length ? <Text style={[s.p, { color: colors.warning }]} testID={`texto-${x.slug}-alertas`}>Atenção: o texto cita detalhe interno ({alertas.join(", ")}). Prefira dizer o resultado, não como o sistema calcula.</Text> : null}
        <View style={s.aut}>
          <Text style={s.t}>Aprovação do responsável</Text>
          <TextInput testID={`texto-${x.slug}-curador`} value={a.curador} onChangeText={(v) => setA({ ...a, curador: v })} placeholder="Nome do responsável" placeholderTextColor={colors.muted} style={s.input} />
          <TextInput testID={`texto-${x.slug}-parecer`} value={a.parecer} onChangeText={(v) => setA({ ...a, parecer: v })} multiline placeholder="Parecer: o que revisou e por que aprova ou recusa" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 70, textAlignVertical: "top" }]} />
        </View>
        {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID={`texto-${x.slug}-msg`}>{msg.t}</Text> : null}
        <View style={s.row}>
          <Btn id={`texto-${x.slug}-salvar`} label="Salvar rascunho" busy={busy === "rascunho"} onPress={() => decidir("rascunho")} outline />
          <Btn id={`texto-${x.slug}-aprovar`} label="Aprovar e publicar" busy={busy === "aprovar"} onPress={() => decidir("aprovar")} />
          {x.rascunho_pendente ? <Btn id={`texto-${x.slug}-recusar`} label="Recusar rascunho" busy={busy === "recusar"} onPress={() => decidir("recusar")} outline /> : null}
          {ok ? <Btn id={`texto-${x.slug}-restaurar`} label="Voltar ao padrão" busy={busy === "restaurar"} onPress={() => decidir("restaurar")} outline /> : null}
        </View>
        {x.historico?.length ? (
          <View style={{ gap: 2 }} testID={`texto-${x.slug}-historico`}>
            <Text style={s.lbl}>Histórico</Text>
            {x.historico.map((h: any, i: number) => (
              <Text key={i} style={s.p}>• {new Date(h.em).toLocaleString("pt-BR")}: {ACAO[h.acao] || h.acao} — {h.autorizacao?.curador || h.por}{h.autorizacao?.parecer ? `: ${h.autorizacao.parecer}` : ""}</Text>
            ))}
          </View>
        ) : null}
      </>) : null}
    </View>
  );
}

function Btn({ id, label, busy, onPress, outline }: { id: string; label: string; busy: boolean; onPress: () => void; outline?: boolean }) {
  return (
    <Pressable testID={id} onPress={onPress} disabled={busy} style={outline ? s.btnO : s.btn} accessibilityRole="button">
      {busy ? <ActivityIndicator color={outline ? colors.brandPrimary : colors.onBrandPrimary} /> : <Text style={outline ? s.btnOT : s.btnT}>{label}</Text>}
    </Pressable>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  aut: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  tag: { fontSize: fontSize.sm, fontWeight: "800" },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: spacing.md, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 44, color: colors.onSurface, fontSize: fontSize.sm, backgroundColor: colors.surface },
  btn: { flex: 1, minWidth: 140, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center" },
  btnO: { flex: 1, minWidth: 140, minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
