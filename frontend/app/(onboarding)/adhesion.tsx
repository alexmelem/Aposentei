import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PlansVideo } from "@/src/components/PlansVideo";
import { track } from "@/src/utils/analytics";
import { planName, plans, useConfig } from "@/src/utils/config";
import { PreviewNotice } from "@/src/components/PreviewNotice";

export default function Adhesion() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { lawyer: lawyerParam } = useLocalSearchParams<{ lawyer?: string }>();
  const [withLawyer, setWithLawyer] = useState<boolean | null>(lawyerParam === "1" ? true : lawyerParam === "0" ? false : null);
  const [agree, setAgree] = useState(false);
  const [authDiscount, setAuthDiscount] = useState(false);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<any>(null);
  const [current, setCurrent] = useState<any>(null);
  const [govPending, setGovPending] = useState(false);
  const [signed, setSigned] = useState(false);
  useEffect(() => { if (done) api<any>("/legal-docs/status").then((s) => setSigned((s?.documents || []).length > 0 && s.documents.every((d: any) => d.signed))).catch(() => {}); }, [done]);
  useEffect(() => { if (done) api<any>("/gov-credentials").then((g) => setGovPending(!g?.saved)).catch(() => {}); }, [done]);
  const [error, setError] = useState<string | null>(null);
  const [promo, setPromo] = useState("");
  const [promoMsg, setPromoMsg] = useState<string | null>(null);
  useEffect(() => { api<any>("/my-promo").then((m) => { if (m?.code) { setPromo(m.code); setPromoOk(m); } }).catch(() => {}); }, []);
  const checkPromo = async () => {
    setPromoMsg(null);
    try { const r = await api<any>(`/promo-codes/${encodeURIComponent(promo.trim())}`); setPromoOk(r); return r; }
    catch { setPromoOk(null); setPromoMsg("Código inválido ou vencido."); return null; }
  };
  const cfg = useConfig();
  const p = plans(cfg);
  const [po, setPo] = useState<any>(null);
  const [promoOk, setPromoOk] = useState<{ code: string; pct: number } | null>(null);
  useEffect(() => { api<any>(`/plan-options${promoOk ? `?promo=${encodeURIComponent(promoOk.code)}` : ""}`).then(setPo).catch(() => {}); }, [done, promoOk]);
  const pr = po?.promo;
  const selfPrice = pr && po?.options?.app ? po.options.app.label : `${p.n}x de ${p.self}`;
  const lawyerPrice = pr && po?.options?.lawyer ? po.options.lawyer.label : `${p.n}x de ${p.lawyer}`;
  const retroLaw = pr ? pr.retro_pct : cfg?.retro_pct ?? 20;
  const retroSelf = pr ? pr.retro_pct_self : cfg?.retro_pct_self ?? 10;
  const upLabel = po?.upgrade?.label || `+ ${p.n}x de ${p.upgrade}`;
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
    let code = promoOk?.code;
    if (promo.trim() && !promoOk) {
      const r = await checkPromo();
      if (!r) return setError("O código de desconto não é válido. Corrija ou apague o código para continuar.");
      code = r.code;
    }
    setError(null); setSaving(true);
    try {
      const a = await api<any>("/adhesion", { method: "POST", body: JSON.stringify({ with_lawyer: withLawyer, accepted: true, authorize_discount: true, promo_code: code }) });
      setDone(a); setCurrent(a); track("purchase_plan", { plan: withLawyer ? "juridico" : "app", promo: code ? 1 : 0 });
      router.push("/fill-data");
    } catch { setError("Não foi possível salvar. Tente de novo."); } finally { setSaving(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title={done ? "Meu plano" : upgrading ? "Migrar para Apoio Jurídico" : "Escolha seu plano"} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>

        {!done ? (<>
        <PlansVideo />
        <PrimaryButton testID="adhesion-doubts-chat" title="Tirar dúvidas sobre os planos no chat" variant="outline" onPress={() => router.push({ pathname: "/support", params: { topic: "planos" } })}
          icon={<MaterialCommunityIcons name="chat-question" size={24} color={colors.brandPrimary} />} />
        {upgrading ? (
          <Option testID="adhesion-option-upgrade" selected onPress={() => {}} icon="rocket-launch"
            title="Upgrade para Apoio Jurídico" price={upLabel}
            lines={["Um advogado assume o seu caso", "Acompanhamento na Junta de Recursos do INSS e na Justiça Federal", "Chat com o advogado: texto, áudio e documentos", "Reunião por vídeo à parte (R$ 150,00)", "Somado ao seu plano atual"]}
            note={`+ ${retroLaw}% sobre o valor retroativo (atrasados) recebido, no INSS ou na Justiça.`} />
        ) : (
          <>
            <Text style={styles.section}>Qual plano combina com você?</Text>
            <Option testID="adhesion-option-self" selected={withLawyer === false} onPress={() => !done && setWithLawyer(false)} icon="cellphone-check"
              title="Contratação da Equipe de Suporte Administrativo" price={selfPrice}
              lines={["Passo a passo simples, no seu ritmo", "Conferência dos seus documentos", "Acompanhamento semanal no Meu INSS"]}
              note={`+ ${retroSelf}% sobre o valor retroativo (atrasados) recebido.`} />
            <Option testID="adhesion-option-lawyer" selected={withLawyer === true} onPress={() => !done && setWithLawyer(true)} icon="scale-balance" badge="MAIS COMPLETO"
              title="Apoio Jurídico Completo" price={lawyerPrice}
              lines={["Equipe de Suporte Administrativo + advogado conveniado", "Chat com o advogado: texto, áudio e documentos", "Reunião por vídeo à parte (R$ 150,00)", "Junta de Recursos do INSS e Justiça Federal incluídos"]}
              note={`+ ${retroLaw}% sobre o valor retroativo (atrasados) recebido, no INSS ou na Justiça.`} />
          </>
        )}

        {withLawyer === false && !upgrading ? (
          <View style={styles.warn} testID="adhesion-crps-note">
            <MaterialCommunityIcons name="gavel" size={28} color={colors.warning} />
            <Text style={styles.warnText}>Recurso ou ação na Justiça só no plano Apoio Jurídico.</Text>
          </View>
        ) : null}

        <View style={styles.promoBox} testID="adhesion-promo">
          <Text style={styles.promoTitle}>Tem um código de desconto?</Text>
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <TextInput testID="adhesion-promo-input" style={styles.promoInput} value={promo} onChangeText={(v) => { setPromo(v.toUpperCase().replace(/[^A-Z0-9]/g, "")); setPromoOk(null); setPromoMsg(null); }}
              placeholder="Digite o código" placeholderTextColor={colors.muted} autoCapitalize="characters" maxLength={20} />
            <Pressable testID="adhesion-promo-apply" style={styles.promoBtn} onPress={checkPromo} disabled={!promo.trim()}>
              <Text style={styles.promoBtnText}>Aplicar</Text>
            </Pressable>
          </View>
          {promoOk ? <Text style={styles.promoOk} testID="adhesion-promo-ok">✓ Código {promoOk.code}: {promoOk.pct}% de desconto no plano e no percentual sobre os atrasados. Não soma com outros descontos: vale sempre o maior.</Text> : null}
          {promoMsg ? <Text style={styles.err} testID="adhesion-promo-error">{promoMsg}</Text> : null}
        </View>

        <Pressable testID="adhesion-agree" onPress={() => !done && setAgree(!agree)} style={styles.checkRow}>
          <View style={[styles.box, agree && styles.boxOn]}>{agree && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Li e concordo com o plano. Sei que só pago se o benefício for concedido. Sei também que a obrigação de apresentar a documentação é minha e declaro que todas as informações e documentos que apresento são verdadeiros e fiéis à realidade, responsabilizando-me por eles.</Text>
        </Pressable>
        <PreviewNotice testID="adhesion-preview-notice" />
        <Pressable testID="adhesion-authorize-discount" onPress={() => !done && setAuthDiscount(!authDiscount)} style={styles.checkRow}>
          <View style={[styles.box, authDiscount && styles.boxOn]}>{authDiscount && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Autorizo o desconto das parcelas direto no meu benefício, caso eu não pague, e declaro que isso não prejudica o meu sustento.</Text>
        </Pressable>

        {error ? <Text style={styles.err} testID="adhesion-error">{error}</Text> : null}
        </>) : null}

        {done ? (
          <View style={styles.doneBox} testID="adhesion-done">
            <MaterialCommunityIcons name={done.rescinded_at ? "file-cancel" : "party-popper"} size={44} color={colors.success} style={{ alignSelf: "center" }} />
            {govPending && !done.rescinded_at ? (
              <Pressable testID="adhesion-gov-ask" style={styles.gov} onPress={() => router.push("/govbr-account")}>
                <MaterialCommunityIcons name="shield-account" size={30} color={colors.warning} />
                <Text style={styles.checkText}>Opcional: se quiser que a nossa equipe faça o pedido no Meu INSS por você, informe seu login. Toque aqui.</Text>
              </Pressable>
            ) : null}
            <Text style={styles.doneText} testID="adhesion-status">{done.rescinded_at ? `${planName(done)} — contrato rescindido` : `${planName(done)} confirmado!`}</Text>
            {!done.rescinded_at ? <Text style={styles.exText}>{done.installments > 1 ? `Parcelas: ${done.installments}x de` : "Pagamento único de"} {Number(done.installment_value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} — só depois da concessão.</Text> : null}
            {!done.rescinded_at && done.promo_code ? <Text style={styles.promoOk} testID="adhesion-done-promo">Código {done.promo_code} aplicado: {done.promo_pct}% de desconto{done.retro_pct != null ? ` (atrasados: ${done.retro_pct}%)` : ""}.</Text> : null}
            {done.with_lawyer && signed ? <PrimaryButton testID="adhesion-schedule" title="Escolher data da reunião com advogado" onPress={() => router.push({ pathname: "/help", params: { step: "Apoio jurídico contratado" } })} /> : null}
            {!done.rescinded_at ? (<>
            <PrimaryButton testID="adhesion-fill-data" title="Enviar meus documentos (a IA preenche o contrato)" onPress={() => router.push("/fill-data")}
              icon={<MaterialCommunityIcons name="camera" size={26} color={colors.onBrandPrimary} />} />
            <PrimaryButton testID="adhesion-go-sign" title="Assinar procuração e documentos" variant="secondary" onPress={() => router.push("/sign")} />
            <PrimaryButton testID="adhesion-next-docs" title="Enviar documentos" variant="outline" onPress={() => router.replace("/documents")} />
            </>) : null}
            {!done.rescinded_at && !done.with_lawyer && (done.plan !== "maternidade" || po?.upgrade?.allowed) ? (
              <PrimaryButton testID="adhesion-upgrade-lawyer" title={`Migrar para Apoio Jurídico (${upLabel})`} variant="outline"
                onPress={() => { setDone(null); setWithLawyer(true); setAgree(false); setAuthDiscount(false); }} />
            ) : null}
            <Pressable testID="adhesion-rescind" onPress={() => router.push("/rescission")} style={styles.link} accessibilityRole="button">
              <Text style={styles.linkText}>{done.rescinded_at ? "Ver minha rescisão" : "Quero rescindir o contrato"}</Text>
            </Pressable>
          </View>
        ) : (
          <PrimaryButton testID="adhesion-submit" title={upgrading ? "Quero o upgrade" : "Quero este plano"} onPress={submit} loading={saving} />
        )}
      </ScrollView>
    </View>
  );
}

function Option({ title, price, lines, selected, onPress, testID, icon, badge, note }: { title: string; price: string; lines: string[]; selected: boolean; onPress: () => void; testID: string; icon: any; badge?: string; note?: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={[styles.opt, selected && styles.optOn]} accessibilityRole="radio" accessibilityState={{ checked: selected, selected }}>
      {badge ? <View style={styles.badge}><Text style={styles.badgeText}>{badge}</Text></View> : null}
      <View style={styles.optHead}>
        <MaterialCommunityIcons name={selected ? "radiobox-marked" : "radiobox-blank"} size={32} color={selected ? colors.brandPrimary : colors.muted} />
        <MaterialCommunityIcons name={icon} size={28} color={colors.brandPrimary} />
        <Text style={styles.optTitle}>{title}</Text>
      </View>
      <Text style={styles.optPrice}>{price}</Text>
      {lines.map((l) => <View key={l} style={styles.lineRow}><MaterialCommunityIcons name="check" size={22} color={colors.success} /><Text style={styles.optLine}>{l}</Text></View>)}
      {note ? <Text style={styles.optNote} testID={`${testID}-note`}>{note}</Text> : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  promoBox: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, padding: spacing.md, gap: spacing.sm },
  promoTitle: { fontSize: fontSize.md, fontWeight: "800", color: colors.onSurface },
  promoInput: { flex: 1, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, minHeight: 52, fontSize: fontSize.md, color: colors.onSurface },
  promoBtn: { minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, justifyContent: "center" },
  promoBtnText: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.md },
  promoOk: { color: colors.success, fontWeight: "700", fontSize: fontSize.sm },
  optNote: { fontSize: 12, color: colors.muted, fontStyle: "italic", lineHeight: 17 },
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
  doneBox: { alignItems: "stretch", gap: spacing.sm, padding: spacing.md, backgroundColor: colors.brandTertiary, borderRadius: radius.md },
  gov: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface, alignSelf: "stretch" },
  link: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  linkText: { fontSize: fontSize.base, color: colors.error, fontWeight: "700", textDecorationLine: "underline" },
  doneText: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
});
