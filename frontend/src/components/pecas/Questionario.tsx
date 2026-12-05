import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Q = { id: string; etapa: string; tipo: "escolha" | "texto"; texto: string; porque?: string; fonte?: string; opcoes: { id: string; texto: string }[] };
export type QuestResp = { q_id: string; respostas: Record<string, string>; notas: Record<string, string>; observacoes: string };

/** Questionário de decisão, uma pergunta por vez, na ordem de montagem do recurso. O segurado escolhe, completa o que falta
 *  e pode acrescentar observações; o sistema confere com a base e os documentos antes de montar. */
export function Questionario({ slug, grau, base = "/pecas/questionario", corpo, onPronto, onVoltar, onSemQuest, testID }: {
  slug: string; grau: string; base?: string; corpo?: Record<string, any>; onPronto: (r: QuestResp) => void; onVoltar: () => void; onSemQuest: () => void; testID: string;
}) {
  const [q, setQ] = useState<{ q_id: string; etapas: string[]; perguntas: Q[] } | null>(null);
  const [i, setI] = useState(0);
  const [resp, setResp] = useState<Record<string, string>>({});
  const [notas, setNotas] = useState<Record<string, string>>({});
  const [comNota, setComNota] = useState<Record<string, boolean>>({});
  const [obs, setObs] = useState("");
  const [av, setAv] = useState<any>(null);
  const [busy, setBusy] = useState(true);
  const [err, setErr] = useState("");
  const [retomar, setRetomar] = useState<any>(null);  // questionário interrompido: continuar de onde parou

  const novo = () => {
    setRetomar(null); setBusy(true); setErr("");
    api<any>(base, { method: "POST", body: JSON.stringify({ slug, grau, ...(corpo || {}) }) })
      .then((x) => { setQ(x); setI(0); setResp({}); setNotas({}); setObs(""); })
      .catch((e: any) => { const m = String(e?.message || ""); setErr(m.includes("G2") ? "Envie antes o CNIS e a carta do INSS." : m.includes("relato_curto") ? "Descreva o caso no relato (pelo menos 40 letras) ou use um caso compartilhado." : "Não foi possível preparar as perguntas agora. Tente de novo."); })
      .finally(() => setBusy(false));
  };
  const continuar = (a: any) => {
    const pg = a.progresso || {};
    setQ(a); setI(pg.passo || 0); setResp(pg.respostas || {}); setNotas(pg.notas || {}); setObs(pg.observacoes || "");
    setComNota(Object.fromEntries(Object.keys(pg.notas || {}).map((k) => [k, true]))); setRetomar(null);
  };
  useEffect(() => {
    api<any>(`${base}/aberto?slug=${encodeURIComponent(slug)}&grau=${grau}`)
      .then((r) => { const a = r?.aberto; const pg = a?.progresso || {}; if (a && (pg.passo || Object.keys(pg.respostas || {}).length)) { setRetomar(a); setBusy(false); } else novo(); })
      .catch(() => novo());
  }, [slug, grau]);  // eslint-disable-line react-hooks/exhaustive-deps

  const salvar = (passo: number, extra?: Partial<{ observacoes: string }>) => {  // guarda o ponto em que parou
    if (q) api(`${base}/${q.q_id}/progresso`, { method: "POST", body: JSON.stringify({ passo, respostas: resp, notas, observacoes: obs, ...(extra || {}) }) }).catch(() => {});
  };
  const ir = (n: number) => { setI(n); salvar(n); };

  const conferir = async () => {
    if (!q) return;
    setBusy(true); setErr("");
    salvar(i);
    try { setAv(await api<any>(`${base}/${q.q_id}/avaliar`, { method: "POST", body: JSON.stringify({ respostas: resp, notas, observacoes: obs }) })); }
    catch { setErr("Não foi possível conferir as escolhas."); } finally { setBusy(false); }
  };

  if (retomar) return (
    <View style={s.box} testID={`${testID}-quest-retomar`}>
      <Text style={s.h}>Você parou no meio do questionário</Text>
      <Text style={s.p}>Suas respostas foram guardadas. Você pode continuar de onde parou ou começar de novo com uma nova leitura da decisão.</Text>
      <Pressable testID={`${testID}-quest-continuar-parou`} onPress={() => continuar(retomar)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Continuar de onde parei</Text></Pressable>
      <Pressable testID={`${testID}-quest-recomecar`} onPress={novo} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Começar de novo</Text></Pressable>
    </View>
  );
  if (busy && !q) return <View style={s.box} testID={`${testID}-quest-carregando`}><ActivityIndicator color={colors.brandPrimary} /><Text style={s.p}>Lendo a decisão para preparar as perguntas…</Text></View>;
  if (!q) return (
    <View style={s.box}><Text style={[s.p, { color: colors.error }]}>{err}</Text>
      {!err.includes("CNIS") ? <Pressable onPress={onSemQuest} style={s.btn} accessibilityRole="button" testID={`${testID}-quest-sem`}><Text style={s.btnT}>Montar sem o questionário</Text></Pressable> : null}
      <Pressable onPress={onVoltar} style={s.btnO} accessibilityRole="button" testID={`${testID}-quest-voltar`}><Text style={s.btnOT}>Voltar</Text></Pressable></View>
  );
  const n = q.perguntas.length;
  const final = i >= n;
  const x = q.perguntas[Math.min(i, n - 1)];
  const etapasUsadas = q.etapas.filter((e) => q.perguntas.some((p) => p.etapa === e));
  const respondida = !!(resp[x.id] || "").trim();

  return (
    <View style={s.box} testID={`${testID}-quest`}>
      <Text style={s.h}>Você decide o rumo do documento</Text>
      <View style={s.barra}><View style={[s.barraOk, { width: `${Math.round((Math.min(i, n) / (n + 1)) * 100)}%` }]} /></View>
      <Text style={s.p} testID={`${testID}-quest-etapa`}>
        {final ? `Etapa final: observações` : `Etapa ${etapasUsadas.indexOf(x.etapa) + 1} de ${etapasUsadas.length}: ${x.etapa} · pergunta ${i + 1} de ${n}`}
      </Text>

      {!final ? (
        <View style={{ gap: spacing.xs }} testID={`${testID}-q-${x.id}`}>
          <Text style={s.t}>{x.texto}</Text>
          {x.fonte && !/^nenhum/i.test(x.fonte.trim()) ? <Text style={s.fonte} testID={`${testID}-q-${x.id}-fonte`}>Fonte: {x.fonte}</Text> : null}
          {x.porque ? <Text style={s.p}>{x.porque}</Text> : null}
          {x.tipo === "texto" ? (
            <TextInput testID={`${testID}-q-${x.id}-texto`} value={resp[x.id] || ""} onChangeText={(v) => { setResp({ ...resp, [x.id]: v }); setAv(null); }}
              style={s.input} multiline placeholder="Escreva aqui" placeholderTextColor={colors.muted} />
          ) : x.opcoes.map((o) => {
            const sel = resp[x.id] === o.id;
            return (
              <Pressable key={o.id} testID={`${testID}-q-${x.id}-${o.id}`} onPress={() => { setResp({ ...resp, [x.id]: o.id }); setAv(null); }}
                style={[s.op, sel && s.opSel]} accessibilityRole="radio" accessibilityState={{ selected: sel }}>
                <View style={[s.dot, sel && s.dotSel]} />
                <Text style={[s.opT, sel && { fontWeight: "700" }]}>{o.texto}</Text>
              </Pressable>
            );
          })}
          {comNota[x.id] ? (
            <TextInput testID={`${testID}-q-${x.id}-nota`} value={notas[x.id] || ""} onChangeText={(v) => setNotas({ ...notas, [x.id]: v })}
              style={s.input} multiline placeholder="Sua observação sobre esta pergunta" placeholderTextColor={colors.muted} />
          ) : (
            <Pressable testID={`${testID}-q-${x.id}-add-nota`} onPress={() => setComNota({ ...comNota, [x.id]: true })} style={s.link} accessibilityRole="button">
              <Text style={s.linkT}>Quero acrescentar uma observação</Text>
            </Pressable>
          )}
        </View>
      ) : (
        <View style={{ gap: spacing.xs }} testID={`${testID}-quest-final`}>
          <Text style={s.t}>Quer acrescentar algo ao recurso?</Text>
          <Text style={s.p}>Escreva o que não foi perguntado e que você quer que conste. Entra como declaração sua, não como documento.</Text>
          <TextInput testID={`${testID}-quest-obs`} value={obs} onChangeText={(v) => { setObs(v); setAv(null); }} style={[s.input, { minHeight: 96 }]} multiline maxLength={2000}
            placeholder="Observações ou adições (opcional)" placeholderTextColor={colors.muted} />
          {av ? (
            <View style={s.av} testID={`${testID}-quest-avaliacao`}>
              <Text style={s.t}>Conferência das suas escolhas</Text>
              {av.avisos.length ? av.avisos.map((a: string) => <Text key={a} style={[s.p, { color: colors.onSurface }]}>• {a}</Text>) : <Text style={s.p}>Suas escolhas estão de acordo com os documentos enviados.</Text>}
              {av.avisos.some((x: string) => x.startsWith("Para sustentar")) ? <Text style={s.p}>Você pode montar agora e enviar os documentos depois, gerando uma revisão.</Text> : null}
            </View>
          ) : null}
        </View>
      )}
      {err ? <Text style={[s.p, { color: colors.error }]}>{err}</Text> : null}

      {!final ? (
        <Pressable testID={`${testID}-quest-proxima`} disabled={!respondida} onPress={() => ir(i + 1)} style={[s.btn, !respondida && { opacity: 0.5 }]} accessibilityRole="button">
          <Text style={s.btnT}>{i + 1 === n ? "Ir para observações" : "Próxima pergunta"}</Text>
        </Pressable>
      ) : !av ? (
        <Pressable testID={`${testID}-quest-conferir`} disabled={busy} onPress={conferir} style={[s.btn, busy && { opacity: 0.5 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Conferir minhas escolhas</Text>}
        </Pressable>
      ) : (
        <Pressable testID={`${testID}-quest-continuar`} onPress={() => onPronto({ q_id: q.q_id, respostas: resp, notas, observacoes: obs })} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Continuar</Text></Pressable>
      )}
      <Pressable testID={`${testID}-quest-voltar`} onPress={() => (i > 0 ? ir(i - 1) : (salvar(i), onVoltar()))} style={s.btnO} accessibilityRole="button">
        <Text style={s.btnOT}>{i > 0 ? "Pergunta anterior" : "Voltar"}</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, lineHeight: 22 },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  fonte: { fontSize: fontSize.sm, color: colors.brandPrimary, fontWeight: "600", lineHeight: 20 },
  barra: { height: 6, borderRadius: 3, backgroundColor: colors.border, overflow: "hidden" },
  barraOk: { height: 6, backgroundColor: colors.brandPrimary },
  op: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  opSel: { borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  opT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 22 },
  dot: { width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: colors.muted },
  dotSel: { borderColor: colors.brandPrimary, backgroundColor: colors.brandPrimary },
  input: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, textAlignVertical: "top" },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  av: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
