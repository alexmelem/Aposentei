import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, spacing } from "@/src/theme";
import { api, usoMotorOuvintes } from "@/src/utils/api";
import { ComprarLeituras } from "@/src/components/servico/ComprarLeituras";

/** Saldo de uma função pesada do motor no espaço Empresa: quantos usos ainda cabem no crédito atual; acabou a franquia, oferece o pacote. */
export function SaldoMotor({ funcao, versao = 0, acabou, testID = `saldo-motor-${funcao}` }: { funcao: string; versao?: number; acabou?: boolean; testID?: string }) {
  const [d, setD] = useState<any>(null);
  const [v, setV] = useState(0);
  useEffect(() => { api<any>(`/espaco/motor-uso?funcao=${funcao}`).then(setD).catch(() => {}); }, [funcao, versao, v]);
  useEffect(() => { const f = () => setTimeout(() => setV((x) => x + 1), 600); usoMotorOuvintes.add(f); return () => { usoMotorOuvintes.delete(f); }; }, []);
  if (!d || !d.assinatura || d.isento) return null;
  const resto = d.restam_no_credito;
  if (acabou || (resto === 0 && d.creditos_restantes === 0 && !d.avulsos)) {
    return <ComprarLeituras escritorio pacotes={d.pacotes} porCredito={d.por_credito} unidade={`usos de ${d.nome.toLowerCase()}`} onComprou={() => setV((x) => x + 1)} testID={`${testID}-comprar`} />;
  }
  return (
    <View style={s.box} testID={testID} accessibilityLabel={`Saldo de ${d.nome}`}>
      <Text style={s.t}>{resto > 0 ? `${d.nome}: restam ${resto} uso${resto > 1 ? "s" : ""} no crédito atual` : `${d.nome}: o próximo uso abre 1 crédito com ${d.por_credito} usos`}</Text>
      <Text style={s.p}>
        1 crédito = {d.por_credito} usos · {d.feitas_mes} este mês
        {d.creditos_restantes != null ? ` · ${d.creditos_restantes} crédito${d.creditos_restantes === 1 ? "" : "s"} sobrando no mês` : ""}
      </Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: 2, padding: spacing.sm, borderRadius: 10, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.divider },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: 12, color: colors.muted, lineHeight: 18 },
});
