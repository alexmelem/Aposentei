import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { NoPayBubble } from "@/src/components/NoPayBubble";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { plans, useConfig } from "@/src/utils/config";

export default function Adhesion() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { lawyer: lawyerParam } = useLocalSearchParams<{ lawyer?: string }>();
  const [withLawyer, setWithLawyer] = useState<boolean | null>(null);
  const [agree, setAgree] = useState(false);
  const [authDiscount, setAuthDiscount] = useState(false);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<any>(null);
  const [current, setCurrent] = useState<any>(null);
  const [govPending, setGovPending] = useState(false);
  useEffect(() => { if (done) api<any>("/gov-credentials").then((g) => setGovPending(!g?.saved)).catch(() => {}); }, [done]);
  const [error, setError] = useState<string | null>(null);
  const p = plans(useConfig());
  const upgrading = !!current && !current.with_lawyer && withLawyer === true && !done;

  useEffect(() => {
    api("/adhesion").then((a: any) => {
      setCurrent(a);
      if (a && !(lawyerParam === "1" && !a.with_lawyer)) { setDone(a); setWithLawyer(a.with_lawyer); setAgree(true); setAuthDiscount(true); }
      else if (lawyerParam === "1") setWithLawyer(true);
      else if (lawyerParam === "0") setWithLawyer(false);
    }).catch(() => {});
  }, [lawyerParam]);

  const submit = async () => {
    if (withLawyer === null) return setError("Escolha um dos planos.");
    if (!agree || !authDiscount) return setError("Marque as duas confirmações para continuar.");
    setError(null); setSaving(true);
    try {
      const a = await api<any>("/adhesion", { method: "POST", body: JSON.stringify({ with_lawyer: withLawyer, accepted: true, authorize_discount: true }) });
      setDone(a); setCurrent(a);
      if (a.with_lawyer) router.push({ pathname: "/help", params: { step: "Apoio jurídico contratado" } });
    } catch { setError("Não foi possível salvar. Tente de novo."); } finally { setSaving(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title={upgrading ? "Turbinar meu plano" : "Escolha seu plano"} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <NoPayBubble testID="adhesion-no-pay" />

        {upgrading ? (
          <Option testID="adhesion-option-upgrade" selected onPress={() => {}} icon="rocket-launch"
            title="Upgrade para Apoio Jurídico" price={`+ ${p.n}x de ${p.upgrade}`}
            lines={["Um advogado assume o seu caso", "Recurso no CRPS e ação na Justiça, se precisar", "Reunião por vídeo com o advogado", "Somado ao seu plano atual"]} />
        ) : (
          <>
            <Text style={styles.section}>Qual plano combina com você?</Text>
            <Option testID="adhesion-option-self" selected={withLawyer === false} onPress={() => !done && setWithLawyer(false)} icon="cellphone-check"
              title="Uso Guiado do App" price={`${p.n}x de ${p.self}`}
              lines={["Passo a passo simples, no seu ritmo", "Conferência dos seus documentos", "Acompanhamento semanal no Meu INSS"]} />
            <Option testID="adhesion-option-lawyer" selected={withLawyer === true} onPress={() => !done && setWithLawyer(true)} icon="scale-balance" badge="MAIS COMPLETO"
              title="Apoio Jurídico Completo" price={`${p.n}x de ${p.lawyer}`}
              lines={["Advogado especialista cuida de tudo", "Reunião por vídeo com o advogado", "Recurso no CRPS e ação na Justiça incluídos"]} />
          </>
        )}

        <View style={styles.warn} testID="adhesion-crps-note">
          <MaterialCommunityIcons name="gavel" size={28} color={colors.warning} />
          <Text style={styles.warnText}>Recurso no CRPS ou processo na Justiça só podem ser feitos no plano com Apoio Jurídico.{!upgrading ? ` Começou no plano guiado? Você pode fazer o upgrade depois por + ${p.n}x de ${p.upgrade}.` : ""}</Text>
        </View>

        <Pressable testID="adhesion-agree" onPress={() => !done && setAgree(!agree)} style={styles.checkRow}>
          <View style={[styles.box, agree && styles.boxOn]}>{agree && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Li e concordo com o plano. Sei que só pago se o benefício for concedido.</Text>
        </Pressable>
        <Pressable testID="adhesion-authorize-discount" onPress={() => !done && setAuthDiscount(!authDiscount)} style={styles.checkRow}>
          <View style={[styles.box, authDiscount && styles.boxOn]}>{authDiscount && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Autorizo o desconto das parcelas direto no meu benefício, caso eu não pague, e declaro que isso não prejudica o meu sustento.</Text>
        </Pressable>

        {error ? <Text style={styles.err} testID="adhesion-error">{error}</Text> : null}

        {done ? (
          <View style={styles.doneBox} testID="adhesion-done">
            <MaterialCommunityIcons name="party-popper" size={44} color={colors.success} />
            {govPending ? (
              <Pressable testID="adhesion-gov-ask" style={styles.gov} onPress={() => router.push("/govbr-account")}>
                <MaterialCommunityIcons name="shield-account" size={30} color={colors.warning} />
                <Text style={styles.checkText}>Agora informe seu login e senha do Meu INSS para acompanharmos seu pedido. Toque aqui.</Text>
              </Pressable>
            ) : null}
            <Text style={styles.doneText}>Plano {done.with_lawyer ? "Apoio Jurídico Completo" : "Uso Guiado do App"} confirmado!</Text>
            <Text style={styles.exText}>Parcelas: {done.installments}x de {Number(done.installment_value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} — só depois da concessão.</Text>
            {done.with_lawyer ? <PrimaryButton testID="adhesion-schedule" title="Escolher data da reunião com advogado" onPress={() => router.push({ pathname: "/help", params: { step: "Apoio jurídico contratado" } })} /> : null}
            <PrimaryButton testID="adhesion-go-sign" title="Assinar procuração e documentos" variant="secondary" onPress={() => router.push("/sign")} />
            <PrimaryButton testID="adhesion-next-docs" title="Enviar documentos" onPress={() => router.replace("/documents")} />
            <PrimaryButton testID="adhesion-go-debit" title="Escolher como pagar (desconto automático)" variant="outline" onPress={() => router.push("/debit")} />
            <Text style={styles.exText} testID="adhesion-docs-note">Sua procuração, o termo de débito PrevSempre e os documentos do INSS já estão em “Meus documentos”.</Text>
            {!done.with_lawyer ? (
              <PrimaryButton testID="adhesion-upgrade-lawyer" title={`Fazer upgrade: Apoio Jurídico (+ ${p.n}x de ${p.upgrade})`} variant="outline"
                onPress={() => { setDone(null); setWithLawyer(true); setAgree(false); setAuthDiscount(false); }} />
            ) : null}
          </View>
        ) : (
          <PrimaryButton testID="adhesion-submit" title={upgrading ? "Quero o upgrade" : "Quero este plano"} onPress={submit} loading={saving} />
        )}
      </ScrollView>
    </View>
  );
}

function Option({ title, price, lines, selected, onPress, testID, icon, badge }: { title: string; price: string; lines: string[]; selected: boolean; onPress: () => void; testID: string; icon: any; badge?: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={[styles.opt, selected && styles.optOn]} accessibilityRole="radio" accessibilityState={{ selected }}>
      {badge ? <View style={styles.badge}><Text style={styles.badgeText}>{badge}</Text></View> : null}
      <View style={styles.optHead}>
        <MaterialCommunityIcons name={selected ? "radiobox-marked" : "radiobox-blank"} size={32} color={selected ? colors.brandPrimary : colors.muted} />
        <MaterialCommunityIcons name={icon} size={28} color={colors.brandPrimary} />
        <Text style={styles.optTitle}>{title}</Text>
      </View>
      <Text style={styles.optPrice}>{price}</Text>
      {lines.map((l) => <View key={l} style={styles.lineRow}><MaterialCommunityIcons name="check" size={22} color={colors.success} /><Text style={styles.optLine}>{l}</Text></View>)}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  section: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  opt: { borderWidth: 3, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, gap: 6 },
  optOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  optHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  optTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  optPrice: { fontSize: fontSize.xl, fontWeight: "900", color: colors.brandPrimary },
  lineRow: { flexDirection: "row", gap: 6, alignItems: "center" },
  optLine: { flex: 1, fontSize: fontSize.base, color: colors.onSurface },
  badge: { alignSelf: "flex-start", backgroundColor: colors.warning, paddingHorizontal: 10, paddingVertical: 3, borderRadius: radius.sm },
  badgeText: { color: colors.onBrandPrimary, fontSize: 12, fontWeight: "900" },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  warnText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  exText: { fontSize: fontSize.base, color: colors.onSurface, textAlign: "center" },
  checkRow: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.sm, minHeight: 64 },
  box: { width: 44, height: 44, borderRadius: 8, borderWidth: 3, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  checkText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  doneBox: { alignItems: "center", gap: spacing.sm, padding: spacing.md, backgroundColor: colors.brandTertiary, borderRadius: radius.md },
  gov: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface, alignSelf: "stretch" },
  doneText: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
});
