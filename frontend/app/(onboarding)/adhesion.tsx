import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useConfig } from "@/src/utils/config";

export default function Adhesion() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { lawyer: lawyerParam } = useLocalSearchParams<{ lawyer?: string }>();
  const [withLawyer, setWithLawyer] = useState<boolean | null>(null);
  const [agree, setAgree] = useState(false);
  const [authDiscount, setAuthDiscount] = useState(false);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const cfg = useConfig();
  const ps = cfg?.fee_self_pct ?? 10;
  const pl = cfg?.fee_lawyer_pct ?? 30;
  const n = cfg?.installments ?? 12;
  const money = (v: number) => v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  useEffect(() => { api("/adhesion").then((a: any) => { if (a && !(lawyerParam === "1" && !a.with_lawyer)) { setDone(a); setWithLawyer(a.with_lawyer); setAgree(true); setAuthDiscount(true); } else if (lawyerParam === "1") setWithLawyer(true); else if (lawyerParam === "0") setWithLawyer(false); }).catch(() => {}); }, [lawyerParam]);

  const submit = async () => {
    if (withLawyer === null) return setError("Escolha uma das opções.");
    if (!agree || !authDiscount) return setError("Marque as duas confirmações para continuar.");
    setError(null); setSaving(true);
    try {
      const a = await api<any>("/adhesion", { method: "POST", body: JSON.stringify({ with_lawyer: withLawyer, accepted: true, authorize_discount: true }) });
      setDone(a);
      if (a.with_lawyer) router.push({ pathname: "/help", params: { step: "Apoio jurídico contratado" } });
    }
    catch { setError("Não foi possível salvar."); } finally { setSaving(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Valores e adesão" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <View style={styles.highlight}>
          <MaterialCommunityIcons name="shield-check" size={40} color={colors.onSuccess} />
          <Text style={styles.highlightText}>Você só paga se o INSS aprovar o seu benefício e você receber o dinheiro.</Text>
        </View>
        <Text style={styles.section}>Escolha como quer seguir:</Text>

        <Option testID="adhesion-option-self" selected={withLawyer === false} onPress={() => !done && setWithLawyer(false)}
          title="Com a ajuda do App" pct={`${ps}%`}
          lines={["O app te guia passo a passo", `${ps}% do valor atrasado (retroativo)`, `${ps}% das ${n} mensalidades seguintes`]} />
        <Option testID="adhesion-option-lawyer" selected={withLawyer === true} onPress={() => !done && setWithLawyer(true)}
          title="Com apoio de advogado" pct={`${pl}%`}
          lines={["Advogado cuida do seu pedido", "Reunião pelo Google Meet", `${pl}% do valor atrasado (retroativo)`, `${pl}% das ${n} mensalidades seguintes`]} />

        <View style={styles.warn}>
          <MaterialCommunityIcons name="alert-circle" size={28} color={colors.warning} />
          <Text style={styles.warnText}>Se o pedido for negado e for preciso fazer recurso ou entrar na Justiça, o apoio do advogado é obrigatório ({pl}%).</Text>
        </View>

        <View style={styles.example}>
          <Text style={styles.exTitle}>Exemplo</Text>
          <Text style={styles.exText}>Se você receber R$ 6.000 de atrasados e o benefício for de R$ 1.500 por mês:</Text>
          <Text style={styles.exText}>• Sozinho: R$ {money(6000 * ps / 100)} uma vez + {n}x de R$ {money(1500 * ps / 100)}</Text>
          <Text style={styles.exText}>• Com advogado: R$ {money(6000 * pl / 100)} uma vez + {n}x de R$ {money(1500 * pl / 100)}</Text>
        </View>

        <Pressable testID="adhesion-agree" onPress={() => !done && setAgree(!agree)} style={styles.checkRow}>
          <View style={[styles.box, agree && styles.boxOn]}>{agree && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Li e concordo com os valores. Sei que só pago se o benefício for aprovado e eu receber.</Text>
        </Pressable>
        <Pressable testID="adhesion-authorize-discount" onPress={() => !done && setAuthDiscount(!authDiscount)} style={styles.checkRow}>
          <View style={[styles.box, authDiscount && styles.boxOn]}>{authDiscount && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Autorizo o desconto dos honorários direto no meu benefício, caso eu não pague, e declaro que isso não prejudica o meu sustento.</Text>
        </Pressable>

        {error ? <Text style={styles.err} testID="adhesion-error">{error}</Text> : null}

        {done ? (
          <View style={styles.doneBox} testID="adhesion-done">
            <MaterialCommunityIcons name="check-circle" size={44} color={colors.success} />
            <Text style={styles.doneText}>Termo aceito: {done.percentage}% do atrasado + {done.percentage}% de {done.installments} mensalidades.</Text>
            <PrimaryButton testID="adhesion-go-debit" title="Escolher como pagar (desconto automático)" variant="outline" onPress={() => router.push("/debit")} />
            {done.with_lawyer ? <Text style={styles.exText} testID="adhesion-docs-note">Criamos sua procuração e os documentos do INSS. Eles estão em “Meus documentos”. Complete seus dados no Perfil para preencher tudo.</Text> : null}
            <Text style={styles.exText}>Nossa equipe dará um retorno em até 2 dias úteis.</Text>
            {done.with_lawyer ? <PrimaryButton testID="adhesion-schedule" title="Escolher data da reunião com advogado" onPress={() => router.push({ pathname: "/help", params: { step: "Apoio jurídico contratado" } })} /> : null}
            {done.with_lawyer ? <PrimaryButton testID="adhesion-go-sign" title="Assinar procuração e documentos" variant="secondary" onPress={() => router.push("/sign")} /> : null}
            <PrimaryButton testID="adhesion-next-docs" title="Enviar documentos" onPress={() => router.replace("/documents")} />
            {!done.with_lawyer ? (
              <PrimaryButton testID="adhesion-upgrade-lawyer" title={`Quero apoio jurídico (${pl}%)`} variant="outline"
                onPress={() => { setDone(null); setWithLawyer(true); setAgree(false); }} />
            ) : null}
          </View>
        ) : (
          <PrimaryButton testID="adhesion-submit" title="Concordo e quero continuar" onPress={submit} loading={saving} />
        )}
      </ScrollView>
    </View>
  );
}

function Option({ title, pct, lines, selected, onPress, testID }: { title: string; pct: string; lines: string[]; selected: boolean; onPress: () => void; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={[styles.opt, selected && styles.optOn]}>
      <View style={styles.optHead}>
        <MaterialCommunityIcons name={selected ? "radiobox-marked" : "radiobox-blank"} size={32} color={selected ? colors.brandPrimary : colors.muted} />
        <Text style={styles.optTitle}>{title}</Text>
        <Text style={styles.optPct}>{pct}</Text>
      </View>
      {lines.map((l) => <Text key={l} style={styles.optLine}>• {l}</Text>)}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  highlight: { flexDirection: "row", gap: spacing.md, alignItems: "center", backgroundColor: colors.success, padding: spacing.md, borderRadius: radius.md },
  highlightText: { flex: 1, color: colors.onSuccess, fontSize: fontSize.lg, fontWeight: "700", lineHeight: 30 },
  section: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  opt: { borderWidth: 3, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, gap: 6 },
  optOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  optHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  optTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  optPct: { fontSize: fontSize.xl, fontWeight: "800", color: colors.brandPrimary },
  optLine: { fontSize: fontSize.base, color: colors.onSurface, marginLeft: 40 },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  warnText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  example: { backgroundColor: colors.surfaceSecondary, padding: spacing.md, borderRadius: radius.md, gap: 4 },
  exTitle: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  exText: { fontSize: fontSize.base, color: colors.onSurface },
  checkRow: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.sm, minHeight: 64 },
  box: { width: 44, height: 44, borderRadius: 8, borderWidth: 3, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  checkText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  doneBox: { alignItems: "center", gap: spacing.sm, padding: spacing.md, backgroundColor: colors.brandTertiary, borderRadius: radius.md },
  doneText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
});
