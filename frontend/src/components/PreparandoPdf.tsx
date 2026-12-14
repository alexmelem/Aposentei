import { useEffect, useState } from "react";
import { ActivityIndicator, Modal, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { ETAPAS, Preparo, abrirPreparado, baixarPdf, fecharPreparo, ouvirPreparo } from "@/src/utils/baixarPdf";

/** Janela “Preparando o relatório”: etapas com barra de andamento e, no fim, o botão para abrir. */
export function PreparandoPdf() {
  const [p, setP] = useState<Preparo>(null);
  useEffect(() => ouvirPreparo(setP), []);
  if (!p) return null;
  const pronto = p.etapa >= 3;
  const pct = p.erro ? 100 : [15, 45, 75, 100][p.etapa];
  return (
    <Modal transparent animationType="fade" visible onRequestClose={fecharPreparo}>
      <View style={s.fundo}>
        <View style={s.card} testID="preparando-pdf">
          <Text style={s.h}>{p.erro ? "Não foi possível preparar" : pronto ? "Relatório pronto" : "Preparando o relatório"}</Text>
          <Text style={s.sub}>{p.titulo}</Text>
          <View style={s.trilho}><View style={[s.barra, { width: `${pct}%`, backgroundColor: p.erro ? colors.error : pronto ? colors.success : colors.brandPrimary }]} /></View>
          {ETAPAS.map((t, i) => {
            const feito = i < p.etapa || pronto;
            const agora = i === p.etapa && !pronto && !p.erro;
            return (
              <View key={t} style={s.linha} testID={`preparando-etapa-${i}`}>
                {agora ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name={feito ? "check-circle" : "circle-outline"} size={22} color={feito ? colors.success : colors.muted} />}
                <Text style={[s.t, !feito && !agora && { color: colors.muted }]}>{t}</Text>
              </View>
            );
          })}
          {!pronto && !p.erro ? <Text style={s.sub}>Leva poucos segundos. Não feche esta janela.</Text> : null}
          {p.erro ? <Text style={[s.sub, { color: colors.error }]}>A conexão falhou ou o servidor demorou demais. Tente de novo.</Text> : null}
          {pronto ? (
            <Pressable testID="preparando-abrir" onPress={abrirPreparado} style={s.btn} accessibilityRole="button">
              <MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.onBrandPrimary} /><Text style={s.btnT}>Abrir o relatório</Text>
            </Pressable>
          ) : p.erro ? (
            <Pressable testID="preparando-tentar" onPress={() => baixarPdf(p.url, p.titulo)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Tentar de novo</Text></Pressable>
          ) : null}
          <Pressable testID="preparando-fechar" onPress={fecharPreparo} style={s.sec} accessibilityRole="button"><Text style={s.secT}>{pronto || p.erro ? "Fechar" : "Cancelar"}</Text></Pressable>
        </View>
      </View>
    </Modal>
  );
}

const s = StyleSheet.create({
  fundo: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", alignItems: "center", justifyContent: "center", padding: spacing.lg },
  card: { width: "100%", maxWidth: 420, backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.sm },
  h: { fontSize: 20, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted },
  trilho: { height: 10, borderRadius: 5, backgroundColor: colors.surfaceTertiary, overflow: "hidden", marginVertical: spacing.xs },
  barra: { height: 10, borderRadius: 5 },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 32 },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  btn: { flexDirection: "row", gap: spacing.sm, minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.sm },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
  sec: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  secT: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.base },
});
