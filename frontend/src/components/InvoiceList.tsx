import { useCallback, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Inv = { payment_id: string; status: string; value: number; description?: string; error?: string; pdf_url?: string; number?: string; created_at: string };

const LABEL: Record<string, string> = {
  ENVIANDO: "Enviando ao Asaas", SCHEDULED: "Agendada", SYNCHRONIZED: "Enviada à prefeitura", AUTHORIZED: "Emitida",
  PROCESSING_CANCELLATION: "Cancelando", CANCELED: "Cancelada", CANCELLATION_DENIED: "Cancelamento negado", ERROR: "Erro na prefeitura", ERRO_ENVIO: "Erro ao enviar",
};

/** Últimas notas fiscais emitidas automaticamente, com opção de tentar de novo quando der erro. */
export function InvoiceList() {
  const [rows, setRows] = useState<Inv[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const load = useCallback(() => { api<Inv[]>("/admin/invoices").then(setRows).catch(() => setRows([])); }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const retry = async (id: string) => {
    setBusy(id);
    try { await api(`/admin/invoices/${id}/retry`, { method: "POST" }); } catch {} finally { setBusy(null); load(); }
  };

  if (!rows) return null;
  return (
    <View style={styles.box} testID="nf-list">
      <Text style={styles.h}>Últimas notas</Text>
      {rows.length === 0 ? <Text style={styles.muted}>Nenhuma nota emitida ainda.</Text> : rows.slice(0, 20).map((r) => {
        const err = r.status === "ERRO_ENVIO" || r.status === "ERROR";
        return (
          <View key={r.payment_id} style={styles.row} testID={`nf-row-${r.payment_id}`}>
            <Text style={styles.t}>{new Date(r.created_at).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" })} — R$ {Number(r.value || 0).toFixed(2).replace(".", ",")}</Text>
            <Text style={[styles.status, { color: err ? colors.error : colors.success }]}>{LABEL[r.status] || r.status}{r.number ? ` nº ${r.number}` : ""}</Text>
            {r.error ? <Text style={styles.muted}>{r.error}</Text> : null}
            <View style={styles.actions}>
              {r.pdf_url ? <Pressable onPress={() => Linking.openURL(r.pdf_url!)} style={styles.btn}><Text style={styles.btnT}>Ver nota</Text></Pressable> : null}
              {r.status === "ERRO_ENVIO" || (r.status === "ENVIANDO" && Date.now() - new Date(r.created_at).getTime() > 10 * 60 * 1000) ? (
                <Pressable testID={`nf-retry-${r.payment_id}`} onPress={() => retry(r.payment_id)} disabled={busy === r.payment_id} style={styles.btn}>
                  <Text style={styles.btnT}>{busy === r.payment_id ? "Enviando..." : "Tentar de novo"}</Text>
                </Pressable>
              ) : null}
            </View>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.sm, marginTop: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  row: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  t: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "700" },
  status: { fontSize: fontSize.base, fontWeight: "700" },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  actions: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  btn: { minHeight: 44, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
