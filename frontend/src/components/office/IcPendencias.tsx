import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",")}`;

/** Quadro de pendências do Integra Contador (mensagens novas, procurações vencendo, sem procuração) e faturas do consumo. */
export function IcPendencias({ versao = 0 }: { versao?: number }) {
  const [p, setP] = useState<any>(null);
  const [f, setF] = useState<any>(null);
  const carregar = useCallback(() => {
    api<any>("/office/integra-contador/pendencias").then(setP).catch(() => setP(null));
    api<any>("/office/integra-contador/faturas").then(setF).catch(() => setF(null));
  }, []);
  useEffect(carregar, [carregar, versao]);
  if (!p) return null;

  const Bloco = ({ titulo, cor, itens, extra, id }: { titulo: string; cor: string; itens: any[]; extra: (x: any) => string; id: string }) =>
    itens.length ? (
      <View style={[s.bloco, { borderLeftColor: cor }]} testID={`ic-pend-${id}`}>
        <Text style={[s.bt, { color: cor }]}>{titulo} ({itens.length})</Text>
        {itens.slice(0, 8).map((x) => <Text key={x.vinc_id} style={s.small} numberOfLines={1}>{x.nome} · {extra(x)}</Text>)}
        {itens.length > 8 ? <Text style={s.small}>e mais {itens.length - 8}</Text> : null}
      </View>
    ) : null;

  return (
    <View style={s.box} testID="ic-pendencias">
      <Text style={s.h}>Pendências {p.total ? `(${p.total})` : ""}</Text>
      {!p.total ? <Text style={[s.small, { color: colors.success }]} testID="ic-pend-vazio">Nada pendente nos clientes vinculados.</Text> : null}
      <View style={s.grade}>
        <Bloco id="msgs" titulo="Mensagens novas no e-CAC" cor={colors.brandPrimary} itens={p.mensagens} extra={(x) => x.documento} />
        <Bloco id="vencendo" titulo="Procurações vencendo" cor={colors.warning} itens={p.vencendo} extra={(x) => (x.dias < 0 ? `venceu em ${x.ate}` : `vence em ${x.ate}`)} />
        <Bloco id="sem" titulo="Sem procuração ativa ou não verificada" cor={colors.error} itens={p.sem_procuracao} extra={(x) => (x.status === "nao_verificada" ? "verificar" : x.documento)} />
      </View>
      {f && f.faturas.length ? (
        <View style={s.fat} testID="ic-faturas">
          <Text style={s.bt}>Faturas do consumo</Text>
          <Text style={s.small}>A faturar: {f.a_faturar.requisicoes} requisição(ões) · {brl(f.a_faturar.valor_centavos)} (cobrado no início do mês seguinte; abaixo de R$ 5,00 acumula)</Text>
          {f.faturas.map((x: any) => (
            <View key={x.fatura_id} style={s.fl}>
              <Text style={[s.small, { flex: 1 }]} numberOfLines={1}>{x.meses.map((m: string) => `${m.slice(5)}/${m.slice(0, 4)}`).join(", ")} · {brl(x.valor_centavos)}</Text>
              {x.status === "paga" ? <Text style={[s.small, { color: colors.success, fontWeight: "700" }]}>Paga</Text> : x.invoice_url ? (
                <Pressable onPress={() => Linking.openURL(x.invoice_url)} style={s.pagar} testID={`ic-fatura-pagar-${x.fatura_id}`} accessibilityRole="link"><Text style={s.pagarT}>Pagar</Text></Pressable>
              ) : <Text style={s.small}>Aberta</Text>}
            </View>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, paddingVertical: spacing.xs },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  bt: { fontSize: 14, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  bloco: { flexGrow: 1, flexBasis: 220, borderLeftWidth: 4, borderRadius: radius.sm, padding: spacing.sm, backgroundColor: colors.surfaceSecondary, gap: 2 },
  fat: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  fl: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  pagar: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.pill, backgroundColor: colors.brandPrimary, justifyContent: "center" },
  pagarT: { fontSize: 14, fontWeight: "800", color: colors.onBrandPrimary },
});
