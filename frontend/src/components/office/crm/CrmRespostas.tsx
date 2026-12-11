import { useCallback, useEffect, useState } from "react";
import { Pressable, ScrollView, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Folha } from "./Folha";
import { cs } from "./estilo";

type R = { titulo: string; texto: string };

/** Respostas prontas do WhatsApp: um toque coloca o texto (com o nome do contato) na caixa de resposta. */
export function CrmRespostas({ nome, onUsar }: { nome: string; onUsar: (t: string) => void }) {
  const [d, setD] = useState<{ respostas: R[]; espaco: string; pode_editar: boolean } | null>(null);
  const [editar, setEditar] = useState(false);
  const [rs, setRs] = useState<R[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>("/office/crm/respostas").then(setD).catch(() => setD(null)), []);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const primeiro = (nome || "").trim().split(/\s+/)[0] || "";
  const preencher = (t: string) => {
    let x = t.replace(/\{espaco\}/g, d.espaco);
    x = primeiro ? x.replace(/\{nome\}/g, primeiro) : x.replace(/,?\s*\{nome\}\s*,?/g, " ").replace(/\s+([,.!?])/g, "$1").replace(/\s{2,}/g, " ").trim();
    return x.charAt(0).toUpperCase() + x.slice(1);
  };
  const salvar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/crm/respostas", { method: "PUT", body: JSON.stringify({ respostas: rs.filter((r) => r.titulo.trim() && r.texto.trim()) }) }); setEditar(false); load(); }
    catch { setErr("Confira cada resposta: título com 2 a 40 letras e texto com 2 a 1.000 letras."); } finally { setBusy(false); }
  };
  return (
    <View style={{ gap: 4 }} testID="wa-respostas">
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs, alignItems: "center" }} keyboardShouldPersistTaps="handled">
        <MaterialCommunityIcons name="lightning-bolt-outline" size={20} color={colors.warning} />
        {d.pode_editar ? <Pressable testID="wa-respostas-editar" onPress={() => { setRs(d.respostas.map((r) => ({ ...r }))); setErr(null); setEditar(true); }} style={[cs.chip, { minHeight: 40 }]} accessibilityLabel="Editar respostas prontas">
          <MaterialCommunityIcons name="pencil-outline" size={18} color={colors.onSurface} />
        </Pressable> : null}
        {d.respostas.map((r, i) => (
          <Pressable key={i} testID={`wa-resposta-${i}`} onPress={() => onUsar(preencher(r.texto))} style={[cs.chip, { minHeight: 40 }]} accessibilityRole="button" accessibilityHint="Coloca o texto na resposta">
            <Text style={cs.chipT}>{r.titulo}</Text>
          </Pressable>
        ))}
      </ScrollView>
      <Folha visivel={editar} titulo="Respostas prontas" sub="Use {nome} para o primeiro nome do contato" onFechar={() => setEditar(false)} testID="wa-respostas-form">
        {rs.map((r, i) => (
          <View key={i} style={cs.card}>
            <View style={cs.row}>
              <TextInput testID={`wa-resp-titulo-${i}`} style={[cs.input, { flex: 1, minWidth: 0 }]} value={r.titulo} maxLength={40} placeholder="Título do botão" placeholderTextColor={colors.muted}
                onChangeText={(v) => setRs(rs.map((x, j) => (j === i ? { ...x, titulo: v } : x)))} />
              <Pressable testID={`wa-resp-remover-${i}`} onPress={() => setRs(rs.filter((_, j) => j !== i))} style={cs.icone} accessibilityLabel="Remover resposta">
                <MaterialCommunityIcons name="trash-can-outline" size={22} color={colors.error} />
              </Pressable>
            </View>
            <TextInput testID={`wa-resp-texto-${i}`} style={[cs.input, { minHeight: 90, textAlignVertical: "top", paddingTop: 12 }]} multiline maxLength={1000} value={r.texto}
              onChangeText={(v) => setRs(rs.map((x, j) => (j === i ? { ...x, texto: v } : x)))} />
          </View>
        ))}
        {rs.length < 20 ? <PrimaryButton testID="wa-resp-nova" title="Nova resposta" variant="outline" onPress={() => setRs([...rs, { titulo: "", texto: "" }])} /> : null}
        {err ? <Text style={cs.err}>{err}</Text> : null}
        <PrimaryButton testID="wa-resp-salvar" title="Salvar respostas" loading={busy} onPress={salvar} />
      </Folha>
    </View>
  );
}
