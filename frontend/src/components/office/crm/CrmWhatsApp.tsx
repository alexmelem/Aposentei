import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Image, Pressable, ScrollView, Switch, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Folha, Opcoes } from "./Folha";
import { cs } from "./estilo";
import { CrmRespostas } from "./CrmRespostas";

const fone = (p: string) => (p.length >= 12 ? `+${p.slice(0, 2)} (${p.slice(2, 4)}) ${p.slice(4, -4)}-${p.slice(-4)}` : p);

/** Conexão do WhatsApp do espaço por QR code (Z-API). */
function Conectar({ st, onMudou, onDesligar }: { st: any; onMudou: () => void; onDesligar: () => void }) {
  const [f, setF] = useState({ instance_id: "", instance_token: "", client_token: "" });
  const [modo, setModo] = useState<"escolher" | "zapi">("escolher");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (st.configurado && !st.conectado) { const t = setInterval(onMudou, 20000); return () => clearInterval(t); } }, [st, onMudou]);
  const salvar = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/whatsapp", { method: "PUT", body: JSON.stringify(f) }); onMudou(); }
    catch (e) { setErr(msgErro(e, "Não foi possível conectar. Confira os dados da Z-API.")); } finally { setBusy(false); }
  };
  const evolution = async () => {
    setBusy(true); setErr(null);
    try { await api("/office/whatsapp/evolution", { method: "POST" }); onMudou(); }
    catch (e) { setErr(msgErro(e, "Não foi possível preparar a conexão agora.")); } finally { setBusy(false); }
  };
  if (!st.pode_configurar) return <Text style={cs.p}>{st.sem_credito ? "A conexão do WhatsApp venceu. Peça ao proprietário para renovar." : "O WhatsApp ainda não foi conectado. Peça ao proprietário do espaço."}</Text>;
  if (st.sem_credito) {
    return (
      <View style={cs.card} testID="wa-sem-credito">
        <Text style={cs.nome}>A conexão do WhatsApp venceu</Text>
        <Text style={cs.p}>A conexão pelo app custa {st.evo_custo} créditos por mês. As conversas ficam guardadas; renove para voltar a receber e responder.</Text>
        {err ? <Text style={cs.err}>{err}</Text> : null}
        <PrimaryButton testID="wa-evo-renovar-agora" title={`Renovar por ${st.evo_custo} créditos`} loading={busy} onPress={evolution} />
        <PrimaryButton testID="wa-trocar" title="Usar minha conta Z-API" variant="outline" onPress={onDesligar} />
      </View>
    );
  }
  if (st.configurado && !st.conectado && st.erro) {
    return (
      <View style={cs.card} testID="wa-erro">
        <Text style={cs.nome}>{st.provedor === "evolution" ? "A conexão não respondeu" : "A Z-API não respondeu"}</Text>
        <Text style={cs.p}>{st.provedor === "evolution" ? "O servidor de conexão não respondeu agora. Tente de novo em instantes." : "Confira se a instância está ativa no site da Z-API. Você pode tentar de novo ou trocar os dados."}</Text>
        <PrimaryButton testID="wa-tentar" title="Tentar de novo" variant="outline" onPress={onMudou} />
        <PrimaryButton testID="wa-trocar" title={st.provedor === "evolution" ? "Desconectar" : "Trocar dados"} variant="outline" onPress={onDesligar} />
      </View>
    );
  }
  if (st.configurado && !st.conectado) {
    return (
      <View style={[cs.card, { alignItems: "center" }]} testID="wa-qr">
        <Text style={cs.nome}>Leia o QR code com o WhatsApp do espaço</Text>
        <Text style={cs.p}>No celular: WhatsApp &gt; Aparelhos conectados &gt; Conectar um aparelho.</Text>
        {st.qr ? <Image source={{ uri: st.qr }} style={{ width: 260, height: 260 }} accessibilityLabel="QR code do WhatsApp" /> : <ActivityIndicator color={colors.brandPrimary} />}
        <PrimaryButton testID="wa-atualizar" title="Já li o código" variant="outline" onPress={onMudou} />
        <Pressable testID="wa-trocar" onPress={onDesligar} style={cs.mover}><Text style={[cs.moverT, { color: colors.error }]}>{st.provedor === "evolution" ? "Cancelar conexão" : "Trocar dados da Z-API"}</Text></Pressable>
      </View>
    );
  }
  if (!st.configurado && modo === "escolher") {
    return (
      <View style={{ gap: spacing.sm }} testID="wa-escolher">
        <View style={cs.card}>
          <View style={cs.row}>
            <MaterialCommunityIcons name="qrcode-scan" size={26} color={colors.warning} />
            <Text style={cs.nome}>Conectar pelo app</Text>
          </View>
          <Text style={cs.p}>Sem cadastro em outro site: o app prepara a conexão e você só lê o QR code com o WhatsApp do espaço.</Text>
          <Text style={cs.p}>Custo: <Text style={cs.b}>{st.evo_custo} créditos por mês</Text>, além do CRM.</Text>
          {st.evolution_disponivel ? <PrimaryButton testID="wa-evo-conectar" title={`Conectar por ${st.evo_custo} créditos/mês`} loading={busy} onPress={evolution} />
            : <Text style={[cs.p, { fontWeight: "700" }]} testID="wa-evo-indisponivel">Em preparação. Por enquanto, use a sua conta Z-API.</Text>}
        </View>
        <Pressable testID="wa-escolher-zapi" onPress={() => setModo("zapi")} style={[cs.card, cs.row]} accessibilityRole="button">
          <MaterialCommunityIcons name="key-outline" size={24} color={colors.onSurface} />
          <View style={{ flex: 1 }}>
            <Text style={cs.nome}>Usar minha conta Z-API</Text>
            <Text style={cs.p}>Sem custo extra no app. A conta é paga direto na Z-API.</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
        </Pressable>
        {err ? <Text style={cs.err}>{err}</Text> : null}
      </View>
    );
  }
  return (
    <View style={cs.card} testID="wa-conectar">
      {!st.configurado ? <Pressable testID="wa-voltar-escolha" onPress={() => setModo("escolher")} style={[cs.mover, { marginLeft: 0 }]}>
        <MaterialCommunityIcons name="arrow-left" size={20} color={colors.onSurface} /><Text style={cs.moverT}>Outras formas de conectar</Text>
      </Pressable> : null}
      <Text style={cs.nome}>Conectar o WhatsApp do espaço</Text>
      <Text style={cs.p}>Crie uma instância na Z-API (z-api.io) com o número do espaço e copie os dados abaixo. Depois é só ler o QR code, como no WhatsApp Web.</Text>
      <Text style={cs.label}>ID da instância</Text>
      <TextInput testID="wa-instance-id" style={cs.input} value={f.instance_id} onChangeText={(v) => setF({ ...f, instance_id: v.trim() })} autoCapitalize="none" />
      <Text style={cs.label}>Token da instância</Text>
      <TextInput testID="wa-instance-token" style={cs.input} value={f.instance_token} onChangeText={(v) => setF({ ...f, instance_token: v.trim() })} autoCapitalize="none" secureTextEntry />
      <Text style={cs.label}>Token de segurança da conta (se ativado)</Text>
      <TextInput testID="wa-client-token" style={cs.input} value={f.client_token} onChangeText={(v) => setF({ ...f, client_token: v.trim() })} autoCapitalize="none" secureTextEntry />
      {err ? <Text style={cs.err}>{err}</Text> : null}
      <PrimaryButton testID="wa-salvar" title="Conectar" loading={busy} disabled={f.instance_id.length < 8 || f.instance_token.length < 8} onPress={salvar} />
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
      <CrmRespostas nome={conv?.conversa?.cliente_nome || conv?.conversa?.nome || ""} onUsar={setTexto} />
      <View style={cs.row}>
        <TextInput testID="wa-texto" multiline style={[cs.input, { flex: 1 }]} value={texto} onChangeText={setTexto} placeholder="Escreva a resposta" placeholderTextColor={colors.muted} onSubmitEditing={enviar} />
        <Pressable testID="wa-enviar" onPress={enviar} style={[cs.icone, { backgroundColor: colors.brandPrimary }]} accessibilityLabel="Enviar">
          <MaterialCommunityIcons name="send" size={22} color={colors.onBrandPrimary} />
        </Pressable>
      </View>
    </View>
  ) : null;

  return (
    <View style={{ gap: spacing.sm }} testID="crm-whatsapp">
      {!conectado ? (lista.length && !verForm && !st.configurado ? (
        <Pressable testID="wa-mostrar-conectar" onPress={() => setVerForm(true)} style={[cs.card, cs.row]}>
          <MaterialCommunityIcons name="whatsapp" size={22} color="#25D366" />
          <Text style={[cs.t, { flex: 1 }]}>{st.pode_configurar ? "WhatsApp desconectado. Toque para conectar e responder." : "WhatsApp desconectado. Peça ao proprietário para conectar."}</Text>
          <MaterialCommunityIcons name="chevron-down" size={22} color={colors.muted} />
        </Pressable>
      ) : <Conectar st={st} onMudou={loadSt} onDesligar={desligar} />) : (
        <View style={[cs.row, { flexWrap: "wrap" }]}>
          <MaterialCommunityIcons name="whatsapp" size={20} color="#25D366" />
          <Text style={[cs.p, { flex: 1, minWidth: 200 }]}>WhatsApp conectado{st.provedor === "evolution" && st.evo_ate ? ` pelo app até ${new Date(st.evo_ate).toLocaleDateString("pt-BR")} (${st.evo_custo} créditos/mês)` : ""}. Mensagens novas aparecem a cada 10 segundos.</Text>
          {st.provedor === "evolution" && st.pode_configurar && st.evo_custo ? <View style={cs.row}>
            <Text style={cs.p}>Renovar sozinho</Text>
            <Switch testID="wa-evo-renovar" value={st.evo_renovar !== false} trackColor={{ true: colors.brandPrimary, false: colors.border }}
              onValueChange={(v) => api("/office/whatsapp/evolution/renovacao", { method: "POST", body: JSON.stringify({ renovar: v }) }).then(loadSt).catch(() => {})} />
          </View> : null}
          {st.pode_configurar ? <Pressable testID="wa-desligar" onPress={desligar} style={cs.mover}><Text style={[cs.moverT, { color: colors.error }]}>Desconectar</Text></Pressable> : null}
        </View>
      )}
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {wide ? <View style={{ flexDirection: "row", gap: spacing.md, alignItems: "flex-start" }}>{caixa}{chat || <View style={[cs.card, cs.vazio, { flex: 1 }]}><Text style={cs.p}>Escolha uma conversa.</Text></View>}</View>
        : aberta ? chat : caixa}
      <Cadastrar phone={cad ? aberta : null} nome={conv?.conversa?.nome || ""} onFechar={() => setCad(false)} onFeito={() => { setCad(false); if (aberta) loadConv(aberta); loadLista(); }} />
    </View>
  );
}
