import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";

const quando = (s?: string) => (s ? new Date(s).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "");

/** Relatórios simplificados salvos: versão mais nova aberta, histórico com data, PDF (com a marca do escritório) e envio ao cliente por e-mail. */
export function RelatoriosSimplificados({ url, versao = 0, ficha, testID = "rel" }: { url: string; versao?: number; ficha?: boolean; testID?: string }) {
  const [rels, setRels] = useState<any[] | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any[]>(url).then(setRels).catch(() => setRels([])); }, [url]);
  useEffect(() => { load(); }, [load, versao]);
  if (rels === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!rels.length) return null;
  const r = rels.find((x) => x.rel_id === sel) || rels[0];
  const pdf = async () => Linking.openURL(`${API_URL}/api/office/relatorios-simplificados/${r.rel_id}/pdf?token=${encodeURIComponent((await getToken()) || "")}`);
  const enviar = async () => {
    setBusy(true); setMsg(null);
    try { const x = await api<any>(`/office/relatorios-simplificados/${r.rel_id}/enviar`, { method: "POST" }); setMsg({ ok: true, t: `Enviado para ${x.enviado_para}.` }); load(); }
    catch (e: any) { const m = String(e?.message || ""); const f = m.match(/"texto":\s*"([^"]+)"/); setMsg({ ok: false, t: f ? f[1] : "Não foi possível enviar agora. Tente de novo." }); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>{ficha ? "Relatórios simplificados" : "Relatório simplificado"}</Text>
      {rels.length > 1 || ficha ? (
        <View style={{ gap: spacing.xs }} testID={`${testID}-historico`}>
          <Text style={s.small}>Histórico: toque numa versão para ver.</Text>
          {rels.map((x, i) => { const on = x.rel_id === r.rel_id; return (
            <Pressable key={x.rel_id} testID={`${testID}-versao-${i}`} onPress={() => { setSel(x.rel_id); setMsg(null); }} style={[s.linha, on && s.linhaOn]} accessibilityRole="button" accessibilityState={{ selected: on }}>
              <Text style={[s.small, on && { color: colors.onBrandPrimary, fontWeight: "700" }]} numberOfLines={1}>
                {ficha ? `${x.caso || "Caso"} · versão ${rels.filter((y) => y.case_id === x.case_id && y.slug === x.slug && y.created_at <= x.created_at).length} · ` : `Versão ${x.versao} · `}{quando(x.created_at)}{x.enviado_em ? " · enviado" : ""}
              </Text>
            </Pressable>); })}
        </View>
      ) : null}
      {ficha ? null : <Text style={s.small}>{r.aviso}</Text>}
      <Text style={s.texto} selectable numberOfLines={ficha ? 6 : undefined} testID={`${testID}-texto`}>{r.texto}</Text>
      <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
        <Pressable testID={`${testID}-pdf`} onPress={pdf} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Abrir PDF</Text></Pressable>
        <Pressable testID={`${testID}-enviar`} onPress={enviar} disabled={busy} style={[s.btnO, busy && { opacity: 0.6 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>Enviar ao cliente</Text>}
        </Pressable>
      </View>
      {r.enviado_em ? <Text style={s.small} testID={`${testID}-enviado`}>Enviado para {r.enviado_para} em {quando(r.enviado_em)}.</Text> : null}
      {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID={`${testID}-msg`}>{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  texto: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  linha: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  linhaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  btnO: { flexGrow: 1, minHeight: 48, minWidth: 140, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
