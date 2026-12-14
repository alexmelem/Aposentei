import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text } from "react-native";
import { colors, fontSize, radius } from "@/src/theme";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { API_URL, api, getToken } from "@/src/utils/api";

/** Todo serviço emite o seu relatório em PDF, sem gastar crédito (a IA, quando usada, já foi cobrada no próprio serviço). */
export function EmitirRelatorio({ titulo, servico, linhas, dados, testID }: { titulo: string; servico: string; linhas: () => string[]; dados?: any; testID: string }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(false);
  const emitir = async () => {
    setBusy(true); setErr(false);
    try {
      const r = await api<any>("/relatorio", { method: "POST", body: JSON.stringify({ titulo, servico, dados, linhas: linhas().filter((x) => x != null).slice(0, 400) }) });
      await baixarPdf(`${API_URL}/api/relatorio/${r.rel_id}/pdf?token=${encodeURIComponent((await getToken()) || "")}`, titulo);
    } catch { setErr(true); } finally { setBusy(false); }
  };
  return (<>
    <Pressable testID={testID} onPress={emitir} disabled={busy} style={s.btn} accessibilityRole="button">
      {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.t}>Emitir o relatório (PDF)</Text>}
    </Pressable>
    {err ? <Text style={s.err}>Não foi possível emitir agora. Tente de novo.</Text> : null}
  </>);
}

const s = StyleSheet.create({
  btn: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  err: { fontSize: 14, color: colors.error },
});
