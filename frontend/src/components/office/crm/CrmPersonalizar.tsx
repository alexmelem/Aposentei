import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./estilo";

/** CRM personalizado: a IA renomeia funis, etapas, tipos de tarefa e áreas para o negócio (2 créditos). Dá para desfazer. */
export function CrmPersonalizar({ onMudou }: { onMudou: () => void }) {
  const [aberto, setAberto] = useState(false);
  const [txt, setTxt] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const run = async (f: () => Promise<any>, ok: string) => { setBusy(true); setErr(null); try { await f(); setMsg(ok); onMudou(); } catch (e) { setErr(msgErro(e)); } finally { setBusy(false); } };
  if (!aberto) return <Pressable testID="crm-ia-abrir" onPress={() => setAberto(true)} style={[cs.chip, { alignSelf: "flex-start" }]}><Text style={cs.chipT}>✨ Personalizar o CRM com a IA</Text></Pressable>;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="crm-ia">
      <Text style={cs.label}>Descreva o seu negócio e como você atende</Text>
      <TextInput testID="crm-ia-txt" value={txt} onChangeText={setTxt} multiline maxLength={2000} placeholder="Ex.: clínica de fisioterapia; o paciente agenda, faz avaliação, segue um plano de 10 sessões e depois volta para manutenção." placeholderTextColor={colors.muted} style={[cs.input, { minHeight: 90, textAlignVertical: "top" }]} />
      <Text style={cs.p}>A IA troca os nomes das etapas, dos tipos de tarefa e das áreas. Seus clientes e tarefas continuam onde estão. Custa 2 créditos.</Text>
      <View style={cs.chips}>
        <Pressable testID="crm-ia-gerar" disabled={busy || txt.trim().length < 20} onPress={() => run(() => api("/office/crm/personalizar", { method: "POST", body: JSON.stringify({ descricao: txt }) }), "CRM personalizado.")} style={[cs.chip, cs.chipOn, (busy || txt.trim().length < 20) && { opacity: 0.5 }]}><Text style={[cs.chipT, cs.chipTOn]}>{busy ? "Montando…" : "Montar com a IA (2 créditos)"}</Text></Pressable>
        <Pressable testID="crm-ia-desfazer" disabled={busy} onPress={() => run(() => api("/office/crm/personalizar", { method: "DELETE" }), "Voltou ao CRM padrão.")} style={cs.chip}><Text style={cs.chipT}>Voltar ao padrão</Text></Pressable>
        <Pressable testID="crm-ia-fechar" onPress={() => setAberto(false)} style={cs.chip}><Text style={cs.chipT}>Fechar</Text></Pressable>
      </View>
      {msg ? <Text style={[cs.p, { color: colors.success }]} testID="crm-ia-msg">{msg}</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
    </View>
  );
}
