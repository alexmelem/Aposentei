import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Na petição inicial: mostra o valor da causa do último cálculo de atrasados do caso, que vai no texto e anexado ao PDF. */
export function AtrasadosNaPeca({ casoId }: { casoId: string }) {
  const [c, setC] = useState<any>(undefined);
  useEffect(() => {
    api<{ calculo: any }>(`/casos/${encodeURIComponent(casoId)}/atrasados/ultimo`).then((r) => setC(r.calculo)).catch(() => setC(undefined));
  }, [casoId]);
  if (c === undefined) return null;
  return (
    <View style={[s.box, { borderColor: c ? colors.success : colors.border }]} testID="peca-atrasados">
      <MaterialCommunityIcons name={c ? "calculator-variant-outline" : "information-outline"} size={22} color={c ? colors.success : colors.muted} />
      <Text style={s.t}>
        {c ? `Valor da causa: ${brl(c.valor_causa)} (atrasados corrigidos com juros + 12 vincendas). Este valor entra na petição e o cálculo de atrasados vai anexado ao PDF.`
          : "Sem cálculo de atrasados neste caso: o valor da causa ficará para preencher. Calcule em Média e rendimentos > Cálculo de atrasados antes de montar a petição."}
      </Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.sm, borderWidth: 1, borderRadius: radius.md, backgroundColor: colors.surface },
  t: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
});
