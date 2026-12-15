import { useState } from "react";
import { Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs } from "@/src/components/office/crm/estilo";

/** Suporte por IA: só dúvidas de uso do app (documentos, planos, notas, DJEN); perguntas sobre um caso vão para o time. */
export function SuporteIA() {
  const [p, setP] = useState("");
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const perguntar = async () => {
    setBusy(true); setErr(null);
    try { setR(await api<any>("/suporte/ia", { method: "POST", body: JSON.stringify({ pergunta: p.trim() }) })); } catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="suporte-ia">
      <View style={cs.row}>
        <MaterialCommunityIcons name="lifebuoy" size={24} color={colors.brandPrimary} />
        <Text style={[cs.nome, { flex: 1 }]}>Dúvida sobre o app</Text>
      </View>
      <Text style={cs.p}>Pergunte como usar um serviço, quais documentos enviar, o que o plano inclui ou como emitir nota. Sobre o seu caso, chamamos o time.</Text>
      <TextInput testID="suporte-ia-pergunta" value={p} onChangeText={setP} placeholder="Ex.: como emito uma nota fiscal?" placeholderTextColor={colors.muted} multiline style={[cs.input, { minHeight: 72, textAlignVertical: "top" }]} />
      <BotaoAcao testID="suporte-ia-enviar" icon="send-outline" title="Perguntar" disabled={p.trim().length < 2} loading={busy} onPress={perguntar} />
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {r ? <View style={[cs.card, { gap: spacing.xs, borderColor: r.escalar ? colors.warning : colors.border }]} testID="suporte-ia-resposta">
        <Text style={cs.p}>{r.resposta}</Text>
        {r.escalar ? <Text style={[cs.p, { fontWeight: "700" }]}>Para falar com o time, toque em “Ajuda e suporte” logo abaixo.</Text> : null}
        <Text style={cs.label}>{r.restantes} pergunta(s) restante(s) hoje</Text>
      </View> : null}
    </View>
  );
}
