import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import Animated, { FadeIn } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PlanQuestions } from "./PlanQuestions";
import { api } from "@/src/utils/api";
import { plans, useConfig } from "@/src/utils/config";
import { NoPayBubble } from "./NoPayBubble";
import { PrimaryButton } from "./PrimaryButton";

type PlanId = "app" | "lawyer" | "maternity";

export const PLAN_STEPS: Record<PlanId, string[]> = {
  maternity: ["Recebimento dos documentos", "Análise pela equipe", "Organização e verificação de todos os documentos", "Protocolo do pedido no INSS", "Acompanhamento até o benefício sair"],
  app: ["Recebimento dos documentos", "Análise pela equipe", "Organização e verificação de todos os documentos", "Protocolo do pedido no INSS"],
  lawyer: ["Reunião e análise do caso por advogado", "Análise e organização dos documentos", "Verificação de requisitos que faltam e orientação jurídica", "Elaboração do requerimento do pedido",
    "Acompanhamento na Junta de Recursos do INSS", "Acompanhamento na Justiça Federal"],
};

/** Planos pagos: as confirmações aparecem dentro do próprio cartão. */
export function PaidPlans({ maternity = false }: { maternity?: boolean }) {
  const router = useRouter();
  const cfg = useConfig();
  const p = plans(cfg);
  const [open, setOpen] = useState<PlanId | null>(null);
  const [agree, setAgree] = useState(false);
  const [auth, setAuth] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState<any>(undefined);
  const [po, setPo] = useState<any>(null);
  useEffect(() => { api("/adhesion").then(setCurrent).catch(() => setCurrent(null)); api("/plan-options").then(setPo).catch(() => {}); }, []);
  const lab = (id: string, fallback: string) => po?.options?.[id]?.label || fallback;

  const path = (v: string) => api("/path-choice", { method: "POST", body: JSON.stringify({ path: v }) }).catch(() => {});
  const all: { id: PlanId; icon: string; title: string; price: string; text: string }[] = [
    { id: "maternity", icon: "baby-carriage", title: "Apoio no Salário-Maternidade", price: lab("maternity", `${p.maternity} (1 salário mínimo)`), text: "Nossa equipe confere seus documentos, faz o pedido no INSS e acompanha até o benefício sair." },
    { id: "app", icon: "cellphone-check", title: "Contratação da Equipe de Suporte Administrativo", price: lab("app", `${p.n}x de ${p.self}`), text: "Você é guiado e orientado em todo o pedido. O protocolo no INSS é feito pela nossa equipe." },
    { id: "lawyer", icon: "scale-balance", title: "Apoio Jurídico", price: lab("lawyer", `${p.n}x de ${p.lawyer}`), text: "Nossa equipe jurídica analisa seus documentos e seu direito, e acompanha você do INSS até a Justiça, se for preciso." },
  ];
  const opts = all.filter((o) => (maternity ? o.id === "maternity" : o.id !== "maternity"));

  const tap = (id: PlanId) => {
    if (current === undefined) return;
    // Já tem plano: mostra o plano atual (ou o upgrade) na tela do plano.
    if (current) { router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: id === "lawyer" ? "1" : "0" } }); return; }
    setError(null); setAgree(false); setAuth(false);
    setOpen(open === id ? null : id);
  };

  const confirm = async (id: PlanId) => {
    if (!agree || !auth) return setError("Marque as duas confirmações para continuar.");
    setSaving(true); setError(null);
    try {
      path(id === "lawyer" ? "advogado" : id === "maternity" ? "maternidade" : "app");
      const a = await api<any>("/adhesion", { method: "POST", body: JSON.stringify({ with_lawyer: id === "lawyer", plan: id === "maternity" ? "maternidade" : undefined, accepted: true, authorize_discount: true }) });
      setCurrent(a);
      router.push("/fill-data");
    } catch { setError("Não foi possível salvar. Tente de novo."); } finally { setSaving(false); }
  };

  return (
    <View style={styles.wrap} testID="paid-plans">
      <NoPayBubble testID="plan-no-pay" />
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
                <Text style={styles.tag}>Só paga se o INSS aprovar</Text>
                <Text style={styles.text}>{o.text}</Text>
                {o.id === "lawyer" ? <Text style={styles.fine} testID="plan-retro-note">+ {cfg?.retro_pct ?? 20}% sobre o valor retroativo (atrasados) recebido, no INSS ou na Justiça.</Text> : o.id === "app" ? <Text style={styles.fine} testID="plan-retro-note-self">+ {cfg?.retro_pct_self ?? 10}% sobre o valor retroativo (atrasados) recebido.</Text> : null}
                <Text style={styles.fine}>Análise preliminar. Documentos adicionais podem ser solicitados.</Text>
              </View>
              <MaterialCommunityIcons name={isOpen ? "chevron-up" : "chevron-down"} size={28} color={colors.muted} />
            </Pressable>
            <View style={styles.steps} testID={`plan-steps-${o.id}`}>
              <Text style={styles.stepsH}>Etapas deste plano</Text>
              {PLAN_STEPS[o.id].map((s, i) => (
                <View key={s} style={styles.stepRow}>
                  <View style={styles.stepNum}><Text style={styles.stepNumT}>{i + 1}</Text></View>
                  <Text style={styles.stepT}>{s}</Text>
                </View>
              ))}
            </View>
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
      <PlanQuestions testID="plans-questions" />
    </View>
  );
}

/** Depois da análise: só duas opções — fazer sozinho (guia grátis) ou pedir ajuda (planos pagos em outra tela). */
export function PlanChooser({ title = "Como você quer seguir?" }: { title?: string }) {
  const router = useRouter();
  const p = plans(useConfig());
  const [maternity, setMaternity] = useState(false);
  useEffect(() => { api<any>("/plan-options").then((o) => setMaternity(o?.benefit === "salario_maternidade")).catch(() => {}); }, []);
  const go = (path: string, to: any) => { api("/path-choice", { method: "POST", body: JSON.stringify({ path }) }).catch(() => {}); router.push(to); };
  return (
    <View style={styles.wrap} testID="plan-chooser">
      <Text style={styles.h}>{title}</Text>
      <Pressable testID="plan-choose-self" onPress={() => go("sozinho", "/govbr")} accessibilityRole="button"
        style={({ pressed }) => [styles.bubble, pressed && { opacity: 0.85 }]}>
        <View style={styles.icon}><MaterialCommunityIcons name="map-marker-path" size={30} color={colors.brandPrimary} /></View>
        <View style={styles.body}>
          <Text style={styles.bTitle}>Faça você mesmo</Text>
          <Text style={styles.text}>Grátis. Guia com o passo a passo para pedir direto no Meu INSS.</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={30} color={colors.muted} />
      </Pressable>
      <Pressable testID="plan-choose-help" onPress={() => (maternity ? go("maternidade", { pathname: "/plans", params: { kind: "maternidade" } }) : go("app", "/plans"))} accessibilityRole="button"
        style={({ pressed }) => [styles.bubble, styles.bubbleHot, pressed && { opacity: 0.9 }]}>
        <View style={[styles.icon, { backgroundColor: colors.surface }]}><MaterialCommunityIcons name="hand-heart" size={30} color={colors.onAccent} /></View>
        <View style={styles.body}>
          <Text style={[styles.bTitle, { color: colors.onAccent, fontSize: fontSize.lg }]}>{maternity ? "Quero ajuda no Salário-Maternidade" : "Quero ajuda"}</Text>
          <Text style={[styles.text, { color: colors.onAccent }]}>{maternity ? `${p.maternity} (1 salário mínimo), só se o INSS aprovar.` : "Nossa equipe faz com você. Só paga se o INSS aprovar."}</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={30} color={colors.onAccent} />
      </Pressable>
      <PlanQuestions testID="chooser-questions" />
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
  bubble: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 88, borderRadius: 20, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  bubbleHot: { backgroundColor: colors.accent, borderColor: colors.accent, borderWidth: 1 },
  bTitle: { fontSize: fontSize.base, fontWeight: "900", color: colors.onSurface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  cardStrong: { borderColor: colors.brandPrimary },
  cardOpen: { borderColor: colors.brandPrimary, borderWidth: 2 },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 88 },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  body: { flex: 1, gap: 2 },
  title: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  price: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  text: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  fine: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24, fontWeight: "700" },
  tag: { alignSelf: "flex-start", fontSize: 13, fontWeight: "800", color: colors.success, backgroundColor: colors.surfaceSecondary, paddingHorizontal: 8, paddingVertical: 2, borderRadius: radius.sm, overflow: "hidden" },
  form: { gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  checkRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 56 },
  box: { width: 40, height: 40, borderRadius: 8, borderWidth: 3, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  checkText: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
  steps: { gap: 6, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  stepsH: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  stepRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  stepNum: { width: 30, height: 30, borderRadius: 15, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  stepNumT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  stepT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
});
