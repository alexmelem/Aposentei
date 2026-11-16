import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import Animated, { FadeIn } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { plans, useConfig } from "@/src/utils/config";
import { NoPayBubble } from "./NoPayBubble";
import { PrimaryButton } from "./PrimaryButton";

type PlanId = "self" | "app" | "lawyer";

/** Escolha única após a análise. Nos planos pagos, as confirmações aparecem dentro do próprio cartão. */
export function PlanChooser({ title = "Como você quer seguir?" }: { title?: string }) {
  const router = useRouter();
  const p = plans(useConfig());
  const [open, setOpen] = useState<PlanId | null>(null);
  const [agree, setAgree] = useState(false);
  const [auth, setAuth] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState<any>(undefined);
  useEffect(() => { api("/adhesion").then(setCurrent).catch(() => setCurrent(null)); }, []);

  const path = (v: string) => api("/path-choice", { method: "POST", body: JSON.stringify({ path: v }) }).catch(() => {});
  const opts: { id: PlanId; icon: string; title: string; price: string; text: string }[] = [
    { id: "self", icon: "map-marker-path", title: "Faça você mesmo", price: "Grátis", text: "Versão gratuita com passo a passo para você fazer o seu pedido direto no Meu INSS." },
    { id: "app", icon: "cellphone-check", title: "Plano de Apoio do App", price: `${p.n}x de ${p.self}`, text: "Você é guiado e orientado em todo o pedido. O protocolo no INSS é feito pela nossa equipe." },
    { id: "lawyer", icon: "scale-balance", title: "Apoio Jurídico", price: `${p.n}x de ${p.lawyer}`, text: "Nossa equipe jurídica analisa seus documentos e seu direito, e acompanha você do INSS até a Justiça, se for preciso." },
  ];

  const tap = (id: PlanId) => {
    if (current === undefined && id !== "self") return;
    if (id === "self") { path("sozinho"); router.push("/govbr"); return; }
    // Já tem plano: mostra o plano atual (ou o upgrade) na tela do plano.
    if (current && (current.with_lawyer || id === "app")) { router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: id === "lawyer" ? "1" : "0" } }); return; }
    setError(null); setAgree(false); setAuth(false);
    setOpen(open === id ? null : id);
  };

  const confirm = async (id: PlanId) => {
    if (!agree || !auth) return setError("Marque as duas confirmações para continuar.");
    setSaving(true); setError(null);
    try {
      path(id === "lawyer" ? "advogado" : "app");
      const a = await api<any>("/adhesion", { method: "POST", body: JSON.stringify({ with_lawyer: id === "lawyer", accepted: true, authorize_discount: true }) });
      setCurrent(a);
      if (a.with_lawyer) router.push({ pathname: "/help", params: { step: "Apoio jurídico contratado" } });
      else router.push("/(onboarding)/adhesion");
    } catch { setError("Não foi possível salvar. Tente de novo."); } finally { setSaving(false); }
  };

  return (
    <View style={styles.wrap} testID="plan-chooser">
      <NoPayBubble testID="plan-no-pay" />
      <Text style={styles.h}>{title}</Text>
      {opts.map((o) => {
        const isOpen = open === o.id;
        return (
          <View key={o.id} style={[styles.card, o.id === "lawyer" && styles.cardStrong, isOpen && styles.cardOpen]}>
            <Pressable testID={`plan-choose-${o.id}`} onPress={() => tap(o.id)} accessibilityRole="button" accessibilityState={{ expanded: isOpen }}
              style={({ pressed }) => [styles.head, pressed && { opacity: 0.85 }]}>
              <View style={styles.icon}><MaterialCommunityIcons name={o.icon as any} size={28} color={colors.brandPrimary} /></View>
              <View style={styles.body}>
                <Text style={styles.title}>{o.title}</Text>
                <Text style={styles.price}>{o.price}</Text>
                {o.id !== "self" ? <Text style={styles.tag}>Só paga se o INSS aprovar</Text> : null}
                <Text style={styles.text}>{o.text}</Text>
                {o.id !== "self" ? <Text style={styles.fine}>Análise preliminar. Documentos adicionais podem ser solicitados.</Text> : null}
              </View>
              <MaterialCommunityIcons name={o.id === "self" ? "chevron-right" : isOpen ? "chevron-up" : "chevron-down"} size={28} color={colors.muted} />
            </Pressable>
            {isOpen ? (
              <Animated.View entering={FadeIn.duration(200)} style={styles.form} testID={`plan-form-${o.id}`}>
                {o.id === "app" ? <Text style={styles.fine}>Recurso ou ação na Justiça só no plano Apoio Jurídico.</Text> : null}
                <Check testID={`plan-agree-${o.id}`} on={agree} onPress={() => { setAgree(!agree); setError(null); }} text="Li e concordo com o plano. Sei que só pago se o benefício for concedido." />
                <Check testID={`plan-auth-${o.id}`} on={auth} onPress={() => { setAuth(!auth); setError(null); }} text="Autorizo o desconto das parcelas direto no meu benefício, caso eu não pague, e declaro que isso não prejudica o meu sustento." />
                {error ? <Text style={styles.err} testID={`plan-error-${o.id}`}>{error}</Text> : null}
                <PrimaryButton testID={`plan-confirm-${o.id}`} title="Quero este plano" onPress={() => confirm(o.id)} loading={saving} />
              </Animated.View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

function Check({ on, onPress, text, testID }: { on: boolean; onPress: () => void; text: string; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={styles.checkRow} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
      <View style={[styles.box, on && styles.boxOn]}>{on ? <MaterialCommunityIcons name="check-bold" size={24} color={colors.onBrandPrimary} /> : null}</View>
      <Text style={styles.checkText}>{text}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.md },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  cardStrong: { borderColor: colors.brandPrimary },
  cardOpen: { borderColor: colors.brandPrimary, borderWidth: 3 },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 88 },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  body: { flex: 1, gap: 2 },
  title: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  price: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  text: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  fine: { fontSize: 12, color: colors.muted, lineHeight: 17, fontStyle: "italic" },
  tag: { alignSelf: "flex-start", fontSize: 13, fontWeight: "800", color: colors.success, backgroundColor: colors.surfaceSecondary, paddingHorizontal: 8, paddingVertical: 2, borderRadius: radius.sm, overflow: "hidden" },
  form: { gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  checkRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 56 },
  box: { width: 40, height: 40, borderRadius: 8, borderWidth: 3, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  checkText: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
});
