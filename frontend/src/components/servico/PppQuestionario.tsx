import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Vin = { id: string; empresa: string; inicio: string; fim: string; funcao: string; atividades: string; agentes: string[] };
type Perg = { id: string; texto: string; opcoes: string[] };
type Sug = { id: string; empresa: string; funcao: string; nivel: string; texto: string };
const br = (x: string) => (/^\d{4}-\d{2}-\d{2}$/.test(x) ? x.split("-").reverse().join("/") : x);
const ROT: Record<string, string> = { sim: "Sim", nao: "Não", em_parte: "Em parte", nao_sei: "Não sei" };

/** Questionário opcional do PPP: pela função e pelas atividades de cada vínculo, sugere pedir a correção do PPP à empresa ou ir à Justiça. */
export function PppQuestionario({ casoId, versao }: { casoId: string; versao?: number }) {
  const [aberto, setAberto] = useState(false);
  const [q, setQ] = useState<{ vinculos: Vin[]; perguntas: Perg[] } | null>(null);
  const [resp, setResp] = useState<Record<string, Record<string, string>>>({});
  const [sug, setSug] = useState<Sug[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const base = `/casos/${encodeURIComponent(casoId)}/ppp-questionario`;
  const abrir = async () => {
    setAberto(!aberto);
    if (aberto) return;
    try { const x = await api<any>(base); setQ(x); setResp(x.respostas || {}); } catch { setErro("Não foi possível abrir o questionário agora."); }
  };
  const enviar = async () => {
    setBusy(true); setErro("");
    try { setSug((await api<{ sugestoes: Sug[] }>(base, { method: "POST", body: JSON.stringify({ respostas: resp }) })).sugestoes); }
    catch { setErro("Não foi possível analisar as respostas agora."); } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="ppp-quest" key={versao}>
      <Pressable onPress={abrir} style={s.cab} testID="ppp-quest-abrir" accessibilityRole="button" accessibilityState={{ expanded: aberto }}>
        <MaterialCommunityIcons name="clipboard-text-search-outline" size={20} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={s.h}>Questionário do PPP (opcional)</Text>
          <Text style={s.p}>Perguntas rápidas sobre a função e as atividades de cada vínculo para ver se o PPP precisa ser corrigido.</Text>
        </View>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={22} color={colors.onSurface} />
      </Pressable>
      {aberto && !q && !erro ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {aberto && q && !q.vinculos.length ? <Text style={s.p} testID="ppp-quest-vazio">Envie e analise o PPP acima: as perguntas aparecem por vínculo depois da leitura.</Text> : null}
      {aberto && q ? q.vinculos.map((v) => (
        <View key={v.id} style={s.vin} testID={`ppp-quest-vin-${v.id}`}>
          <Text style={s.lab}>{v.empresa}{v.inicio ? ` · ${br(v.inicio)} a ${v.fim ? br(v.fim) : "atual"}` : ""}</Text>
          {v.funcao ? <Text style={s.p}>Função: {v.funcao}</Text> : null}
          {v.atividades ? <Text style={s.p}>Atividades no PPP: {v.atividades}</Text> : null}
          {q.perguntas.map((p) => (
            <View key={p.id} style={{ gap: 4 }}>
              <Text style={[s.p, { color: colors.onSurface }]}>{p.texto}</Text>
              <View style={s.ops}>
                {p.opcoes.map((o) => { const on = resp[v.id]?.[p.id] === o; return (
                  <Pressable key={o} onPress={() => setResp((r) => ({ ...r, [v.id]: { ...(r[v.id] || {}), [p.id]: o } }))} style={[s.op, on && s.opOn]} testID={`ppp-quest-${v.id}-${p.id}-${o}`} accessibilityRole="radio" accessibilityState={{ checked: on }}>
                    <Text style={[s.opT, on && { color: colors.onBrandPrimary }]}>{ROT[o] || o}</Text>
                  </Pressable>); })}
              </View>
            </View>
          ))}
        </View>
      )) : null}
      {aberto && q?.vinculos.length ? (
        <Pressable onPress={enviar} disabled={busy} style={s.bt} testID="ppp-quest-analisar" accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Ver a sugestão</Text>}
        </Pressable>
      ) : null}
      {erro ? <Text style={[s.p, { color: colors.error }]}>{erro}</Text> : null}
      {sug ? sug.map((x) => (
        <View key={x.id} style={[s.sug, x.nivel === "ok" && { borderColor: colors.success }]} testID={`ppp-quest-sug-${x.id}`}>
          <Text style={s.lab}>{x.empresa}{x.funcao ? ` · ${x.funcao}` : ""}</Text>
          <Text style={[s.p, { color: colors.onSurface }]}>{x.texto}</Text>
        </View>
      )) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  h: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  vin: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  ops: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  op: { minHeight: 40, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  opOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  opT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  sug: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 2, borderColor: colors.warning },
});
