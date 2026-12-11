import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const ASSUNTOS: [string, string][] = [["acesso", "Entrar na conta ou PIN"], ["pagamento", "Assinatura ou créditos"], ["servico", "Um serviço não funcionou"], ["documento", "Documento ou relatório"], ["outro", "Outro assunto"]];
const STATUS: Record<string, string> = { aberto: "Aguardando a equipe", em_atendimento: "Em atendimento", respondido: "Respondido", concluido: "Concluído" };
const dia = (s?: string) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");

/** Pedido de suporte: o usuário escreve para a equipe e acompanha as respostas aqui mesmo. */
export function PedidoSuporte() {
  const [assunto, setAssunto] = useState("servico");
  const [texto, setTexto] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [lista, setLista] = useState<any[] | null>(null);
  const load = useCallback(() => { api<any[]>("/suporte/pedidos").then(setLista).catch(() => setLista([])); }, []);
  useFocusEffect(load);
  const enviar = async () => {
    setBusy(true); setMsg(null);
    try {
      await api("/suporte/pedidos", { method: "POST", body: JSON.stringify({ assunto, mensagem: texto.trim() }) });
      setTexto(""); setMsg({ ok: true, t: "Mensagem enviada. A equipe responde aqui, em até 2 dias úteis." }); load();
    } catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("5 pedidos") ? "Você já tem 5 pedidos em aberto. Aguarde a resposta." : "Não foi possível enviar agora. Tente de novo." }); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.box} testID="suporte-pedido">
      <Text style={s.label}>Sobre o que é?</Text>
      <View style={s.chips}>
        {ASSUNTOS.map(([k, t]) => (
          <Pressable key={k} testID={`suporte-assunto-${k}`} onPress={() => setAssunto(k)} style={[s.chip, assunto === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: assunto === k }}>
            <Text style={[s.chipT, assunto === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <Text style={s.label}>Sua mensagem</Text>
      <TextInput testID="suporte-texto" style={s.input} value={texto} onChangeText={setTexto} multiline maxLength={3000}
        placeholder="Conte o que aconteceu e em qual tela" placeholderTextColor={colors.muted} />
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="suporte-msg">{msg.t}</Text> : null}
      <PrimaryButton testID="suporte-enviar" title="Enviar para a equipe" onPress={enviar} loading={busy} disabled={texto.trim().length < 5} />
      <Text style={s.label}>Meus pedidos</Text>
      {!lista ? <ActivityIndicator color={colors.brandPrimary} /> : !lista.length ? <Text style={s.p}>Nenhum pedido ainda.</Text> : lista.map((p) => (
        <View key={p.pedido_id} style={s.card} testID={`suporte-item-${p.pedido_id}`}>
          <View style={s.row}>
            <Text style={s.t}>{p.assunto_nome}</Text>
            <Text style={[s.tag, p.status !== "aberto" && { color: colors.success, borderColor: colors.success }]}>{STATUS[p.status] || p.status}</Text>
          </View>
          <Text style={s.small}>{dia(p.criado_em)}</Text>
          <Text style={s.p}>{p.mensagem}</Text>
          {(p.respostas || []).map((r: any, i: number) => (
            <View key={i} style={s.resp}>
              <Text style={s.who}>Equipe · {dia(r.em)}</Text>
              <Text style={s.p}>{r.texto}</Text>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.full ?? 999, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 110, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface, backgroundColor: colors.surfaceSecondary, textAlignVertical: "top" },
  card: { gap: 6, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  tag: { fontSize: fontSize.sm, fontWeight: "700", color: colors.warning, borderWidth: 1, borderColor: colors.warning, borderRadius: radius.sm, paddingHorizontal: spacing.xs, paddingVertical: 2 },
  p: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted },
  resp: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  who: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
