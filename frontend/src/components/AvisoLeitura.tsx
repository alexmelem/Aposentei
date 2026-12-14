import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { Leitura, dispensar, ouvirLeituras } from "@/src/utils/leituras";

/** Aviso que aparece em qualquer tela: “lendo o documento…” e, ao terminar, “leitura pronta” com o botão para ver. */
export function AvisoLeitura() {
  const [ls, setLs] = useState<Leitura[]>([]);
  const router = useRouter();
  const insets = useSafeAreaInsets();
  useEffect(() => ouvirLeituras(setLs), []);
  useEffect(() => {  // aviso de pronto some sozinho depois de 10 s
    const prontos = ls.filter((l) => l.status !== "lendo" && !l.problema && l.status !== "erro");
    if (!prontos.length) return;
    const t = setTimeout(() => prontos.forEach((l) => dispensar(l.docId)), 10000);
    return () => clearTimeout(t);
  }, [ls]);
  if (!ls.length) return null;
  const lendo = ls.filter((l) => l.status === "lendo");
  const feitos = ls.filter((l) => l.status !== "lendo");
  return (
    <View style={[s.wrap, { bottom: Math.max(insets.bottom, 8) + 64 }]} pointerEvents="box-none" testID="aviso-leitura">
      {lendo.length ? (
        <View style={s.card} testID="aviso-leitura-lendo">
          <ActivityIndicator color={colors.onBrandPrimary} />
          <Text style={s.t}>Lendo {lendo.length > 1 ? `${lendo.length} documentos` : lendo[0].nome}… Pode continuar usando o app, avisamos quando terminar.</Text>
        </View>
      ) : null}
      {feitos.map((l) => {
        const ruim = l.status === "erro" || !!l.problema;
        return (
          <View key={l.docId} style={[s.card, { backgroundColor: ruim ? colors.warning : colors.success }]} testID={`aviso-leitura-${l.docId}`}>
            <MaterialCommunityIcons name={ruim ? "alert-circle" : "check-circle"} size={24} color={colors.onBrandPrimary} />
            <View style={{ flex: 1 }}>
              <Text style={s.t}>{l.status === "erro" ? `Não foi possível ler: ${l.nome}` : l.problema ? l.problema.titulo : `Leitura pronta: ${l.nome}`}</Text>
              {l.problema?.dica ? <Text style={s.p}>{l.problema.dica}</Text> : l.notice ? <Text style={s.p}>{l.notice}</Text> : null}
            </View>
            <Pressable testID={`aviso-leitura-ver-${l.docId}`} onPress={() => { dispensar(l.docId); router.push("/documentos" as any); }} style={s.btn} accessibilityRole="button">
              <Text style={s.btnT}>Ver</Text>
            </Pressable>
            <Pressable testID={`aviso-leitura-fechar-${l.docId}`} onPress={() => dispensar(l.docId)} style={s.x} accessibilityRole="button" accessibilityLabel="Fechar aviso">
              <MaterialCommunityIcons name="close" size={22} color={colors.onBrandPrimary} />
            </Pressable>
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { position: "absolute", left: spacing.md, right: spacing.md, gap: spacing.sm },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandPrimary,
    shadowColor: "#000", shadowOpacity: 0.2, shadowRadius: 8, shadowOffset: { width: 0, height: 3 }, elevation: 6 },
  t: { flex: 1, color: colors.onBrandPrimary, fontSize: fontSize.sm, fontWeight: "700" },
  p: { color: colors.onBrandPrimary, fontSize: 13, marginTop: 2 },
  btn: { minHeight: 44, minWidth: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: "rgba(255,255,255,0.22)", alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  x: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
});
