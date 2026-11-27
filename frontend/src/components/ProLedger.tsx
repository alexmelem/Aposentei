import { useCallback, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const LIQ: Record<string, string> = { COMPENSADO_SPLIT: "abatido no pagamento", QUITADO: "abatido no repasse", PRE_PAGO_DEBITADO: "pré-pago", BOLETO_ENCERRAMENTO_EMITIDO: "boleto emitido" };

/** Mural Financeiro Ledger do profissional: custo do sistema (UCs) por atendimento, valor que fica com ele e repasses da equipe. */
export function ProLedger() {
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => { api("/pro/ledger").then(setD).catch(() => setD({ entries: [], payouts: [], totais: {} })); }, []);
  useFocusEffect(load);
  if (!d) return null;
  const t = d.totais || {};
  return (
    <View style={styles.card} testID="pro-ledger">
      <Text style={styles.h}>Extrato do sistema (UCs)</Text>
      <Text style={styles.small}>Atendimentos {brl(t.atendimentos)} · Custo do sistema {brl(t.uc)} · Seu valor {brl(t.residual)}{t.a_repassar ? ` · A receber da equipe ${brl(t.a_repassar)}` : ""}</Text>
      {!d.entries.length ? <Text style={styles.small}>Nenhum atendimento pago pela sua agenda ainda.</Text> : d.entries.map((e: any) => (
        <View key={e.id} style={styles.row} testID={`ledger-${e.id}`}>
          <Text style={styles.t}>{new Date(e.criado_em).toLocaleDateString("pt-BR")} · {brl(e.valor_atendimento)}</Text>
          <Text style={styles.small}>UCs {brl(e.uc_liquido)} ({LIQ[e.status_liquidacao] || e.status_liquidacao}) · você: {brl(e.residual_profissional)}</Text>
        </View>
      ))}
      {d.payouts.map((p: any) => (
        <Text key={p.payout_id} style={styles.small}>Repasse {p.client_name}: {brl(p.value)} · {p.status === "a_pagar" ? "a receber" : "pago"}</Text>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { gap: 2, paddingVertical: 4, borderTopWidth: 1, borderTopColor: colors.border },
  t: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "700" },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
});
