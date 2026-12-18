import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Switch, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./estilo";

const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];

/** Resposta automática do WhatsApp: fora do horário, boas-vindas e respostas por palavra. O escritório personaliza os textos e o que enviar. */
export function WaAutoResposta() {
  const [c, setC] = useState<any>(null);
  const [aberto, setAberto] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const load = useCallback(() => { api<any>("/office/whatsapp/auto").then(setC).catch(() => setC(null)); }, []);
  useEffect(load, [load]);
  if (!c) return null;
  const set = (k: string, v: any) => setC({ ...c, [k]: v });
  const salvar = async (x = c) => {
    setBusy(true); setMsg("");
    try {
      const { horario_txt, pode, docs_opcoes, variaveis, ...corpo } = x;
      setC(await api<any>("/office/whatsapp/auto", { method: "PUT", body: JSON.stringify(corpo) })); setMsg(x.ativo ? "Resposta automática salva e ligada." : "Resposta automática salva (desligada).");
    } catch (e: any) { setMsg(msgErro(e, "Não foi possível salvar.")); } finally { setBusy(false); }
  };
  const campo = (k: string, ph: string, multi = true, id = k) => (
    <TextInput testID={`wa-auto-${id}`} value={String(c[k] ?? "")} onChangeText={(v) => set(k, v)} editable={c.pode} multiline={multi} placeholder={ph} placeholderTextColor={colors.muted}
      style={[cs.input, multi && { minHeight: 88, textAlignVertical: "top" }]} />
  );
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="wa-auto">
      <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
        <Pressable onPress={() => setAberto(!aberto)} style={{ flex: 1, minHeight: 44, justifyContent: "center" }} testID="wa-auto-abrir" accessibilityRole="button">
          <Text style={cs.nome}>Resposta automática {c.ativo ? "· ligada" : "· desligada"}</Text>
          <Text style={cs.p}>Horário: {c.horario_txt}. Toque para {aberto ? "fechar" : "personalizar"}.</Text>
        </Pressable>
        <Switch value={!!c.ativo} disabled={!c.pode || busy} onValueChange={(v) => salvar({ ...c, ativo: v })} testID="wa-auto-ativo" accessibilityLabel="Ligar a resposta automática" />
      </View>
      {aberto ? (<>
        <Text style={cs.label}>Dias de atendimento</Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
          {DIAS.map((d, i) => { const on = (c.dias || []).includes(i); return (
            <Pressable key={d} disabled={!c.pode} onPress={() => set("dias", on ? c.dias.filter((x: number) => x !== i) : [...c.dias, i])} testID={`wa-auto-dia-${i}`}
              style={[cs.chip, { minHeight: 40, minWidth: 48, justifyContent: "center", alignItems: "center" }, on && { backgroundColor: colors.brandPrimary }]} accessibilityState={{ selected: on }}>
              <Text style={[cs.chipT, on && { color: colors.onBrandPrimary }]}>{d}</Text>
            </Pressable>); })}
        </View>
        <View style={{ flexDirection: "row", gap: spacing.sm }}>
          <View style={{ flex: 1 }}><Text style={cs.label}>Abre às</Text>{campo("inicio", "08:00", false)}</View>
          <View style={{ flex: 1 }}><Text style={cs.label}>Fecha às</Text>{campo("fim", "18:00", false)}</View>
          <View style={{ flex: 1 }}><Text style={cs.label}>Repetir após (h)</Text>
            <TextInput testID="wa-auto-intervalo" value={String(c.intervalo_h)} onChangeText={(v) => set("intervalo_h", Number(v.replace(/\D/g, "")) || 1)} keyboardType="number-pad" style={cs.input} editable={c.pode} />
          </View>
        </View>
        <Text style={cs.label}>Mensagem fora do horário</Text>
        {campo("msg_fora", "Olá, {nome}! ...")}
        <Text style={cs.p}>Pode usar: {(c.variaveis || []).join(" ")}</Text>
        <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}><Switch value={!!c.enviar_horario} disabled={!c.pode} onValueChange={(v) => set("enviar_horario", v)} testID="wa-auto-env-horario" /><Text style={[cs.p, { flex: 1 }]}>Enviar o horário do escritório</Text></View>
        <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}><Switch value={!!c.enviar_docs} disabled={!c.pode} onValueChange={(v) => set("enviar_docs", v)} testID="wa-auto-env-docs" /><Text style={[cs.p, { flex: 1 }]}>Enviar o link de documentos (só para quem já é cliente)</Text></View>
        {c.enviar_docs ? (
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
            {(c.docs_opcoes || []).map((o: any) => { const on = (c.docs_kinds || []).includes(o.kind); return (
              <Pressable key={o.kind} disabled={!c.pode} onPress={() => set("docs_kinds", on ? c.docs_kinds.filter((x: string) => x !== o.kind) : [...(c.docs_kinds || []), o.kind])} testID={`wa-auto-doc-${o.kind}`}
                style={[cs.chip, { minHeight: 40, justifyContent: "center" }, on && { backgroundColor: colors.brandPrimary }]} accessibilityState={{ selected: on }}>
                <Text style={[cs.chipT, on && { color: colors.onBrandPrimary }]}>{o.rotulo}</Text>
              </Pressable>); })}
          </View>
        ) : null}
        <Text style={cs.label}>Link extra (site, agenda, formulário) — opcional</Text>
        {campo("link_extra", "https://", false)}
        <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}><Switch value={!!c.boas_vindas_ativo} disabled={!c.pode} onValueChange={(v) => set("boas_vindas_ativo", v)} testID="wa-auto-boas" /><Text style={[cs.p, { flex: 1 }]}>Boas-vindas no primeiro contato (em horário)</Text></View>
        {c.boas_vindas_ativo ? campo("msg_boas_vindas", "Olá, {nome}! ...") : null}
        <Text style={cs.label}>Respostas por palavra (a qualquer hora)</Text>
        {(c.palavras || []).map((p: any, i: number) => (
          <View key={i} style={{ gap: spacing.xs, paddingTop: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider }}>
            <View style={{ flexDirection: "row", gap: spacing.xs, alignItems: "center" }}>
              <TextInput testID={`wa-auto-palavra-${i}`} value={p.palavra} editable={c.pode} onChangeText={(v) => set("palavras", c.palavras.map((x: any, j: number) => (j === i ? { ...x, palavra: v } : x)))} placeholder="Palavra (ex.: documentos)" placeholderTextColor={colors.muted} style={[cs.input, { flex: 1 }]} />
              {c.pode ? <Pressable onPress={() => set("palavras", c.palavras.filter((_: any, j: number) => j !== i))} style={[cs.chip, { minHeight: 44, justifyContent: "center" }]} testID={`wa-auto-tirar-${i}`}><Text style={[cs.chipT, { color: colors.error }]}>Tirar</Text></Pressable> : null}
            </View>
            <TextInput testID={`wa-auto-resposta-${i}`} value={p.resposta} editable={c.pode} multiline onChangeText={(v) => set("palavras", c.palavras.map((x: any, j: number) => (j === i ? { ...x, resposta: v } : x)))} placeholder="Resposta" placeholderTextColor={colors.muted} style={[cs.input, { minHeight: 64, textAlignVertical: "top" }]} />
          </View>
        ))}
        {c.pode && (c.palavras || []).length < 10 ? <Pressable onPress={() => set("palavras", [...(c.palavras || []), { palavra: "", resposta: "" }])} style={[cs.chip, { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" }]} testID="wa-auto-add-palavra"><Text style={cs.chipT}>+ Resposta por palavra</Text></Pressable> : null}
        {c.pode ? (
          <Pressable onPress={() => salvar()} disabled={busy} testID="wa-auto-salvar" accessibilityRole="button" style={{ minHeight: 48, borderRadius: 10, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" }}>
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>Salvar resposta automática</Text>}
          </Pressable>
        ) : <Text style={cs.p}>Só o proprietário do espaço altera a resposta automática.</Text>}
      </>) : null}
      {msg ? <Text style={cs.p} testID="wa-auto-msg">{msg}</Text> : null}
    </View>
  );
}
