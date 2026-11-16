import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import Animated, { FadeInDown, FadeOutDown } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { plans, useConfig } from "@/src/utils/config";

/** Balão que oferece apoio jurídico quando o cliente fica mais de 60s num formulário. */
export function LegalOfferBubble({ delayMs = 60000 }: { delayMs?: number }) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [show, setShow] = useState(false);
  const [guided, setGuided] = useState(false);
  const [up, setUp] = useState("");
  const p = plans(useConfig());

  useEffect(() => {
    let alive = true;
    const t = setTimeout(async () => {
      try {
        const a: any = await api("/adhesion");
        const o: any = await api("/plan-options").catch(() => null);
        const mat = a?.plan === "maternidade" || o?.benefit === "salario_maternidade";
        if (alive && !a?.with_lawyer && (!mat || o?.denied)) { setGuided(!!a); setUp(o?.upgrade?.label || ""); setShow(true); }
      } catch { if (alive) setShow(true); }
    }, delayMs);
    return () => { alive = false; clearTimeout(t); };
  }, [delayMs]);

  if (!show) return null;
  return (
    <Animated.View entering={FadeInDown} exiting={FadeOutDown} style={[styles.wrap, { bottom: insets.bottom + spacing.md }]} testID="legal-offer-bubble">
      <View style={styles.icon}><MaterialCommunityIcons name="account-tie" size={30} color={colors.onBrandSecondary} /></View>
      <View style={{ flex: 1, gap: 6 }}>
        <Text style={styles.title}>{guided ? `Quer mais segurança? Migre para o Apoio Jurídico por ${up || `+ ${p.n}x de ${p.upgrade}`}. Um advogado cuida de tudo, até na Justiça.` : "Travou em alguma etapa? Um advogado resolve tudo para você!"}</Text>
        <Pressable testID="legal-offer-accept" onPress={() => { setShow(false); router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: "1" } }); }} style={styles.btn}>
          <Text style={styles.btnText}>{guided ? "Quero migrar" : "Quero apoio jurídico"}</Text>
        </Pressable>
      </View>
      <Pressable testID="legal-offer-close" onPress={() => setShow(false)} hitSlop={12} style={styles.close}>
        <MaterialCommunityIcons name="close" size={24} color={colors.onSurfaceInverse} />
      </Pressable>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  wrap: { position: "absolute", left: spacing.md, right: spacing.md, flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceInverse, shadowColor: "#000", shadowOpacity: 0.25, shadowRadius: 12, shadowOffset: { width: 0, height: 4 }, elevation: 8 },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandSecondary, alignItems: "center", justifyContent: "center" },
  title: { color: colors.onSurfaceInverse, fontSize: fontSize.base, fontWeight: "700", lineHeight: 24 },
  btn: { alignSelf: "flex-start", minHeight: 48, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  btnText: { color: colors.onBrandTertiary, fontSize: fontSize.base, fontWeight: "800" },
  close: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
});
