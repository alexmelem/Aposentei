import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Image, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Folha, Opcoes } from "./Folha";
import { cs } from "./estilo";
import { WaAutoResposta } from "./WaAutoResposta";
import { WaRobo } from "./WaRobo";
import { CrmRespostas } from "./CrmRespostas";

const fone = (p: string) => (p.length >= 12 ? `+${p.slice(0, 2)} (${p.slice(2, 4)}) ${p.slice(4, -4)}-${p.slice(-4)}` : p);

/** Conexão do WhatsApp do espaço por QR code (servidor de WhatsApp do Aposentei!, sem cadastro em outro site). */
function Conectar({ st, onMudou, onDesligar }: { st: any; onMudou: () => void; onDesligar: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (st.configurado && !st.conectado) { const t = setInterval(onMudou, 15000); return () => clearInterval(t); } }, [st, onMudou]);
  const conectar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/whatsapp", { method: "PUT", body: JSON.stringify({}) }); onMudou(); }
    catch (e) { setErr(msgErro(e, "Não foi possível gerar o QR code agora. Tente de novo em instantes.")); } finally { setBusy(false); }
  };
  if (!st.pode_configurar) return <Text style={cs.p}>O WhatsApp ainda não foi conectado. Peça ao proprietário do espaço.</Text>;
  if (st.servico_ok === false) return <View style={cs.card} testID="wa-indisponivel"><Text style={cs.nome}>WhatsApp em preparação</Text><Text style={cs.p}>A conexão por WhatsApp ainda está sendo ligada pela equipe do Aposentei!. Enquanto isso, as mensagens abrem no seu WhatsApp com o texto pronto.</Text></View>;
  if (st.configurado && !st.conectado && st.erro) {
    return (
      <View style={cs.card} testID="wa-erro">
        <Text style={cs.nome}>O WhatsApp não respondeu</Text>
        <Text style={cs.p}>O servidor de WhatsApp está fora do ar agora. Tente de novo em instantes ou gere um novo QR code.</Text>
        <PrimaryButton testID="wa-tentar" title="Tentar de novo" variant="outline" onPress={onMudou} />
        <PrimaryButton testID="wa-trocar" title="Gerar novo QR code" variant="outline" onPress={conectar} />
      </View>
    );
  }
  if (st.configurado && !st.conectado) {
    return (
      <View style={[cs.card, { alignItems: "center" }]} testID="wa-qr">
        <Text style={cs.nome}>Leia o QR code com o WhatsApp do espaço</Text>
        <Text style={cs.p}>No celular: WhatsApp &gt; Aparelhos conectados &gt; Conectar um aparelho.</Text>
        {st.qr ? <Image source={{ uri: st.qr }} style={{ width: 260, height: 260 }} accessibilityLabel="QR code do WhatsApp" /> : <ActivityIndicator color={colors.brandPrimary} />}
        {st.codigo ? <Text style={cs.p} testID="wa-codigo">Ou use o código de pareamento: {st.codigo}</Text> : null}
        <PrimaryButton testID="wa-atualizar" title="Já li o código" variant="outline" onPress={onMudou} />
        <Pressable testID="wa-trocar" onPress={onDesligar} style={cs.mover}><Text style={[cs.moverT, { color: colors.error }]}>Cancelar a conexão</Text></Pressable>
      </View>
    );
  }
  return (
    <View style={cs.card} testID="wa-conectar">
      <Text style={cs.nome}>Conectar o WhatsApp do espaço</Text>
      <Text style={cs.p}>Toque em conectar e leia o QR code com o celular do escritório, como no WhatsApp Web. Depois disso, o CRM, o Calendário (lembrete ao cliente na véspera), os pedidos de documentos, as cartas e os relatórios saem direto por este número, e as respostas entram aqui.</Text>
      {err ? <Text style={cs.err}>{err}</Text> : null}
      <PrimaryButton testID="wa-salvar" title="Conectar e gerar QR code" loading={busy} onPress={conectar} />
    </View>
  );
}

/** Formulário de cadastro a partir da conversa, com sugestão da IA (1 crédito). */
function Cadastrar({ phone, nome, onFechar, onFeito }: { phone: string | null; nome: string; onFechar: () => void; onFeito: () => void }) {
  const [m, setM] = useState<any>(null);
  const [f, setF] = useState({ name: "", area: "", etapa: "triagem", resumo: "", client_id: "" });
  const [modo, setModo] = useState("novo");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!phone) return;
    setF({ name: nome, area: "", etapa: "triagem", resumo: "", client_id: "" }); setModo("novo"); setErr(null);
    api<any>("/office/crm/funil").then(setM).catch(() => setM(null));
  }, [phone, nome]);
  const sugerir = async () => {
    setBusy("ia"); setErr(null);
    try { const r = await api<any>(`/office/whatsapp/conversas/${phone}/sugerir`, { method: "POST" }); setF({ ...f, name: f.name || r.nome, area: r.area, etapa: r.etapa, resumo: r.resumo }); }
    catch (e) { setErr(msgErro(e, "A IA não conseguiu ler a conversa agora. O crédito foi devolvido.")); } finally { setBusy(null); }
  };
  const salvar = async () => {
    setBusy("salvar"); setErr(null);
    try {
      await api(`/office/whatsapp/conversas/${phone}/cadastrar`, { method: "POST", body: JSON.stringify(modo === "vincular" ? { client_id: f.client_id, resumo: f.resumo } : { ...f, client_id: null, area: f.area || m?.modelo?.areas?.[0] || "" }) });
      onFeito();
    } catch (e) { setErr(msgErro(e)); } finally { setBusy(null); }
  };
  const T = m?.modelo?.termos;
  return (
    <Folha visivel={!!phone} titulo="Cadastrar pela conversa" sub={phone ? fone(phone) : ""} onFechar={onFechar} testID="wa-cadastro">
      {!m ? <ActivityIndicator color={colors.brandPrimary} /> : <>
        <Opcoes itens={[["novo", `Novo ${T.pessoa.toLowerCase()}`], ["vincular", "Já está cadastrado"]]} valor={modo} onMudar={setModo} prefixo="wa-modo" />
        {modo === "novo" ? <View style={cs.card}>
          <PrimaryButton testID="wa-sugerir" title="Preencher com IA (1 crédito)" variant="outline" loading={busy === "ia"} onPress={sugerir} />
          <Text style={cs.label}>Nome</Text>
          <TextInput testID="wa-cad-nome" style={cs.input} value={f.name} onChangeText={(v) => setF({ ...f, name: v })} placeholder="Nome completo" placeholderTextColor={colors.muted} />
          <Text style={cs.label}>Área</Text>
          <Opcoes itens={m.modelo.areas.map((a: string) => [a, a])} valor={f.area || m.modelo.areas[0]} onMudar={(v) => setF({ ...f, area: v })} prefixo="wa-cad-area" />
          <Text style={cs.label}>Etapa</Text>
          <Opcoes itens={m.etapas.map((e: any) => [e.key, e.label])} valor={f.etapa} onMudar={(v) => setF({ ...f, etapa: v })} prefixo="wa-cad-etapa" />
          <Text style={cs.label}>Resumo (vai para o histórico)</Text>
          <TextInput testID="wa-cad-resumo" style={[cs.input, { minHeight: 100, textAlignVertical: "top", paddingTop: 12 }]} multiline value={f.resumo} onChangeText={(v) => setF({ ...f, resumo: v })} />
        </View> : <View style={cs.card}>
          <Text style={cs.label}>Escolha quem é</Text>
          {m.clientes.length ? <Opcoes itens={m.clientes.slice(0, 40).map((c: any) => [c.client_id, c.name])} valor={f.client_id} onMudar={(v) => setF({ ...f, client_id: v })} prefixo="wa-cad-cli" />
            : <Text style={cs.p}>Ninguém cadastrado ainda.</Text>}
        </View>}
        <Text style={cs.p}>A conversa é salva no histórico, e as próximas mensagens entram sozinhas.</Text>
        {err ? <Text style={cs.err}>{err}</Text> : null}
        <PrimaryButton testID="wa-cad-salvar" title={modo === "novo" ? "Criar cadastro" : "Vincular conversa"} loading={busy === "salvar"}
          disabled={modo === "novo" ? f.name.trim().length < 2 : !f.client_id} onPress={salvar} />
      </>}
    </Folha>
  );
}

/** Caixa de conversas do WhatsApp dentro do CRM (versão web). */
export function CrmWhatsApp({ wide }: { wide: boolean }) {
  const [st, setSt] = useState<any>(null);
  const [lista, setLista] = useState<any[]>([]);
  const [aberta, setAberta] = useState<string | null>(null);
  const [conv, setConv] = useState<any>(null);
  const [texto, setTexto] = useState("");
  const [cad, setCad] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [verForm, setVerForm] = useState(false);
  const loadSt = useCallback(() => api<any>("/office/whatsapp").then((r) => { setSt(r); setErr(null); }).catch((e) => { setErr(msgErro(e, "Não foi possível falar com o WhatsApp agora.")); setSt((s: any) => s || { configurado: false, pode_configurar: false }); }), []);
  const loadLista = useCallback(() => api<any[]>("/office/whatsapp/conversas").then(setLista).catch(() => {}), []);
  const loadConv = useCallback((p: string) => api<any>(`/office/whatsapp/conversas/${p}`).then(setConv).catch((e) => setErr(msgErro(e))), []);
  useEffect(() => { loadSt(); loadLista(); }, [loadSt, loadLista]);
  useEffect(() => {  // atualiza a caixa a cada 10 s enquanto a aba está aberta
    const t = setInterval(() => { loadLista(); if (aberta) loadConv(aberta); }, 10000);
    return () => clearInterval(t);
  }, [aberta, loadLista, loadConv]);
  const abrir = (p: string) => { setAberta(p); setConv(null); loadConv(p); };
  const enviar = async () => {
    const t = texto.trim(); if (!t || !aberta) return;
    setTexto("");
    try { await api(`/office/whatsapp/conversas/${aberta}/enviar`, { method: "POST", body: JSON.stringify({ texto: t }) }); loadConv(aberta); loadLista(); }
    catch (e) { setErr(msgErro(e, "Mensagem não enviada.")); setTexto(t); }
  };
  const desligar = async () => { try { await api("/office/whatsapp", { method: "DELETE" }); setVerForm(true); loadSt(); } catch (e) { setErr(msgErro(e)); } };

  if (!st) return <ActivityIndicator color={colors.brandPrimary} />;
  const conectado = st.configurado && st.conectado;
  const caixa = (
    <View style={{ gap: spacing.xs, ...(wide ? { width: 340 } : {}) }} testID="wa-lista">
      {lista.length ? lista.map((c) => (
        <Pressable key={c.phone} testID={`wa-conversa-${c.phone}`} onPress={() => abrir(c.phone)} style={[cs.card, aberta === c.phone && { borderColor: colors.accent, borderWidth: 2 }]}>
          <View style={cs.row}>
            <MaterialCommunityIcons name="whatsapp" size={22} color="#25D366" />
            <Text style={cs.nome} numberOfLines={1}>{c.nome || fone(c.phone)}</Text>
            {c.nao_lidas ? <View style={[cs.count, cs.countOn]}><Text style={cs.countT}>{c.nao_lidas}</Text></View> : null}
          </View>
          {c.fila ? <Text testID={`wa-fila-${c.phone}`} style={[cs.p, { color: colors.warning, fontWeight: "700" }]}>Aguardando a equipe{c.bot?.caminho?.length ? ` · ${c.bot.caminho.join(" > ")}` : ""}</Text> : null}
          <Text style={cs.p} numberOfLines={1}>{c.ultima}</Text>
          <Text style={cs.p}>{c.cliente_nome ? `Cadastro: ${c.cliente_nome}` : "Sem cadastro"} · {c.ultima_em ? new Date(c.ultima_em).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : ""}</Text>
        </Pressable>
      )) : <View style={cs.vazio}><Text style={cs.p}>{conectado ? "As conversas recebidas aparecem aqui." : "Nenhuma conversa ainda."}</Text></View>}
    </View>
  );
  const chat = aberta ? (
    <View style={[cs.card, { flex: 1, gap: spacing.sm }]} testID="wa-chat">
      <View style={cs.row}>
        {!wide ? <Pressable testID="wa-voltar" onPress={() => setAberta(null)} style={cs.icone} accessibilityLabel="Voltar"><MaterialCommunityIcons name="arrow-left" size={24} color={colors.onSurface} /></Pressable> : null}
        <View style={{ flex: 1 }}>
          <Text style={cs.nome} numberOfLines={1}>{conv?.conversa?.nome || fone(aberta)}</Text>
          <Text style={cs.p}>{fone(aberta)}{conv?.conversa?.cliente_nome ? ` · Cadastro: ${conv.conversa.cliente_nome}` : ""}</Text>
        </View>
        {conv && !conv.conversa.client_id ? <Pressable testID="wa-cadastrar" onPress={() => setCad(true)} style={[cs.row, { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: 8, backgroundColor: colors.accent }]}>
          <MaterialCommunityIcons name="account-plus-outline" size={20} color={colors.onAccent} /><Text style={[cs.moverT, { color: colors.onAccent }]}>Cadastrar</Text>
        </Pressable> : null}
      </View>
      <ScrollView style={{ maxHeight: 460 }} contentContainerStyle={{ gap: spacing.xs }}>
        {!conv ? <ActivityIndicator color={colors.brandPrimary} /> : conv.mensagens.map((m: any) => (
          <View key={m.msg_id} style={{ alignSelf: m.de_mim ? "flex-end" : "flex-start", maxWidth: "85%", padding: spacing.sm, borderRadius: 12,
            backgroundColor: m.de_mim ? colors.brandTertiary : colors.surfaceTertiary }}>
            <Text style={cs.t}>{m.texto}</Text>
            <Text style={[cs.p, { fontSize: 13 }]}>{new Date(m.em).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}</Text>
          </View>
        ))}
      </ScrollView>
      {!conectado ? <Text style={cs.p}>Conecte o WhatsApp para enviar as respostas.</Text> : null}
      {conv?.conversa?.bot?.humano_em ? <View style={[cs.row, { flexWrap: "wrap" }]}>
        <Text style={[cs.p, { flex: 1, minWidth: 180 }]}>O robô está calado nesta conversa enquanto a equipe atende.</Text>
        <Pressable testID="wa-robo-voltar" onPress={async () => { try { await api(`/office/whatsapp/conversas/${aberta}/robo`, { method: "POST" }); loadConv(aberta!); loadLista(); } catch {} }} style={cs.mover}>
          <Text style={cs.moverT}>Devolver ao robô</Text>
        </Pressable>
      </View> : null}
      <CrmRespostas nome={conv?.conversa?.cliente_nome || conv?.conversa?.nome || ""} clientId={conv?.conversa?.client_id} onUsar={setTexto} />
      {/\[(data|valor|link|documento)\]/.test(texto) ? <Text testID="wa-marca-aviso" style={[cs.p, { color: colors.warning, fontWeight: "700" }]}>Complete o que está entre colchetes, como [data] ou [valor], antes de enviar.</Text> : null}
      <View style={cs.row}>
        <TextInput testID="wa-texto" multiline style={[cs.input, { flex: 1 }]} value={texto} onChangeText={setTexto} placeholder="Escreva a resposta" placeholderTextColor={colors.muted} onSubmitEditing={enviar} />
        <Pressable testID="wa-enviar" onPress={enviar} style={[cs.icone, { backgroundColor: colors.brandPrimary }]} accessibilityLabel="Enviar">
          <MaterialCommunityIcons name="send" size={22} color={colors.onBrandPrimary} />
        </Pressable>
      </View>
    </View>
  ) : null;

  return (
    <View style={{ gap: spacing.md }} testID="crm-whatsapp">
      {!conectado ? (lista.length && !verForm && !st.configurado ? (
        <Pressable testID="wa-mostrar-conectar" onPress={() => setVerForm(true)} style={[cs.card, cs.row]}>
          <MaterialCommunityIcons name="whatsapp" size={22} color="#25D366" />
          <Text style={[cs.t, { flex: 1 }]}>{st.pode_configurar ? "WhatsApp desconectado. Toque para conectar e responder." : "WhatsApp desconectado. Peça ao proprietário para conectar."}</Text>
          <MaterialCommunityIcons name="chevron-down" size={22} color={colors.muted} />
        </Pressable>
      ) : <Conectar st={st} onMudou={loadSt} onDesligar={desligar} />) : (
        <View style={[cs.row, { flexWrap: "wrap" }]}>
          <MaterialCommunityIcons name="whatsapp" size={20} color="#25D366" />
          <Text style={[cs.p, { flex: 1, minWidth: 200 }]}>WhatsApp conectado, sem custo extra no app. CRM, Calendário, pedidos de documentos, cartas e relatórios saem por este número; mensagens novas aparecem a cada 10 segundos.</Text>
          {st.pode_configurar ? <Pressable testID="wa-desligar" onPress={desligar} style={cs.mover}><Text style={[cs.moverT, { color: colors.error }]}>Desconectar</Text></Pressable> : null}
        </View>
      )}
      <WaRobo conectado={!!conectado} />
      <WaAutoResposta />
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {wide ? <View style={{ flexDirection: "row", gap: spacing.md, alignItems: "flex-start" }}>{caixa}{chat || <View style={[cs.card, cs.vazio, { flex: 1 }]}><Text style={cs.p}>Escolha uma conversa.</Text></View>}</View>
        : aberta ? chat : caixa}
      <Cadastrar phone={cad ? aberta : null} nome={conv?.conversa?.nome || ""} onFechar={() => setCad(false)} onFeito={() => { setCad(false); if (aberta) loadConv(aberta); loadLista(); }} />
    </View>
  );
}
