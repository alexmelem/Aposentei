import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { RelatoriosSimplificados } from "@/src/components/pecas/RelatoriosSimplificados";

/** Trilha do parecer: sem perfil de advogado nem OAB, entrega relatório simplificado (com histórico; no escritório, PDF e envio ao cliente). */
export function RelatorioTrilha({ casoId, slug }: { casoId: string; slug: string }) {
  const base = `/casos/${encodeURIComponent(casoId)}/servicos/${slug}/relatorio-simplificado`;
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [v, setV] = useState(0);
  const [sel, setSel] = useState<string | null>(null);
  const load = useCallback(() => { api<any>(base).then(setD).catch(() => setD(false)); }, [base]);
  useEffect(() => { load(); }, [load]);
  if (!d || !d.simplificado) return null;  // advogado ou OAB: parecer completo, sem este quadro
  const doEscritorio = casoId !== "meu-caso";
  const gerar = async () => {
    setBusy(true); setErr(null);
    try { await api(base, { method: "POST" }); setV((x) => x + 1); setSel(null); load(); }
    catch (e: any) { const m = String(e?.message || ""); const f = m.match(/"texto":\s*"([^"]+)"/); setErr(f ? f[1] : "A IA não respondeu agora. Tente de novo em instantes."); }
    finally { setBusy(false); }
  };
  const ult = d.relatorios[0];
  const ver = d.relatorios.find((x: any) => x.rel_id === sel) || ult;
  return (
    <View style={s.card} testID="trilha-relatorio-simplificado">
      <Text style={s.t}>Relatório simplificado com IA</Text>
      <Text style={s.small}>{d.aviso}</Text>
      <Pressable testID="trilha-relatorio-gerar" onPress={gerar} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{ult ? "Gerar novo relatório" : "Gerar relatório simplificado"}</Text>}
      </Pressable>
      {busy ? <Text style={s.small}>Preparando o relatório com a IA.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID="trilha-relatorio-erro">{err}</Text> : null}
      {doEscritorio ? <RelatoriosSimplificados url={`/office/cases/${casoId}/relatorios-simplificados?slug=${slug}`} versao={v} testID="trilha-relatorio" />
        : ver ? (<>
          {d.relatorios.length > 1 ? <View style={{ gap: spacing.xs }} testID="trilha-relatorio-historico">
            <Text style={s.small}>Histórico: toque numa versão para ver.</Text>
            {d.relatorios.map((x: any, i: number) => { const on = x.rel_id === ver.rel_id; return (
              <Pressable key={x.rel_id} testID={`trilha-relatorio-versao-${i}`} onPress={() => setSel(x.rel_id)} style={[s.linha, on && s.linhaOn]} accessibilityRole="button" accessibilityState={{ selected: on }}>
                <Text style={[s.small, on && { color: colors.onBrandPrimary, fontWeight: "700" }]}>Versão {x.versao} · {new Date(x.created_at).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })}</Text>
              </Pressable>); })}
          </View> : null}
          <Text style={s.texto} selectable testID="trilha-relatorio-texto">{ver.texto}</Text>
        </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  texto: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  linha: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  linhaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
