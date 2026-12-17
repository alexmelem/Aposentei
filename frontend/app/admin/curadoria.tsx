import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useLocalSearchParams } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { AnaliseItem } from "@/src/components/admin/AnaliseItem";
import { NovoItemBase } from "@/src/components/admin/NovoItemBase";

const ROT: Record<string, string> = { numero: "Número", data: "Data do ato (AAAA-MM-DD)", vigencia_inicio: "Início da vigência (AAAA-MM-DD)", fonte: "Fonte oficial",
  observacao: "Observação", enunciado: "Enunciado", requisitos: "Requisitos", nao_afirma: "O que não afirma", ato_fundamento: "Ato de fundamento (AT-xx)", responsavel: "Responsável pelo ponto" };
const EST: Record<string, string> = { pendente: "Pendente de avaliação", rascunho: "Rascunho para conferir", sem_rascunho: "Sem rascunho: preencha", rascunho_curador: "Correção salva, falta autorizar",
  aprovada: "Aprovado", recusada: "Recusado", na_base: "Na base (veio da planilha)" };
const TIPOS: [string, string][] = [["ato", "Leis e normas"], ["tese", "Teses"], ["ficha", "Fichas"], ["ponto", "Pontos de recurso"]];
const ACAO: Record<string, string> = { aprovar: "Aprovou", recusar: "Recusou", rascunho: "Salvou correção" };
const LONGO = ["enunciado", "requisitos", "nao_afirma", "observacao", "fonte"];

/** Curadoria: avaliar, corrigir e autorizar atos, teses, fichas e pontos. Só o aprovado (com o curador responsável registrado) entra na base e pode ser citado. */
export default function Curadoria() {
  const q = useLocalSearchParams<{ tipo?: string; codigo?: string }>();
  const [d, setD] = useState<any>(null);
  const [tipo, setTipo] = useState<string>(q.tipo && TIPOS.some(([k]) => k === q.tipo) ? String(q.tipo) : "ato");
  const [pend, setPend] = useState(!q.codigo);
  const [busca, setBusca] = useState(q.codigo ? String(q.codigo) : "");
  const load = useCallback(() => {
    setD(null);
    api<any>(`/admin/base-curada/propostas?tipo=${tipo}&so_pendentes=${pend}`).then(setD).catch(() => setD(false));
  }, [tipo, pend]);
  useFocusEffect(load);
  const b = busca.trim().toLowerCase();
  const itens = d ? d.itens.filter((x: any) => !b || x.codigo.toLowerCase().includes(b) || String(x.titulo || "").toLowerCase().includes(b)) : [];
  return (
    <View style={s.root}>
      <ScreenHeader title="Curadoria: avaliar e autorizar" />
      <ScrollView style={{ flex: 1 }} contentContainerStyle={s.body} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="curadoria" keyboardShouldPersistTaps="handled">
      <View style={s.card}>
        <Text style={s.h}>Avalie, corrija e autorize</Text>
        <Text style={s.p}>Corrija o que estiver pendente e salve. Para aprovar ou recusar, informe o curador responsável e o parecer: a autorização fica registrada no histórico do item.</Text>
        {d ? <Text style={s.p} testID="curadoria-contagem">Atos citáveis: {d.atos_citaveis} · teses enunciadas: {d.teses_citaveis}</Text> : null}
      </View>
      <View style={s.row}>
        {TIPOS.map(([k, t]) => (
          <Pressable key={k} testID={`curadoria-filtro-${k}`} onPress={() => setTipo(k)} style={[s.chip, tipo === k && s.chipOn]} accessibilityRole="button">
            <Text style={[s.p, tipo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
        <Pressable testID="curadoria-so-pendentes" onPress={() => setPend(!pend)} style={[s.chip, pend && s.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: pend }}>
          <Text style={[s.p, pend && { color: colors.onBrandPrimary }]}>Só pendentes</Text>
        </Pressable>
      </View>
      <NovoItemBase onCriado={(c, t) => { setTipo(t); setPend(false); setBusca(c); }} />
      <TextInput testID="curadoria-busca" value={busca} onChangeText={setBusca} placeholder="Buscar por código ou título" placeholderTextColor={colors.muted} style={s.input} />
      {d === null ? <ActivityIndicator color={colors.brandPrimary} /> : d === false ? <Text style={s.p}>Não foi possível abrir a curadoria.</Text>
        : itens.length ? itens.map((x: any) => <Item key={`${x.tipo}-${x.codigo}`} x={x} onDone={load} atos={d.atos || {}} />) : <Text style={s.p} testID="curadoria-vazio">Nada pendente aqui.</Text>}
      </ScrollView>
    </View>
  );
}

function Item({ x, onDone, atos }: { x: any; onDone: () => void; atos: Record<string, string> }) {
  const [f, setF] = useState<Record<string, string>>(x.proposta || {});
  const [a, setA] = useState({ curador: x.autorizacao?.curador || "", registro: x.autorizacao?.registro || "", parecer: "" });
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [aberto, setAberto] = useState(false);
  const decidir = async (acao: "aprovar" | "recusar" | "rascunho") => {
    setBusy(acao); setMsg(null);
    try {
      await api<any>(`/admin/base-curada/propostas/${x.tipo}/${x.codigo}`, { method: "POST", body: JSON.stringify({ acao, campos: f, autorizacao: a }) });
      setMsg({ ok: true, t: acao === "rascunho" ? "Correção salva." : acao === "aprovar" ? "Aprovado e autorização registrada." : "Recusa registrada." });
      if (acao !== "rascunho") setTimeout(onDone, 2200);
    } catch (e: any) { let m = String(e?.message || "Não foi possível salvar."); try { m = JSON.parse(m).texto || m; } catch {} setMsg({ ok: false, t: m }); } finally { setBusy(""); }
  };
  const ok = x.estado === "aprovada";
  return (
    <View style={[s.card, ok && { borderColor: colors.success }]} testID={`curadoria-${x.codigo}`}>
      <Pressable onPress={() => setAberto(!aberto)} accessibilityRole="button" testID={`curadoria-${x.codigo}-abrir`} style={{ gap: 4 }}>
        <Text style={s.t}>{x.codigo} · {x.titulo} {aberto ? "▴" : "▾"}</Text>
        <Text style={[s.tag, { color: ok ? colors.success : x.estado === "recusada" ? colors.error : colors.brandPrimary }]}>{EST[x.estado] || x.estado}</Text>
        {x.rascunho_pendente ? <Text style={[s.p, { color: colors.warning }]}>Há correção salva aguardando autorização; a versão aprovada continua valendo.</Text> : null}
        {x.autorizacao?.curador ? <Text style={s.p}>{x.estado === "recusada" ? "Recusado por" : "Autorizado por"} {x.autorizacao.curador}{x.autorizacao.registro ? ` (${x.autorizacao.registro})` : ""}{x.autorizacao.em ? ` em ${new Date(x.autorizacao.em).toLocaleDateString("pt-BR")}` : ""}</Text> : null}
      </Pressable>
      {aberto ? (<>
        <AnaliseItem x={x} f={f} atos={atos} aut={a} />
        {Object.keys(f).map((k) => (
          <View key={k} style={{ gap: 4 }}>
            <Text style={s.lbl}>{ROT[k] || k}</Text>
            <TextInput testID={`curadoria-${x.codigo}-${k}`} value={f[k]} onChangeText={(v) => setF({ ...f, [k]: v })} multiline={LONGO.includes(k)}
              style={[s.input, LONGO.slice(0, 4).includes(k) && { minHeight: 120, textAlignVertical: "top" }]} placeholderTextColor={colors.muted} placeholder="A preencher" />
          </View>
        ))}
        <View style={s.aut}>
          <Text style={s.t}>Autorização da curadoria</Text>
          <View style={s.row}>
            <TextInput testID={`curadoria-${x.codigo}-curador`} value={a.curador} onChangeText={(v) => setA({ ...a, curador: v })} placeholder="Curador responsável" placeholderTextColor={colors.muted} style={[s.input, { flex: 2, minWidth: 200 }]} />
            <TextInput testID={`curadoria-${x.codigo}-registro`} value={a.registro} onChangeText={(v) => setA({ ...a, registro: v })} placeholder="Registro (OAB, CRC)" placeholderTextColor={colors.muted} style={[s.input, { flex: 1, minWidth: 140 }]} />
          </View>
          <TextInput testID={`curadoria-${x.codigo}-parecer`} value={a.parecer} onChangeText={(v) => setA({ ...a, parecer: v })} multiline placeholder="Parecer: o que avaliou e por que aprova, corrige ou recusa" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 90, textAlignVertical: "top" }]} />
        </View>
        {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID={`curadoria-${x.codigo}-msg`}>{msg.t}</Text> : null}
        <View style={s.row}>
          <Pressable testID={`curadoria-${x.codigo}-salvar`} onPress={() => decidir("rascunho")} style={s.btnO} accessibilityRole="button">
            {busy === "rascunho" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>Salvar correção</Text>}
          </Pressable>
          <Pressable testID={`curadoria-${x.codigo}-aprovar`} onPress={() => decidir("aprovar")} style={s.btn} accessibilityRole="button">
            {busy === "aprovar" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{ok ? "Autorizar de novo" : "Aprovar e autorizar"}</Text>}
          </Pressable>
          <Pressable testID={`curadoria-${x.codigo}-recusar`} onPress={() => decidir("recusar")} style={s.btnO} accessibilityRole="button">
            {busy === "recusar" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>{ok ? "Retirar aprovação" : "Recusar"}</Text>}
          </Pressable>
        </View>
        {x.historico?.length ? (
          <View style={{ gap: 2 }} testID={`curadoria-${x.codigo}-historico`}>
            <Text style={s.lbl}>Histórico</Text>
            {x.historico.map((h: any, i: number) => (
              <Text key={i} style={s.p}>• {new Date(h.em).toLocaleString("pt-BR")}: {ACAO[h.acao] || h.acao} — {h.autorizacao?.curador || h.por}{h.autorizacao?.registro ? ` (${h.autorizacao.registro})` : ""}{h.autorizacao?.parecer ? `: ${h.autorizacao.parecer}` : ""}</Text>
            ))}
          </View>
        ) : null}
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, width: "100%", maxWidth: 1800, alignSelf: "center" },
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
