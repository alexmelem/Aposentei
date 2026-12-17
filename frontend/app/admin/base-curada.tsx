import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { router, useFocusEffect } from "expo-router";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

const SEV: Record<string, string> = { BLOQUEANTE: "Bloqueante", ALERTA: "Alerta", INFORMATIVO: "Informativo" };
const PEND: [string, string][] = [["atos", "Atos a preencher"], ["teses", "Teses sem enunciado"], ["fichas", "Fichas aguardando revisão nominal"], ["pontos", "Pontos de recurso sem responsável"]];

/** Saúde da base: o que falta preencher, as divergências da revisão automática e o envio da planilha preenchida. */
export default function SaudeBase() {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [aberto, setAberto] = useState<string | null>(null);
  const load = useCallback(() => { api<any>("/admin/base-curada/saude").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);

  const revisar = async () => {
    setBusy("rev"); setMsg(null);
    try { setD(await api<any>("/admin/base-curada/revisar", { method: "POST" })); setMsg({ ok: true, t: "Revisão executada agora." }); }
    catch { setMsg({ ok: false, t: "Não foi possível rodar a revisão." }); } finally { setBusy(""); }
  };
  const enviar = async (tipo: "base" | "indice") => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy(tipo); setMsg(null);
    try {
      const res = await uploadForm(`${API_URL}/api/admin/base-curada/planilha`, { files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined } }, fields: { tipo }, headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.detail?.texto || "A planilha não abriu. A base atual continua valendo.");
      setD(j); setMsg({ ok: true, t: `Planilha ${a.name} carregada e conferida.` });
    } catch (e: any) { setMsg({ ok: false, t: String(e?.message || "Falha no envio.") }); } finally { setBusy(""); }
  };

  if (d === null) return <View style={s.center}><ActivityIndicator color={colors.brandPrimary} /></View>;
  if (d === false) return <View style={s.center}><Text style={s.p}>Não foi possível abrir a saúde da base.</Text></View>;
  const c = d.contagem;
  return (
    <View style={s.root}>
      <ScreenHeader title="Saúde da base" />
      <ScrollView style={{ flex: 1 }} contentContainerStyle={s.body} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="saude-base">
      <View style={[s.card, { borderColor: d.resumo.confere ? colors.success : colors.error }]} testID="saude-resumo">
        <Text style={s.h}>{d.resumo.confere ? "A base confere" : "A base tem divergências bloqueantes"}</Text>
        <Text style={s.p}>Versão {d.versao} · modo {d.modo === "producao" ? "produção" : "construção"} · trava {d.trava}</Text>
        <Text style={s.p}>{d.resumo.bloqueantes} achado(s) bloqueante(s) e {d.resumo.alertas} alerta(s).</Text>
        <Text style={s.p}>Atos citáveis: {c.atos_citaveis} de {c.atos} · teses: {c.teses} · sementes: {c.sementes} · pontos: {c.pontos} · índice: {c.indice} fichas ({c.fichas_aprovadas} aprovadas)</Text>
        <Text style={s.p}>Fora de uso (nunca indicadas): {c.fora_de_uso.join(", ") || "nenhuma"}</Text>
        {d.ultima_revisao ? <Text style={s.p}>Última revisão: {new Date(d.ultima_revisao.em).toLocaleString("pt-BR")} ({d.ultima_revisao.origem})</Text> : null}
      </View>

      <View style={s.row}>
        <Btn testID="saude-revisar" label="Rodar revisão agora" busy={busy === "rev"} onPress={revisar} />
        <Btn testID="saude-curadoria" label="Avaliar, corrigir e autorizar (curadoria)" busy={false} onPress={() => router.push("/admin/curadoria" as any)} outline />
      </View>
      <View style={s.row}>
        <Btn testID="saude-enviar-base" label="Enviar base preenchida" busy={busy === "base"} onPress={() => enviar("base")} outline />
        <Btn testID="saude-enviar-indice" label="Enviar índice de fichas" busy={busy === "indice"} onPress={() => enviar("indice")} outline />
      </View>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="saude-msg">{msg.t}</Text> : null}

      <Text style={s.h2}>Verificações</Text>
      {d.verificacoes.map((v: any) => (
        <Pressable key={v.codigo} testID={`saude-check-${v.codigo}`} onPress={() => setAberto(aberto === v.codigo ? null : v.codigo)} style={s.card} accessibilityRole="button">
          <View style={s.line}>
            <Text style={[s.tag, { color: v.confere ? colors.success : v.severidade === "BLOQUEANTE" ? colors.error : colors.brandPrimary }]}>{v.confere ? "Confere" : `${v.total} · ${SEV[v.severidade] || v.severidade}`}</Text>
            <Text style={[s.t, { flex: 1 }]}>{v.codigo} · {v.o_que_verifica}</Text>
          </View>
          {!v.confere && aberto === v.codigo ? (<>
            <Text style={s.p}>Ação: {v.acao}</Text>
            {v.achados.map((a: any, i: number) => <Text key={i} style={s.p}>• {a.registro}: {a.encontrado} (esperado: {a.esperado})</Text>)}
          </>) : null}
        </Pressable>
      ))}

      <Text style={s.h2}>O que falta preencher</Text>
      {PEND.map(([k, t]) => (
        <View key={k} style={s.card}>
          <Pressable testID={`saude-pend-${k}`} onPress={() => setAberto(aberto === k ? null : k)} accessibilityRole="button" style={{ minHeight: 44, justifyContent: "center" }}>
            <Text style={s.t}>{t}: {d.pendencias[k].length}</Text>
          </Pressable>
          {aberto === k ? d.pendencias[k].map((x: any) => (
            <Pressable key={x.codigo} testID={`saude-pend-item-${x.codigo}`} accessibilityRole="button" style={{ minHeight: 44, justifyContent: "center" }}
              onPress={() => router.push({ pathname: "/admin/curadoria", params: { tipo: { atos: "ato", teses: "tese", fichas: "ficha", pontos: "ponto" }[k] || "ato", codigo: x.codigo } } as any)}>
              <Text style={[s.p, { color: colors.brandPrimary }]}>• {x.codigo} {x.o_que || ""}: falta {x.faltam.join(", ")} · avaliar e corrigir ›</Text>
            </Pressable>
          )) : null}
        </View>
      ))}

      <Text style={s.h2}>Divergências abertas ({d.divergencias.length})</Text>
      {d.divergencias.length > 60 ? <Text style={s.p}>Mostrando 60 de {d.divergencias.length}; as bloqueantes aparecem primeiro.</Text> : null}
      {d.divergencias.slice(0, 60).map((x: any) => (
        <View key={x.chave} style={s.card} testID={`saude-div-${x.checagem}`}>
          <Text style={s.t}>{x.checagem} · {x.registro}</Text>
          <Text style={s.p}>Encontrado: {x.valor_encontrado} · esperado: {x.valor_esperado}</Text>
          <Text style={s.p}>Aberta em {new Date(x.aberta_em).toLocaleDateString("pt-BR")}{x.reincidencia ? ` · reincidência ${x.reincidencia}` : ""} · responsável: {x.responsavel || "a nomear"}</Text>
        </View>
      ))}

      {d.arquivos?.length ? <Text style={s.h2}>Planilhas enviadas</Text> : null}
      {d.arquivos?.map((a: any) => <Text key={a.sha256 + a.em} style={s.p}>• {a.nome} ({a.tipo}) · {new Date(a.em).toLocaleString("pt-BR")} · {a.por}{a.ativo ? " · em uso" : ""}</Text>)}
      </ScrollView>
    </View>
  );
}

function Btn({ label, onPress, busy, outline, testID }: { label: string; onPress: () => void; busy?: boolean; outline?: boolean; testID: string }) {
  return (
    <Pressable testID={testID} disabled={busy} onPress={onPress} style={[s.btn, outline && s.btnO]} accessibilityRole="button">
      {busy ? <ActivityIndicator color={outline ? colors.brandPrimary : colors.onBrandPrimary} /> : <Text style={[s.btnT, outline && { color: colors.brandPrimary }]}>{label}</Text>}
    </Pressable>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.sm, paddingBottom: spacing.xxl },
  center: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, marginTop: spacing.md },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  tag: { fontSize: fontSize.sm, fontWeight: "800" },
  line: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  btn: { flexGrow: 1, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnO: { backgroundColor: "transparent", borderWidth: 1, borderColor: colors.brandPrimary },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
