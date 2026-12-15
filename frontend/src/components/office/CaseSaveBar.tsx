import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";

const ERROS: Record<string, string> = {
  saldo_insuficiente: "Saldo de créditos insuficiente. Compre créditos em Meu escritório.",
  servico_de_beneficio_do_trabalhador: "O perfil empresa não usa serviço de benefício do trabalhador.",
  so_perfil_empresa: "Esta ferramenta é do perfil empresa.",
  conflito: "Há conflito de interesses pendente neste caso. Resolva no caso antes de salvar.",
  consentimento_sensivel_ausente: "Falta o consentimento para dado sensível.",
};

/** Escolhe o caso, grava o resultado como nova versão (cobra o serviço uma vez por caso) e baixa o PDF com a marca do escritório. */
export function CaseSaveBar({ office, ferramenta, entrada, disabled }: { office: string; ferramenta: string; entrada: any; disabled?: boolean }) {
  const h = { headers: { "X-Office-Id": office } };
  const [cases, setCases] = useState<any[] | null>(null);
  const [cid, setCid] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api<any[]>("/office/cases", h).then((r) => { setCases(r); if (r.length === 1) setCid(r[0].case_id); }).catch(() => setCases([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [office]);
  const chave = JSON.stringify(entrada);
  useEffect(() => { setOk(null); setErr(null); }, [ferramenta, chave]);

  const salvar = async () => {
    if (!cid) return;
    setBusy(true); setErr(null); setOk(null);
    try { setOk(await api<any>(`/office/cases/${cid}/ferramentas`, { method: "POST", body: JSON.stringify({ ferramenta, entrada }), ...h })); }
    catch (e: any) {
      const m = String(e?.message || "");
      setErr(Object.entries(ERROS).find(([k]) => m.includes(k))?.[1] || "Não foi possível salvar agora. Tente de novo.");
    } finally { setBusy(false); }
  };
  const pdf = async () => {
    try {
      const r = await api<any>(`/office/versions/${ok.versao.version_id}/pdf-link`, { method: "POST", ...h });
      const url = `${API_URL}${r.url}`;
      if (Platform.OS === "web") (globalThis as any).location.assign(url); else await Linking.openURL(url);  // anexo: baixa sem sair da tela
    } catch { setErr("Não foi possível gerar o PDF agora."); }
  };

  return (
    <View style={s.box} testID="case-save-bar">
      <Text style={s.label}>Salvar no caso</Text>
      {cases === null ? <ActivityIndicator color={colors.brandPrimary} /> : !cases.length ? (
        <Text style={s.small}>Nenhum caso ainda. Crie um caso em Meu escritório para salvar este resultado.</Text>
      ) : (
        <View style={s.wrap}>{cases.slice(0, 40).map((c) => (
          <Pressable key={c.case_id} testID={`save-case-${c.case_id}`} accessibilityRole="button" onPress={() => setCid(c.case_id)} style={[s.chip, cid === c.case_id && s.chipOn]}>
            <Text style={[s.chipT, cid === c.case_id && { color: colors.onBrandPrimary }]} numberOfLines={3}>{c.title}</Text>
          </Pressable>
        ))}</View>
      )}
      <Pressable testID="save-to-case" style={[s.btn, (!cid || disabled || busy) && { opacity: 0.5 }]} disabled={!cid || disabled || busy} onPress={salvar}>
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar como nova versão</Text>}
      </Pressable>
      {err ? <Text testID="save-error" style={[s.small, { color: colors.error, fontWeight: "700" }]}>{err}</Text> : null}
      {ok ? (
        <View testID="save-result" style={{ gap: spacing.xs }}>
          <Text style={s.small}>Versão {ok.versao.version} gravada · código {String(ok.versao.hash).slice(0, 12)}…</Text>
          <Text style={s.small}>{ok.cobranca.ja_cobrado_no_caso ? "Serviço já cobrado neste caso: sem novo débito." : `Cobrado: ${ok.cobranca.creditos} crédito(s).`}</Text>
          <Pressable testID="download-pdf" style={s.outline} onPress={pdf}><Text style={s.outlineT}>Baixar PDF</Text></Pressable>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { flexGrow: 1, minHeight: 44, paddingHorizontal: spacing.sm, alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, justifyContent: "center", maxWidth: "100%", paddingVertical: spacing.xs },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
