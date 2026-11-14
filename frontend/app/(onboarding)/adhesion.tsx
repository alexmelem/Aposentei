import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export default function Adhesion() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [withLawyer, setWithLawyer] = useState<boolean | null>(null);
  const [agree, setAgree] = useState(false);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { api("/adhesion").then((a: any) => { if (a) { setDone(a); setWithLawyer(a.with_lawyer); setAgree(true); } }).catch(() => {}); }, []);

  const submit = async () => {
    if (withLawyer === null) return setError("Escolha uma das opções.");
    if (!agree) return setError("Marque que você concorda para continuar.");
    setError(null); setSaving(true);
    try { setDone(await api("/adhesion", { method: "POST", body: JSON.stringify({ with_lawyer: withLawyer, accepted: true }) })); }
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
          title="Fazer sozinho com o app" pct="15%"
          lines={["O app te guia passo a passo", "15% do valor atrasado (retroativo)", "Pago em 12 parcelas"]} />
        <Option testID="adhesion-option-lawyer" selected={withLawyer === true} onPress={() => !done && setWithLawyer(true)}
          title="Com apoio de advogado" pct="30%"
          lines={["Advogado cuida do seu pedido", "Reunião pelo Google Meet", "30% do valor atrasado (retroativo)", "Pago em 12 parcelas"]} />

        <View style={styles.warn}>
          <MaterialCommunityIcons name="alert-circle" size={28} color={colors.warning} />
          <Text style={styles.warnText}>Se o pedido for negado e for preciso fazer recurso ou entrar na Justiça, o apoio do advogado é obrigatório (30%).</Text>
        </View>

        <View style={styles.example}>
          <Text style={styles.exTitle}>Exemplo</Text>
          <Text style={styles.exText}>Se você receber R$ 6.000 de atrasados:</Text>
          <Text style={styles.exText}>• Sozinho: R$ 900 (12x de R$ 75)</Text>
          <Text style={styles.exText}>• Com advogado: R$ 1.800 (12x de R$ 150)</Text>
        </View>

        <Pressable testID="adhesion-agree" onPress={() => !done && setAgree(!agree)} style={styles.checkRow}>
          <View style={[styles.box, agree && styles.boxOn]}>{agree && <MaterialCommunityIcons name="check-bold" size={28} color={colors.onBrandPrimary} />}</View>
          <Text style={styles.checkText}>Li e concordo com os valores. Sei que só pago se o benefício for aprovado e eu receber.</Text>
        </Pressable>

        {error ? <Text style={styles.err} testID="adhesion-error">{error}</Text> : null}

        {done ? (
          <View style={styles.doneBox} testID="adhesion-done">
            <MaterialCommunityIcons name="check-circle" size={44} color={colors.success} />
            <Text style={styles.doneText}>Termo aceito: {done.percentage}% em {done.installments} parcelas.</Text>
            <PrimaryButton testID="adhesion-next-docs" title="Enviar documentos" onPress={() => router.replace("/documents")} />
            {!done.with_lawyer ? (
              <PrimaryButton testID="adhesion-upgrade-lawyer" title="Quero apoio de advogado (30%)" variant="outline"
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
