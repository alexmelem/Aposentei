import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$\u00a0${v.toFixed(2).replace(".", ",")}`;

/** Boas-vindas ao abrir um perfil sem assinatura: o que é grátis, o que a assinatura libera e o desconto do 2º/3º perfil. */
export function BoasVindasPerfil({ officeId }: { officeId: string }) {
  const router = useRouter();
  const [d, setD] = useState<any>(null);
  const [fechado, setFechado] = useState(true);
  const chave = `boas_vindas_perfil:${officeId}`;
  useEffect(() => {
    setD(null);
    AsyncStorage.getItem(chave).then((v) => setFechado(v === "1")).catch(() => setFechado(false));
    api<any>("/espaco/boas-vindas").then(setD).catch(() => {});
  }, [officeId, chave]);
  if (!d || d.assinatura || fechado || !d.nome) return null;
  const fechar = () => { setFechado(true); AsyncStorage.setItem(chave, "1").catch(() => {}); };
  return (
    <View style={s.card} testID="boas-vindas-perfil">
      <View style={s.topo}>
        <MaterialCommunityIcons name="hand-wave-outline" size={26} color={colors.brandPrimary} />
        <Text style={s.h}>Bem-vindo ao {d.nome}</Text>
      </View>
      <View style={s.bloco}>
        <Text style={s.sub}>Grátis, sem assinatura</Text>
        <Text style={s.p}>• Cadastro de clientes, agenda e organização do espaço</Text>
        <Text style={s.p} testID="bv-gratis-motor">• {d.gratis_motor ? "1 cálculo grátis de um serviço feito pelo app (sem IA)" : "Seu cálculo grátis deste perfil já foi usado"}</Text>
      </View>
      <View style={s.bloco}>
        <Text style={s.sub}>Com a assinatura do {d.nome}</Text>
        <Text style={s.p}>• Os {d.servicos} serviços do perfil, sem pagar por serviço</Text>
        <Text style={s.p}>• Leitura de documentos com IA (o app preenche por você)</Text>
        {d.modulos?.length ? <Text style={s.p}>• {d.modulos.join(", ")}</Text> : null}
        {d.a_partir_de ? <Text style={s.p}>• A partir de {brl(d.a_partir_de)}/mês no plano anual</Text> : null}
      </View>
      {d.desconto_pct ? (
        <View style={s.desc} testID="bv-desconto">
          <MaterialCommunityIcons name="tag-outline" size={20} color={colors.onBrandPrimary} />
          <Text style={s.descT}>Este é o seu {d.desconto_pct === 10 ? "2º" : "3º"} perfil: a assinatura sai com {d.desconto_pct}% de desconto.</Text>
        </View>
      ) : null}
      <View style={s.row}>
        <Pressable testID="bv-assinar" onPress={() => router.push("/planos" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Ver planos</Text></Pressable>
        <Pressable testID="bv-fechar" onPress={fechar} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Agora não</Text></Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  bloco: { gap: 2 },
  sub: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  desc: { flexDirection: "row", alignItems: "center", gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  descT: { flex: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandPrimary },
  row: { flexDirection: "row", gap: spacing.sm },
  btn: { flex: 1, minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
});
