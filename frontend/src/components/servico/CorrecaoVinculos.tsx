import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { msgErro } from "@/src/utils/erro";
import { api } from "@/src/utils/api";
import { EmitirRelatorio } from "./EmitirRelatorio";

const dt = (iso?: string | null) => (iso ? iso.split("-").reverse().join("/") : "hoje (em aberto)");
const ROT: Record<string, string> = { ausente_cnis: "Falta no CNIS", sem_fim: "Sem data de saída no CNIS", inicio: "Início diferente", fim: "Saída diferente", ausente_ctps: "Só no CNIS" };

/** Correção guiada de vínculos: CNIS x CTPS, com o problema, como corrigir e os documentos de cada divergência. */
export function CorrecaoVinculos({ caseId, testID }: { caseId?: string; testID: string }) {
  const [cnis, setCnis] = useState("");
  const [ctps, setCtps] = useState("");
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [req, setReq] = useState<any>(null);
  const requerimento = async () => {
    setBusy(true); setErr("");
    try { setReq(await api<any>("/office/vinculos/requerimento", { method: "POST", body: JSON.stringify({ cnis, ctps, case_id: caseId || null }) })); }
    catch (e: any) { setErr(msgErro(e, "Não foi possível montar o requerimento.")); }
    finally { setBusy(false); }
  };
  const comparar = async () => {
    setBusy(true); setErr("");
    try { setR(await api<any>("/office/vinculos/comparar", { method: "POST", body: JSON.stringify({ cnis, ctps, case_id: caseId || null }) })); }
    catch (e: any) { setErr(msgErro(e, "Não foi possível comparar agora.")); }
    finally { setBusy(false); }
  };
  const caixa = (v: string, set: (x: string) => void, rot: string, k: string) => (
    <View style={{ gap: 4 }}>
      <Text style={s.lbl}>{rot}</Text>
      <TextInput testID={`${testID}-${k}`} value={v} onChangeText={set} multiline placeholder={k === "cnis" ? "Empregador; 01/03/2001; 30/06/2005\nOutro empregador; 10/08/2005; ; 05/2009" : "Empregador; 01/03/2001; 30/06/2005"} placeholderTextColor={colors.muted} style={s.input} />
    </View>
  );
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Correção guiada de vínculos</Text>
      <Text style={s.small}>Um vínculo por linha: empregador; data de entrada; data de saída (vazia se está aberto). No CNIS, informe também a última contribuição (mm/aaaa): vínculo sem saída conta até ela. Datas com até 30 dias de diferença contam como iguais.</Text>
      {caixa(cnis, setCnis, "Vínculos do CNIS", "cnis")}
      {caixa(ctps, setCtps, "Vínculos da carteira (CTPS)", "ctps")}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      <Pressable testID={`${testID}-comparar`} onPress={comparar} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Comparar e ver como corrigir</Text>}
      </Pressable>
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          <Text style={[s.res, { color: r.sem_divergencia ? colors.success : colors.onSurface }]}>{r.resumo}</Text>
          {r.divergencias.map((x: any, i: number) => (
            <View key={i} style={s.item} testID={`${testID}-div-${i}`}>
              <Text style={s.tag}>{ROT[x.tipo]}</Text>
              <Text style={s.rt}>{x.empregador}</Text>
              <Text style={s.small}>CNIS: {x.cnis ? `${dt(x.cnis.inicio)} a ${dt(x.cnis.fim)}` : "não consta"} · Carteira: {x.ctps ? `${dt(x.ctps.inicio)} a ${dt(x.ctps.fim)}` : "não consta"}</Text>
              <Text style={s.p}>{x.problema}{x.impacto_meses ? ` Pode somar cerca de ${x.impacto_meses} meses de contribuição.` : ""}</Text>
              <Text style={s.p}><Text style={{ fontWeight: "800" }}>Como corrigir: </Text>{x.como_corrigir}</Text>
              <Text style={s.small}>Documentos: {x.documentos}.</Text>
            </View>
          ))}
          <EmitirRelatorio titulo="Correção de vínculos (CNIS x Carteira)" servico="correcao-vinculos" testID={`${testID}-relatorio`} linhas={() => [r.resumo, "",
            ...r.divergencias.flatMap((x: any, i: number) => [`${i + 1}. ${ROT[x.tipo]} — ${x.empregador}`, `   CNIS: ${x.cnis ? `${dt(x.cnis.inicio)} a ${dt(x.cnis.fim)}` : "não consta"} · Carteira: ${x.ctps ? `${dt(x.ctps.inicio)} a ${dt(x.ctps.fim)}` : "não consta"}`,
              `   ${x.problema}`, `   Como corrigir: ${x.como_corrigir}`, `   Documentos: ${x.documentos}`])]} />
          {r.divergencias.some((x: any) => x.tipo !== "ausente_ctps") ? (
            <Pressable testID={`${testID}-requerimento`} onPress={requerimento} disabled={busy} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Montar o requerimento ao INSS</Text></Pressable>
          ) : null}
          {req ? (
            <View style={s.item} testID={`${testID}-req`}>
              {req.paragrafos.map((p: string, i: number) => <Text key={i} selectable style={s.p}>{p}</Text>)}
              <Text style={s.lbl}>Como protocolar</Text>
              {req.como_protocolar.map((p: string, i: number) => <Text key={i} style={s.small}>{i + 1}. {p}</Text>)}
            </View>
          ) : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  lbl: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 110, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, fontSize: 15, color: colors.onSurface, textAlignVertical: "top" },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
  res: { fontSize: fontSize.base, fontWeight: "800" },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  tag: { fontSize: 13, fontWeight: "800", color: colors.warning },
  rt: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
});
