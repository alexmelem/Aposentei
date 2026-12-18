import { useCallback, useEffect, useState } from "react";
import { Linking, Platform, Pressable, Share, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs } from "./estilo";
import { OpcaoCartoes, PassoTitulo } from "@/src/components/ui/Etapas";

type Op = { kind: string; rotulo: string; passos: string[]; arquivo: boolean; editado: boolean; proprio: boolean };

/** Pedir documentos ao cliente: a lista segue o perfil do espaço; cada item tem um modelo (passo a passo) que o espaço pode editar ou criar. */
export function PedidoDocs({ clientId }: { clientId: string }) {
  const [ops, setOps] = useState<Op[]>([]);
  const [sel, setSel] = useState<string[]>([]);
  const [proc, setProc] = useState("");
  const [conf, setConf] = useState(false);
  const [edit, setEdit] = useState<{ kind: string; rotulo: string; passos: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [wa, setWa] = useState<string | null>(null);
  const [waOk, setWaOk] = useState(false);  // saiu direto pelo WhatsApp conectado do escritório
  const [pedidos, setPedidos] = useState<any[]>([]);
  const loadOps = useCallback(() => api<any>("/office/pedido-docs/modelos").then((r) => setOps(r.opcoes || [])).catch(() => {}), []);
  const load = useCallback(() => api<any>(`/office/clients/${clientId}/pedidos`).then((r) => setPedidos(r.pedidos || [])).catch(() => {}), [clientId]);
  useEffect(() => { loadOps(); load(); }, [loadOps, load]);
  const marcar = (k: string) => setSel((x) => (x.includes(k) ? x.filter((y) => y !== k) : [...x, k]));
  const precisaProc = sel.includes("procuracao_ecac");
  const enviar = async () => {
    setBusy(true); setMsg(null); setWa(null);
    try {
      const r = await api<any>(`/office/clients/${clientId}/pedido-docs`, { method: "POST", body: JSON.stringify({ kinds: sel, email: true, procurador: proc || null }) });
      setConf(false); setSel([]); setWa(r.whatsapp_enviado ? null : r.whatsapp); setWaOk(!!r.whatsapp_enviado);
      setMsg({ ok: true, t: r.email_enviado ? `E-mail enviado para ${r.email}. Agora mande pelo WhatsApp também.` : r.email ? "O e-mail não saiu. Mande pelo WhatsApp." : "O cliente não tem e-mail na ficha. Mande pelo WhatsApp." });
      if (Platform.OS !== "web") await Share.share({ message: r.mensagem }).catch(() => {});
      load();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const salvarModelo = async () => {
    if (!edit) return;
    setBusy(true); setMsg(null);
    try {
      await api(`/office/pedido-docs/modelos/${edit.kind}`, { method: "PUT", body: JSON.stringify({ rotulo: edit.rotulo, passos: edit.passos.split("\n").filter((x) => x.trim()) }) });
      setEdit(null); setMsg({ ok: true, t: "Modelo salvo. Os próximos pedidos já usam este texto." }); loadOps();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const padrao = async (kind: string) => {
    setBusy(true);
    try { await api(`/office/pedido-docs/modelos/${kind}`, { method: "DELETE" }); setEdit(null); loadOps(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  if (edit) return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="pedido-modelo">
      <Text style={cs.nome}>{edit.kind === "novo" ? "Novo modelo de pedido" : "Editar modelo"}</Text>
      <Text style={cs.label}>Nome do documento</Text>
      <TextInput testID="pedido-modelo-rotulo" value={edit.rotulo} onChangeText={(t) => setEdit({ ...edit, rotulo: t })} style={cs.input} />
      <Text style={cs.label}>Passo a passo (um passo por linha)</Text>
      <TextInput testID="pedido-modelo-passos" value={edit.passos} onChangeText={(t) => setEdit({ ...edit, passos: t })} multiline style={[cs.input, { minHeight: 140, textAlignVertical: "top" }]} />
      <BotaoAcao testID="pedido-modelo-salvar" icon="content-save-outline" title="Salvar modelo" loading={busy} disabled={edit.rotulo.trim().length < 2 || !edit.passos.trim()} onPress={salvarModelo} />
      {ops.find((o) => o.kind === edit.kind)?.editado ? (
        <Pressable testID="pedido-modelo-padrao" onPress={() => padrao(edit.kind)} style={{ minHeight: 48, alignItems: "center", justifyContent: "center" }}>
          <Text style={[cs.label, { color: colors.brandPrimary }]}>{ops.find((o) => o.kind === edit.kind)?.proprio ? "Retirar este modelo" : "Voltar ao texto padrão"}</Text>
        </Pressable>
      ) : null}
      <Pressable testID="pedido-modelo-cancelar" onPress={() => setEdit(null)} style={{ minHeight: 48, alignItems: "center", justifyContent: "center" }}><Text style={cs.label}>Cancelar</Text></Pressable>
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
    </View>
  );
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="pedido-docs">
      <Text style={cs.nome}>Pedir documentos ao cliente</Text>
      <Text style={cs.p}>Sugestão: marque o que falta. O cliente recebe o passo a passo por e-mail e WhatsApp e envia por um link. Os arquivos entram na ficha dele.</Text>
      {!conf ? (<>
        <PassoTitulo n={1}>O que pedir</PassoTitulo>
        <OpcaoCartoes multipla testID="pedido-op" marcado={(k) => sel.includes(k)} onEscolher={marcar}
          opcoes={ops.map((o) => ({ valor: o.kind, titulo: o.rotulo, sub: o.editado ? "Modelo seu" : o.arquivo ? "Envia foto ou PDF" : "O cliente faz e marca como feito" }))}
          direita={(k) => {
            const o = ops.find((x) => x.kind === k)!;
            return (
              <Pressable testID={`pedido-editar-${o.kind}`} onPress={() => setEdit({ kind: o.kind, rotulo: o.rotulo, passos: o.passos.join("\n") })} accessibilityRole="button" accessibilityLabel={`Editar modelo: ${o.rotulo}`}
                style={{ minWidth: 52, minHeight: 52, alignItems: "center", justifyContent: "center" }}>
                <MaterialCommunityIcons name="pencil-outline" size={24} color={colors.brandPrimary} />
              </Pressable>
            );
          }} />
        <Pressable testID="pedido-novo-modelo" onPress={() => setEdit({ kind: "novo", rotulo: "", passos: "" })} style={[cs.row, { minHeight: 48 }]} accessibilityRole="button">
          <MaterialCommunityIcons name="plus-circle-outline" size={24} color={colors.brandPrimary} />
          <Text style={[cs.label, { color: colors.brandPrimary }]}>Criar modelo de documento</Text>
        </Pressable>
        {precisaProc ? <PassoTitulo n={2}>Quem recebe a procuração</PassoTitulo> : null}
        {precisaProc ? <TextInput testID="pedido-procurador" value={proc} onChangeText={setProc} keyboardType="number-pad" placeholder="CPF ou CNPJ de quem recebe a procuração" placeholderTextColor={colors.muted} style={cs.input} /> : null}
        <BotaoAcao testID="pedido-continuar" icon="send-outline" title="Pedir ao cliente" disabled={!sel.length || (precisaProc && ![11, 14].includes(proc.replace(/\D/g, "").length))} onPress={() => setConf(true)} />
      </>) : (
        <View style={{ gap: spacing.xs }} testID="pedido-conferencia">
          <Text style={cs.label}>Conferência do pedido</Text>
          {sel.map((k) => <Text key={k} style={cs.p}>• {ops.find((o) => o.kind === k)?.rotulo}</Text>)}
          {precisaProc ? <Text style={cs.p}>Procuração para: {proc}</Text> : null}
          <Text style={cs.p}>Vai por e-mail (se houver na ficha) e com mensagem pronta para o WhatsApp. O link vale 30 dias.</Text>
          <BotaoAcao testID="pedido-confirmar" icon="check-circle" title="Confirmar e enviar" loading={busy} onPress={enviar} />
          <Pressable testID="pedido-voltar" onPress={() => setConf(false)} style={{ minHeight: 48, alignItems: "center", justifyContent: "center" }}><Text style={[cs.label, { color: colors.brandPrimary }]}>Voltar e corrigir</Text></Pressable>
        </View>
      )}
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
      {waOk ? <Text style={[cs.p, { color: colors.success, fontWeight: "800" }]} testID="pedido-wa-enviado">Enviado pelo WhatsApp do escritório.</Text> : null}
      {wa ? <BotaoAcao testID="pedido-whatsapp" icon="whatsapp" title="Abrir o WhatsApp" onPress={() => Linking.openURL(wa)} /> : null}
      {pedidos.length ? <PassoTitulo>Pedidos enviados</PassoTitulo> : null}
      {pedidos.slice(0, 3).map((p) => (
        <View key={p.pedido_id} style={{ gap: 2 }} testID={`pedido-${p.pedido_id}`}>
          <Text style={cs.label}>Pedido de {String(p.em).slice(8, 10)}/{String(p.em).slice(5, 7)}</Text>
          {p.itens.map((i: any) => <Text key={i.kind} style={[cs.p, i.feito && { color: colors.success }]}>{i.feito ? "✓" : "•"} {i.rotulo}{i.feito ? " — recebido" : " — aguardando"}</Text>)}
        </View>
      ))}
    </View>
  );
}
