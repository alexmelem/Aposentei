import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Q =
  | { key: string; kind: "yesno"; text: string; help?: string; show?: (a: any) => boolean }
  | { key: string; kind: "number"; text: string; help?: string; show?: (a: any) => boolean }
  | { key: string; kind: "choice"; text: string; options: { label: string; value: string }[]; show?: (a: any) => boolean }
  | { key: string; kind: "text"; text: string; help?: string; show?: (a: any) => boolean };

const QUESTIONS: Q[] = [
  { key: "idade", kind: "number", text: "Quantos anos você tem?" },
  { key: "sexo", kind: "choice", text: "Você é:", options: [{ label: "Mulher", value: "F" }, { label: "Homem", value: "M" }] },
  { key: "familiar_faleceu", kind: "yesno", text: "Alguém da sua família que te sustentava faleceu?", help: "Marido, esposa, pai, mãe ou filho." },
  { key: "tem_doenca_ou_acidente", kind: "yesno", text: "Você tem alguma doença ou sofreu um acidente?" },
  { key: "tem_laudo_medico", kind: "yesno", text: "Você tem laudo ou atestado do médico?", show: (a) => a.tem_doenca_ou_acidente },
  { key: "tempo_afastado_dias", kind: "number", text: "Há quantos dias você não consegue trabalhar?", help: "Se não sabe, coloque um número aproximado.", show: (a) => a.tem_doenca_ou_acidente },
  { key: "incapacidade_permanente", kind: "yesno", text: "O médico disse que você não vai mais conseguir trabalhar?", show: (a) => a.tem_doenca_ou_acidente },
  { key: "acidente_no_trabalho", kind: "yesno", text: "Foi um acidente e ficou com alguma sequela?", help: "Por exemplo: perdeu movimento de um dedo, dor que não passa.", show: (a) => a.tem_doenca_ou_acidente },
  { key: "trabalhou_com_carteira", kind: "yesno", text: "Você já trabalhou de carteira assinada ou pagou o INSS (carnê)?" },
  { key: "anos_contribuicao", kind: "number", text: "Por quantos anos, mais ou menos, você pagou o INSS?", show: (a) => a.trabalhou_com_carteira },
  { key: "trabalho_rural", kind: "yesno", text: "Você trabalha ou trabalhou na roça (trabalho rural)?" },
  { key: "trabalho_perigoso", kind: "yesno", text: "Trabalhou com barulho alto, produtos químicos, eletricidade ou em hospital?", show: (a) => a.trabalhou_com_carteira },
  { key: "professor", kind: "yesno", text: "Você foi professor(a)?", show: (a) => a.trabalhou_com_carteira },
  { key: "tem_deficiencia", kind: "yesno", text: "Você tem alguma deficiência?", help: "Física, visual, auditiva, intelectual ou mental." },
  { key: "renda_familiar_baixa", kind: "yesno", text: "A renda da sua casa é menor que R$ 380 por pessoa?", help: "Some o que todos ganham e divida pelo número de pessoas." },
  { key: "sintomas", kind: "text", text: "Conte com suas palavras o que está acontecendo (opcional)", help: "Pode pular se quiser." },
];

export default function Triage() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [answers, setAnswers] = useState<any>({});
  const [idx, setIdx] = useState(0);
  const [num, setNum] = useState("");
  const [txt, setTxt] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const visible = QUESTIONS.filter((q) => !q.show || q.show(answers));
  const q = visible[Math.min(idx, visible.length - 1)];
  const total = visible.length;

  const finish = async (final: any) => {
    setSaving(true); setError(null);
    try {
      await api("/triage", { method: "POST", body: JSON.stringify(final) });
      router.replace("/(onboarding)/result");
    } catch { setError("Não foi possível salvar. Tente de novo."); } finally { setSaving(false); }
  };

  const answer = (value: any) => {
    const next = { ...answers, [q.key]: value };
    setAnswers(next);
    setNum(""); setTxt("");
    const nextVisible = QUESTIONS.filter((qq) => !qq.show || qq.show(next));
    const pos = nextVisible.findIndex((qq) => qq.key === q.key);
    if (pos >= nextVisible.length - 1) finish(next);
    else setIdx(pos + 1);
  };

  const goBack = () => (idx > 0 ? setIdx(idx - 1) : router.back());

  return (
    <View style={styles.root}>
      <ScreenHeader title="Triagem" onBack={goBack} />
      <View style={styles.progressWrap}>
        <View style={[styles.progressBar, { width: `${((idx + 1) / total) * 100}%` }]} />
      </View>
      <Text style={styles.counter} testID="triage-counter">Pergunta {idx + 1}</Text>
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + spacing.lg }]} keyboardShouldPersistTaps="handled">
          <Text style={styles.question} testID="triage-question">{q.text}</Text>
          {"help" in q && q.help ? <Text style={styles.help}>{q.help}</Text> : null}
          <View style={{ flex: 1 }} />
          {q.kind === "yesno" && (
            <View style={styles.yesno}>
              <Pressable testID="triage-yes" style={[styles.bigBtn, { backgroundColor: colors.brandPrimary }]} onPress={() => answer(true)} disabled={saving}>
                <MaterialCommunityIcons name="check-bold" size={36} color="#FFFFFF" />
                <Text style={styles.bigBtnText}>Sim</Text>
              </Pressable>
              <Pressable testID="triage-no" style={[styles.bigBtn, { backgroundColor: colors.brandSecondary }]} onPress={() => answer(false)} disabled={saving}>
                <MaterialCommunityIcons name="close-thick" size={36} color="#FFFFFF" />
                <Text style={styles.bigBtnText}>Não</Text>
              </Pressable>
            </View>
          )}
          {q.kind === "choice" && (
            <View style={styles.yesno}>
              {q.options.map((o) => (
                <Pressable key={o.value} testID={`triage-choice-${o.value}`} style={[styles.bigBtn, { backgroundColor: colors.brandPrimary }]} onPress={() => answer(o.value)}>
                  <Text style={styles.bigBtnText}>{o.label}</Text>
                </Pressable>
              ))}
            </View>
          )}
          {q.kind === "number" && (
            <View style={{ gap: spacing.md }}>
              <TextInput testID="triage-number" style={styles.input} value={num} onChangeText={(t) => setNum(t.replace(/[^0-9]/g, ""))} keyboardType="number-pad" placeholder="Digite o número" placeholderTextColor={colors.muted} maxLength={3} />
              <PrimaryButton testID="triage-next" title="Continuar" disabled={!num} onPress={() => answer(parseInt(num, 10))} loading={saving} />
            </View>
          )}
          {q.kind === "text" && (
            <View style={{ gap: spacing.md }}>
              <TextInput testID="triage-text" style={[styles.input, { minHeight: 120, textAlignVertical: "top", paddingTop: spacing.md }]} value={txt} onChangeText={setTxt} multiline placeholder="Ex: tenho dor nas costas e não consigo trabalhar" placeholderTextColor={colors.muted} />
              <PrimaryButton testID="triage-finish" title={txt.trim() ? "Ver resultado" : "Pular e ver resultado"} onPress={() => answer(txt.trim() || undefined)} loading={saving} />
            </View>
          )}
          {error ? <Text style={styles.err}>{error}</Text> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  progressWrap: { height: 10, backgroundColor: colors.surfaceTertiary, marginHorizontal: spacing.md, marginTop: spacing.md, borderRadius: 5, overflow: "hidden" },
  progressBar: { height: 10, backgroundColor: colors.brandPrimary },
  counter: { fontSize: fontSize.sm, color: colors.muted, marginHorizontal: spacing.md, marginTop: spacing.xs, fontWeight: "600" },
  body: { flexGrow: 1, padding: spacing.md, gap: spacing.md },
  question: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface, lineHeight: 42, marginTop: spacing.md },
  help: { fontSize: fontSize.lg, color: colors.muted, lineHeight: 30 },
  yesno: { gap: spacing.md },
  bigBtn: { minHeight: 88, borderRadius: radius.lg, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.sm },
  bigBtnText: { color: "#FFFFFF", fontSize: fontSize.xl, fontWeight: "800" },
  input: { minHeight: 72, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.xl, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  err: { color: colors.error, fontSize: fontSize.base, textAlign: "center", fontWeight: "600" },
});
