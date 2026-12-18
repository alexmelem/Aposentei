import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Switch, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./estilo";

type Op = { titulo: string; acao: string; resposta: string; area: string; etapa: string; filhos?: Op[] };
const ACOES: [string, string][] = [["responder", "Responde e fica no menu"], ["menu", "Abre outro menu"], ["atendente", "Passa para a equipe"]];

function Escolha({ itens, valor, onMudar, id, pode }: { itens: [string, string][]; valor: string; onMudar: (v: string) => void; id: string; pode: boolean }) {
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
      {itens.map(([k, l]) => { const on = valor === k; return (
        <Pressable key={k || "nenhum"} disabled={!pode} onPress={() => onMudar(k)} testID={`${id}-${k || "nenhum"}`} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on}
          style={[cs.chip, { minHeight: 44, flexGrow: 0 }, on && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]}>
          <Text style={[cs.chipT, on && { color: colors.brandPrimary, fontWeight: "700" }]}>{l}</Text>
        </Pressable>); })}
    </View>
  );
}

/** Robô do WhatsApp com menu fixo: o escritório monta as perguntas; as respostas filtram o contato e o passam para a equipe já no CRM. */
export function WaRobo({ conectado }: { conectado: boolean }) {
  const [c, setC] = useState<any>(null);
  const [aberto, setAberto] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const load = useCallback(() => { api<any>("/office/whatsapp/bot").then(setC).catch(() => setC(null)); }, []);
  useEffect(load, [load]);
  if (!c) return null;
  const pode = !!c.pode;
  const set = (k: string, v: any) => setC({ ...c, [k]: v });
  const salvar = async (x = c) => {
    setBusy(true); setMsg("");
    try {
      const { pode: _p, areas, etapas, variaveis, ...corpo } = x;
      setC(await api<any>("/office/whatsapp/bot", { method: "PUT", body: JSON.stringify(corpo) }));
      setMsg(x.ativo ? "Robô salvo e ligado." : "Robô salvo (desligado).");
    } catch (e: any) { setMsg(msgErro(e, "Confira as opções: título com 2 a 60 letras e até 9 opções por menu.")); } finally { setBusy(false); }
  };
  const areas: [string, string][] = [["", "Sem área"], ...(c.areas || []).map((a: string) => [a, a] as [string, string])];
  const etapas: [string, string][] = [["", "Primeira etapa"], ...(c.etapas || []).map((e: any) => [e.key, e.label] as [string, string])];
  const opcao = (o: Op, mudar: (p: Partial<Op>) => void, tirar: () => void, id: string, filho: boolean) => (
    <View key={id} style={[cs.card, { gap: spacing.xs }, filho && { marginLeft: spacing.md, backgroundColor: colors.surfaceTertiary }]} testID={id}>
      <View style={{ flexDirection: "row", gap: spacing.xs, alignItems: "center" }}>
        <TextInput testID={`${id}-titulo`} value={o.titulo} editable={pode} maxLength={60} onChangeText={(v) => mudar({ titulo: v })} placeholder="Texto da opção" placeholderTextColor={colors.muted} style={[cs.input, { flex: 1 }]} />
        {pode ? <Pressable onPress={tirar} style={[cs.chip, { minHeight: 44, flexGrow: 0 }]} testID={`${id}-tirar`} accessibilityLabel="Tirar opção"><Text style={[cs.chipT, { color: colors.error }]}>Tirar</Text></Pressable> : null}
      </View>
      <Escolha itens={filho ? ACOES.filter(([k]) => k !== "menu") : ACOES} valor={o.acao} onMudar={(v) => mudar({ acao: v, ...(v === "menu" && !(o.filhos || []).length ? { filhos: [{ titulo: "", acao: "atendente", resposta: "", area: "", etapa: "" }] } : {}) })} id={`${id}-acao`} pode={pode} />
      <TextInput testID={`${id}-resposta`} value={o.resposta} editable={pode} multiline maxLength={1000} onChangeText={(v) => mudar({ resposta: v })}
        placeholder={o.acao === "responder" ? "Resposta enviada ao contato" : o.acao === "menu" ? "Pergunta antes do submenu (opcional)" : "Mensagem ao passar para a equipe (opcional)"} placeholderTextColor={colors.muted}
        style={[cs.input, { minHeight: 64, textAlignVertical: "top" }]} />
      {o.acao === "atendente" ? (<>
        <Text style={cs.label}>Área no CRM</Text>
        <Escolha itens={areas} valor={o.area} onMudar={(v) => mudar({ area: v })} id={`${id}-area`} pode={pode} />
        <Text style={cs.label}>Etapa de entrada no CRM</Text>
        <Escolha itens={etapas} valor={o.etapa} onMudar={(v) => mudar({ etapa: v })} id={`${id}-etapa`} pode={pode} />
      </>) : null}
      {o.acao === "menu" && !filho ? (<>
        {(o.filhos || []).map((f, j) => opcao(f, (p) => mudar({ filhos: (o.filhos || []).map((x, k) => (k === j ? { ...x, ...p } : x)) }), () => mudar({ filhos: (o.filhos || []).filter((_, k) => k !== j) }), `${id}-f${j}`, true))}
        {pode && (o.filhos || []).length < 9 ? <Pressable onPress={() => mudar({ filhos: [...(o.filhos || []), { titulo: "", acao: "atendente", resposta: "", area: "", etapa: "" }] })} testID={`${id}-add-filho`}
          style={[cs.chip, { minHeight: 44, alignSelf: "flex-start", flexGrow: 0, marginLeft: spacing.md }]}><Text style={cs.chipT}>+ Escolha no submenu</Text></Pressable> : null}
      </>) : null}
    </View>
  );
  const ops: Op[] = c.opcoes || [];
  const mudarOp = (i: number, p: Partial<Op>) => set("opcoes", ops.map((x, j) => (j === i ? { ...x, ...p } : x)));
  const campo = (k: string, ph: string) => (
    <TextInput testID={`wa-bot-${k}`} value={String(c[k] ?? "")} onChangeText={(v) => set(k, v)} editable={pode} multiline placeholder={ph} placeholderTextColor={colors.muted} style={[cs.input, { minHeight: 72, textAlignVertical: "top" }]} />
  );
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="wa-bot">
      <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
        <Pressable onPress={() => setAberto(!aberto)} style={{ flex: 1, minHeight: 44, justifyContent: "center" }} testID="wa-bot-abrir" accessibilityRole="button">
          <Text style={cs.nome}>Robô de atendimento {c.ativo ? "· ligado" : "· desligado"}</Text>
          <Text style={cs.p}>Menu de perguntas que filtra o contato e passa para a equipe no CRM. Toque para {aberto ? "fechar" : "montar o menu"}.</Text>
        </Pressable>
        <Switch value={!!c.ativo} disabled={!pode || busy} onValueChange={(v) => salvar({ ...c, ativo: v })} testID="wa-bot-ativo" accessibilityLabel="Ligar o robô de atendimento" />
      </View>
      {c.ativo && !conectado ? <Text testID="wa-bot-desconectado" style={[cs.p, { color: colors.warning, fontWeight: "700" }]}>O robô está ligado, mas só responde com o WhatsApp conectado.</Text> : null}
      {aberto ? (<>
        <Text style={cs.p}>Quando o contato escolhe “passar para a equipe”, o app cadastra a pessoa no CRM (se ainda não é cliente), na área e etapa da opção, cria a tarefa “Responder no WhatsApp” e o robô fica calado enquanto a equipe atende. Pode usar: {(c.variaveis || []).join(" ")}</Text>
        <Text style={cs.label}>Saudação (antes do menu)</Text>
        {campo("saudacao", "Olá, {nome}! ...")}
        <Text style={cs.label}>Opções do menu</Text>
        {ops.map((o, i) => opcao(o, (p) => mudarOp(i, p), () => set("opcoes", ops.filter((_, j) => j !== i)), `wa-bot-op${i}`, false))}
        {pode && ops.length < 9 ? <Pressable onPress={() => set("opcoes", [...ops, { titulo: "", acao: "atendente", resposta: "", area: "", etapa: "", filhos: [] }])} testID="wa-bot-add"
          style={[cs.chip, { minHeight: 44, alignSelf: "flex-start", flexGrow: 0 }]}><Text style={cs.chipT}>+ Opção no menu</Text></Pressable> : null}
        <Text style={cs.label}>Ao passar para a equipe</Text>
        {campo("msg_atendente", "Certo! Já avisei a equipe...")}
        <Text style={cs.label}>Quando não entender a resposta (na 3ª vez passa para a equipe)</Text>
        {campo("msg_invalida", "Não entendi...")}
        <View style={{ flexDirection: "row", gap: spacing.sm }}>
          <View style={{ flex: 1 }}><Text style={cs.label}>Calado após a equipe responder (h)</Text>
            <TextInput testID="wa-bot-pausa" value={String(c.pausa_h)} onChangeText={(v) => set("pausa_h", Number(v.replace(/\D/g, "")) || 1)} keyboardType="number-pad" style={cs.input} editable={pode} /></View>
          <View style={{ flex: 1 }}><Text style={cs.label}>Recomeça o menu após (h)</Text>
            <TextInput testID="wa-bot-reinicio" value={String(c.reinicio_h)} onChangeText={(v) => set("reinicio_h", Number(v.replace(/\D/g, "")) || 1)} keyboardType="number-pad" style={cs.input} editable={pode} /></View>
        </View>
        {pode ? (
          <Pressable onPress={() => salvar()} disabled={busy} testID="wa-bot-salvar" accessibilityRole="button" style={{ minHeight: 48, borderRadius: 10, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" }}>
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>Salvar robô</Text>}
          </Pressable>
        ) : <Text style={cs.p}>Só o proprietário do espaço altera o robô.</Text>}
      </>) : null}
      {msg ? <Text style={cs.p} testID="wa-bot-msg">{msg}</Text> : null}
    </View>
  );
}
