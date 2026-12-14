import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Recolhivel } from "./Recolhivel";

/** Regras de aposentadoria: o que foi cumprido em cada requisito, e as regras inaplicáveis com o motivo. */
export function RegrasTabela({ url, testID }: { url: string; testID: string }) {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api<any>(url).then(setD).catch(() => setD({})); }, [url]);
  const ra: any[] = d?.regras_analise || [];
  if (!ra.length) return null;
  const ina: any[] = d?.inaplicaveis || [];
  const ok = ra.filter((x) => x.cumpre).length;
  return (
    <Recolhivel titulo={`Regras de aposentadoria (${ok} de ${ra.length} cumpridas)`} resumo={`${ra.length + ina.length} regras analisadas, ${ina.length} inaplicáveis`} testID={testID}>
      {ra.map((x, i) => (
        <View key={i} style={s.card} testID={`${testID}-regra-${i}`}>
          <View style={s.top}>
            <Text style={s.nome}>{x.regra}</Text>
            <Text style={[s.pill, { backgroundColor: x.cumpre ? colors.success : colors.warning }]}>{x.cumpre ? "Cumpre hoje" : "Falta"}</Text>
          </View>
          {x.artigo ? <Text style={s.small}>{x.artigo}</Text> : null}
          {!x.cumpre && x.quando ? <Text style={s.small}>{x.quando}</Text> : null}
          {(x.itens || []).map((it: any, j: number) => (
            <View key={j} style={{ gap: 2 }}>
              <Text style={s.small}><Text style={{ fontWeight: "800" }}>{it.ok ? "✓" : "!"} {it.rotulo}</Text>: {it.tem} / {it.precisa}{!it.ok && it.falta ? ` · faltam ${it.falta}` : ""}</Text>
              <View style={s.trilho}><View style={[s.barra, { width: `${Math.max(4, Math.min(100, it.pct ?? (it.ok ? 100 : 50)))}%`, backgroundColor: it.ok ? colors.success : colors.warning }]} /></View>
            </View>
          ))}
        </View>
      ))}
      {ina.length ? <Text style={s.h}>Inaplicáveis</Text> : null}
      {ina.map((x, i) => <Text key={i} style={s.small}>• <Text style={{ fontWeight: "800" }}>{x.nome}</Text> ({x.fundamento}): {x.motivo}</Text>)}
    </Recolhivel>
  );
}

const s = StyleSheet.create({
  card: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, gap: 4, marginBottom: spacing.sm },
  top: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  nome: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  pill: { color: colors.onBrandPrimary, fontSize: 12, fontWeight: "800", paddingHorizontal: 8, paddingVertical: 3, borderRadius: 10, overflow: "hidden" },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  trilho: { height: 6, borderRadius: 3, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  barra: { height: 6, borderRadius: 3 },
});
