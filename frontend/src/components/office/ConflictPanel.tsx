import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { BotaoAcao } from "@/src/components/BotaoAcao";

const TIPO: Record<string, { t: string; c: string }> = {
  nenhum: { t: "Sem conflito", c: colors.success },
  potencial: { t: "Conflito potencial: registre a decisão antes de abrir", c: colors.warning },
  confirmado: { t: "Conflito confirmado: o caso não pode seguir", c: colors.error },
};
const DEC: Record<string, string> = { seguir: "Seguir", recusar: "Recusar", encaminhar: "Encaminhar" };

/** Etapa 14: consulta de conflito antes do conteúdo, parte da empresa e decisão com motivo (registro imutável). */
export function ConflictPanel({ officeId, caseId }: { officeId: string; caseId: string }) {
  const h = { headers: { "X-Office-Id": officeId } };
  const [c, setC] = useState<any>(null);
  const [doc, setDoc] = useState("");
  const [inicio, setInicio] = useState("");
  const [papel, setPapel] = useState<"cliente" | "parte_contraria">("parte_contraria");
  const [motivo, setMotivo] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  const load = async () => { try { setC(await api<any>(`/office/cases/${caseId}/conflito`, h)); } catch { setErr("Não foi possível consultar agora."); } };
  const addParty = async () => {
    setErr(null);
    try {
      await api(`/office/cases/${caseId}/parties`, { method: "POST", body: JSON.stringify({ documento: doc, inicio: inicio || null, papel }), ...h });
      setOk(doc.trim() ? "Empresa registrada." : "Registrada sem documento: sem esse dado, o conflito fica como potencial.");
      setDoc(""); setInicio(""); await load();
    }
    catch { setErr("Confira o documento e a data (AAAA-MM-DD)."); }
  };
  const decide = async (decisao: string) => {
    setErr(null);
    try { await api(`/office/cases/${caseId}/conflito/decisao`, { method: "POST", body: JSON.stringify({ decisao, motivo }), ...h }); setMotivo(""); await load(); }
    catch (e: any) { setErr(String(e?.message || "").includes("confirmado") ? "Conflito confirmado não permite seguir." : "Escreva o motivo com pelo menos 40 letras."); }
  };

  if (!c) {
    return (
      <Pressable testID={`conflict-check-${caseId}`} accessibilityRole="button" onPress={load} style={styles.outline}>
        <Text style={styles.outlineText}>Checar conflito</Text>
      </Pressable>
    );
  }
  const s = TIPO[c.tipo];
  return (
    <View style={styles.box} testID={`conflict-panel-${caseId}`}>
      <Text style={[styles.status, { color: s.c }]} testID={`conflict-status-${caseId}`}>
        {c.tipo === "potencial" && c.decisao ? `Conflito potencial · decisão registrada: ${DEC[c.decisao]}` : s.t}
      </Text>
      {ok ? <Text style={[styles.small, { color: colors.success }]}>{ok}</Text> : null}
      {err ? <Text style={[styles.small, { color: colors.error }]}>{err}</Text> : null}
      <TextInput testID={`conflict-doc-${caseId}`} style={styles.input} value={doc} onChangeText={setDoc} keyboardType="number-pad" placeholder="CNPJ ou CPF da empresa" placeholderTextColor={colors.muted} />
      <TextInput testID={`conflict-inicio-${caseId}`} style={styles.input} value={inicio} onChangeText={setInicio} placeholder="Início (AAAA-MM-DD)" placeholderTextColor={colors.muted} />
      <View style={styles.row}>
        {(["parte_contraria", "cliente"] as const).map((p) => (
          <Pressable key={p} testID={`conflict-papel-${p}-${caseId}`} onPress={() => setPapel(p)} style={[styles.chip, papel === p && styles.chipOn]}>
            <Text style={[styles.small, { fontWeight: "700", color: papel === p ? colors.onBrandPrimary : colors.onSurface }]}>{p === "cliente" ? "Empresa é cliente" : "Empresa é a parte contrária"}</Text>
          </Pressable>
        ))}
      </View>
      <BotaoAcao testID={`conflict-add-${caseId}`} onPress={addParty} icon="check-circle-outline" title="Registrar empresa" />
      {c.decisoes_permitidas?.length ? (<>
        <TextInput testID={`conflict-motivo-${caseId}`} style={[styles.input, { minHeight: 80 }]} multiline value={motivo} onChangeText={setMotivo} placeholder="Motivo da decisão (mínimo 40 letras)" placeholderTextColor={colors.muted} />
        <View style={styles.row}>
          {c.decisoes_permitidas.map((d: string) => (
            <Pressable key={d} testID={`conflict-decide-${d}-${caseId}`} disabled={motivo.trim().length < 40} onPress={() => decide(d)} style={[styles.chip, motivo.trim().length < 40 && { opacity: 0.5 }]}>
              <Text style={[styles.small, { fontWeight: "700", color: colors.onSurface }]}>{DEC[d]}</Text>
            </Pressable>
          ))}
        </View>
      </>) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  status: { fontSize: fontSize.sm, fontWeight: "800" },
  small: { fontSize: fontSize.sm, color: colors.muted },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
