import { useEffect, useState } from "react";
import { Text, View, StyleSheet } from "react-native";
import { colors, fontSize, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { ComprarLeituras } from "@/src/components/servico/ComprarLeituras";

/** Saldo de leituras com IA do assinante: quantas ainda cabem no crédito atual e quantos créditos sobram no mês. */
export function SaldoLeituras({ escritorio, acabou, testID = "saldo-leituras" }: { escritorio: boolean; acabou?: boolean; testID?: string }) {
  const [d, setD] = useState<any>(null);
  const [v, setV] = useState(0);
  useEffect(() => { api<any>(escritorio ? "/espaco/leituras" : "/me/leituras").then(setD).catch(() => {}); }, [escritorio, v]);
  if (!d || !d.assinatura || d.isento) return null;
  const resto = d.restam_no_credito;
  const semCredito = acabou || (resto === 0 && d.creditos_restantes === 0 && !d.avulsos);  // a próxima leitura precisaria de um crédito que não há
  if (semCredito) return <ComprarLeituras escritorio={escritorio} pacotes={d.pacotes} porCredito={d.por_credito} onComprou={() => setV((x) => x + 1)} testID={`${testID}-comprar`} />;
  return (
    <View style={s.box} testID={testID} accessibilityLabel="Saldo de leituras com IA">
      <Text style={s.t}>
        {resto > 0 ? `Restam ${resto} leitura${resto > 1 ? "s" : ""} com IA no crédito atual` : `A próxima leitura com IA usa 1 crédito e libera ${d.por_credito} leituras`}
      </Text>
      <Text style={s.p}>
        1 crédito = {d.por_credito} leituras de documento · {d.feitas_mes} lida{d.feitas_mes === 1 ? "" : "s"} este mês
        {d.creditos_restantes != null ? ` · ${d.creditos_restantes} crédito${d.creditos_restantes === 1 ? "" : "s"} sobrando no mês` : ""}
      </Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: 2, padding: spacing.sm, borderRadius: 10, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.divider },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 12, color: colors.muted, lineHeight: 18 },
});
