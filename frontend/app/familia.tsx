import { useEffect, useState } from "react";
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { BpcFamilyResult, type BpcCalc } from "@/src/components/BpcFamilyResult";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Rel = { key: string; label: string; in_group: boolean };
type Member = { name: string; relation: string; civil: string; income: string; min_benefit: boolean };
type Opt = { key: string; label: string };

const toNum = (v: string) => {
  let s = String(v || "").replace(/[^\d,.]/g, "");
  // Sem vírgula e com um único ponto seguido de 1–2 dígitos: o ponto é o decimal (ex.: 800.50).
  if (!s.includes(",") && /^\d+\.\d{1,2}$/.test(s)) return Number(s) || 0;
  s = s.replace(/\./g, "").replace(",", ".");
  return Number(s) || 0;
};
const toTxt = (n: number) => (n ? n.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".") : "");

export default function Familia() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rels, setRels] = useState<Rel[]>([]);
  const [own, setOwn] = useState("");
  const [ownCivil, setOwnCivil] = useState("");
  const [civils, setCivils] = useState<Opt[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [calc, setCalc] = useState<BpcCalc | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openRel, setOpenRel] = useState<number | null>(null);

  useEffect(() => {
    api<{ relations: Rel[]; civil: Opt[]; family: BpcCalc | null }>("/bpc-family").then((r) => {
      setRels(r.relations); setCivils(r.civil || []);
      if (r.family) {
        setOwn(toTxt(r.family.own_income)); setOwnCivil(r.family.own_civil || "");
        setMembers(r.family.members.map((m) => ({ name: m.name, relation: m.relation, civil: m.civil || "", income: toTxt(m.income), min_benefit: !!m.min_benefit })));
        setCalc(r.family);
      }
    }).catch(() => setError("Não foi possível carregar. Tente de novo.")).finally(() => setLoading(false));
  }, []);

  const upd = (i: number, p: Partial<Member>) => { setMembers((ms) => ms.map((m, j) => (j === i ? { ...m, ...p } : m))); setCalc(null); setError(null); };
  const add = () => { setMembers((ms) => [...ms, { name: "", relation: "", civil: "", income: "", min_benefit: false }]); setOpenRel(members.length); setCalc(null); };
  const remove = (i: number) => { setMembers((ms) => ms.filter((_, j) => j !== i)); setOpenRel(null); setCalc(null); };
  const relLabel = (k: string) => rels.find((r) => r.key === k)?.label;

  const save = async () => {
    if (members.some((m) => !m.name.trim() || !m.relation || !m.civil)) return setError("Preencha o nome, o parentesco e o estado civil de cada pessoa.");
    setSaving(true); setError(null);
    try {
      const r = await api<BpcCalc>("/bpc-family", { method: "PUT", body: JSON.stringify({ own_income: toNum(own), own_civil: ownCivil, members: members.map((m) => ({ name: m.name, relation: m.relation, civil: m.civil, income: toNum(m.income), min_benefit: m.min_benefit })) }) });
      setCalc(r);
    } catch { setError("Não foi possível calcular. Tente de novo."); } finally { setSaving(false); }
  };

  if (loading) return <View style={styles.root}><ScreenHeader title="Minha família (BPC)" /><View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View></View>;

  return (
    <View style={styles.root}>
      <ScreenHeader title="Minha família (BPC)" />
      <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={[styles.content, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
          <Text style={styles.intro}>Coloque todas as pessoas que moram na sua casa. O app mostra quem entra na conta do INSS e calcula a renda por pessoa.</Text>
          <ListenButton text="Coloque todas as pessoas que moram na sua casa, com o parentesco e quanto cada uma ganha por mês. O app mostra quem entra na conta do INSS e calcula a renda por pessoa." testID="family-listen" />

          <View style={styles.card}>
            <Text style={styles.h}>Você (quem vai pedir o BPC)</Text>
            <Text style={styles.label}>Quanto você ganha por mês (R$)? Se nada, deixe vazio.</Text>
            <TextInput testID="family-own-income" style={styles.input} value={own} onChangeText={(v) => { setOwn(v); setCalc(null); }} keyboardType="decimal-pad" placeholder="0,00" placeholderTextColor={colors.muted} />
            <Text style={styles.label}>Seu estado civil</Text>
            <CivilChips options={civils} value={ownCivil} onChange={(v) => { setOwnCivil(v); setCalc(null); }} testID="family-own-civil" />
          </View>

          {members.map((m, i) => (
            <View key={i} style={styles.card} testID={`family-member-${i}`}>
              <View style={styles.row}>
                <Text style={[styles.h, { flex: 1 }]}>Pessoa {i + 1}</Text>
                <Pressable testID={`family-remove-${i}`} accessibilityRole="button" accessibilityLabel={`Tirar pessoa ${i + 1}`} style={styles.iconBtn} onPress={() => remove(i)}>
                  <MaterialCommunityIcons name="trash-can-outline" size={26} color={colors.error} />
                </Pressable>
              </View>
              <Text style={styles.label}>Nome</Text>
              <TextInput testID={`family-name-${i}`} style={styles.input} value={m.name} onChangeText={(v) => upd(i, { name: v })} placeholder="Nome da pessoa" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>Parentesco com você</Text>
              <Pressable testID={`family-rel-${i}`} accessibilityRole="button" style={[styles.input, styles.select]} onPress={() => setOpenRel(openRel === i ? null : i)}>
                <Text style={[styles.selectText, !m.relation && { color: colors.muted }]}>{relLabel(m.relation) || "Toque para escolher"}</Text>
                <MaterialCommunityIcons name={openRel === i ? "chevron-up" : "chevron-down"} size={26} color={colors.onSurface} />
              </Pressable>
              {openRel === i ? (
                <View style={styles.relList}>
                  {rels.map((r) => (
                    <Pressable key={r.key} testID={`family-rel-${i}-${r.key}`} accessibilityRole="button" style={[styles.relItem, m.relation === r.key && styles.relOn]} onPress={() => { upd(i, { relation: r.key }); setOpenRel(null); }}>
                      <Text style={[styles.relText, m.relation === r.key && { color: colors.onBrandPrimary }]}>{r.label}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
              <Text style={styles.label}>Estado civil</Text>
              <CivilChips options={civils} value={m.civil} onChange={(v) => upd(i, { civil: v })} testID={`family-civil-${i}`} />
              <Text style={styles.label}>Quanto ganha por mês (R$)?</Text>
              <TextInput testID={`family-income-${i}`} style={styles.input} value={m.income} onChangeText={(v) => upd(i, { income: v })} keyboardType="decimal-pad" placeholder="0,00" placeholderTextColor={colors.muted} />
              <Pressable testID={`family-minben-${i}`} accessibilityRole="checkbox" aria-checked={m.min_benefit} accessibilityState={{ checked: m.min_benefit }} style={styles.check} onPress={() => upd(i, { min_benefit: !m.min_benefit })}>
                <MaterialCommunityIcons name={m.min_benefit ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
                <Text style={styles.checkText}>Recebe BPC ou aposentadoria de 1 salário mínimo e tem 65 anos ou mais ou tem deficiência</Text>
              </Pressable>
            </View>
          ))}

          <PrimaryButton testID="family-add" title="Adicionar pessoa da casa" variant="outline" onPress={add} icon={<MaterialCommunityIcons name="account-plus" size={26} color={colors.brandPrimary} />} />
          {error ? <Text style={styles.err} testID="family-error">{error}</Text> : null}
          <PrimaryButton testID="family-calc" title="Calcular a renda da família" onPress={save} loading={saving} icon={<MaterialCommunityIcons name="calculator" size={26} color={colors.onBrandPrimary} />} />

          {calc ? <BpcFamilyResult calc={calc} onLegal={() => router.push("/profissionais" as any)} /> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

function CivilChips({ options, value, onChange, testID }: { options: Opt[]; value: string; onChange: (v: string) => void; testID: string }) {
  return (
    <View style={styles.chips} testID={testID}>
      {options.map((o) => {
        const on = value === o.key;
        return (
          <Pressable key={o.key} testID={`${testID}-${o.key}`} accessibilityRole="radio" accessibilityState={{ selected: on }} style={[styles.chip, on && styles.relOn]} onPress={() => onChange(o.key)}>
            <Text style={[styles.relText, on && { color: colors.onBrandPrimary }]}>{o.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 48, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  content: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: 720, alignSelf: "center" },
  intro: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 30 },
  card: { padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
  select: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  selectText: { flex: 1, fontSize: fontSize.lg, color: colors.onSurface },
  relList: { gap: spacing.xs },
  relItem: { minHeight: 52, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  relOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  relText: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  check: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  checkText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  iconBtn: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
});
