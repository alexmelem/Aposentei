import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { tomarAlvo } from "@/src/utils/servicoAlvo";
import { SeletorVista } from "@/src/components/ui/SeletorVista";
import { etapasEstilo as es } from "@/src/components/ui/Etapas";
import { base64 } from "./CertificadoIc";
import { cs } from "./crm/estilo";

export type Erro = { texto: string; erros?: string[] } | null;
export const lerErro = (e: any): Erro => {  // api() joga Error com o detail em JSON na mensagem
  const m = String(e?.message || "");
  try { const d = JSON.parse(m); if (d && typeof d === "object") return { texto: d.texto || "A eMensageria recusou a operação.", erros: d.erros }; } catch { /* texto simples */ }
  return { texto: m || "Falha de conexão. O resultado não foi confirmado." };
};

/** Erros do servidor ficam na tela, como texto, até a pessoa corrigir ou dispensar. */
export function CaixaErro({ erro, onDispensar, testID }: { erro: Erro; onDispensar: () => void; testID: string }) {
  if (!erro) return null;
  return (
    <View style={[es.bloco, { borderColor: colors.error }]} testID={testID} accessibilityLiveRegion="polite">
      <Text style={[es.blocoT, { color: colors.error }]}>{erro.texto}</Text>
      {(erro.erros || []).filter((x) => x !== erro.texto).map((x, i) => <Text key={i} style={es.small}>• {x}</Text>)}
      <Pressable onPress={onDispensar} style={{ minHeight: 44, justifyContent: "center" }} testID={`${testID}-dispensar`}><Text style={[es.small, { fontWeight: "800" }]}>Dispensar</Text></Pressable>
    </View>
  );
}

/** eSocial pela eMensageria: certificados, empresas (transmissores) e eventos, com conferência antes de enviar. */
export function EsocialCard() {
  const [alvo] = useState(() => tomarAlvo("es-"));  // serviço tocado no catálogo
  const [d, setD] = useState<any>(null);
  const [vista, setVista] = useState(alvo === "certificado" ? "certificados" : alvo === "transmissor" ? "empresas" : "eventos");
  const [erro, setErro] = useState<Erro>(null);
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);
  const [cert, setCert] = useState({ nome: "", nrinsc: "", senha: "", b64: "", arq: "" });
  const [tr, setTr] = useState({ nome_empresa: "", nrinsc: "", transmissor_nrinsc: "", certificado: "" });
  const [ev, setEv] = useState({ evento: /^s\d{4}$/.test(alvo) ? alvo : "s2200", nrinsc: "", xml: "" });
  const [previa, setPrevia] = useState<any>(null);
  const load = useCallback(() => { api<any>("/office/esocial/resumo").then(setD).catch((e) => { setD({ certificados: [], transmissores: [], eventos: [] }); setErro(lerErro(e)); }); }, []);
  useEffect(() => { load(); }, [load]);
  const rodar = async (f: () => Promise<string | void>) => { setBusy(true); setOk(""); try { const t = await f(); setErro(null); if (t) setOk(t); load(); } catch (e) { setErro(lerErro(e)); } finally { setBusy(false); } };
  const escolherPfx = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/x-pkcs12", "application/octet-stream", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    if (!/\.(pfx|p12)$/i.test(a.name || "")) { setErro({ texto: "Escolha o arquivo do certificado A1 (.pfx ou .p12)." }); return; }
    setCert({ ...cert, arq: a.name, b64: base64(await (await fetch(a.uri)).arrayBuffer()) });
  };
  const so = (t: string) => t.replace(/\D/g, "");
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.configurado === false) return <View style={cs.card} testID="esocial-card"><Text style={cs.nome}>eSocial (eMensageria)</Text><Text style={cs.p}>A integração ainda não foi configurada pelo administrador do Aposentei!.</Text></View>;
  const btn = (t: string, onPress: () => void, id: string, des = false) => (
    <Pressable testID={id} disabled={busy || des} onPress={onPress} style={[es.principal, (busy || des) && { opacity: 0.5 }]} accessibilityRole="button">
      {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : null}<Text style={es.principalT}>{t}</Text>
    </Pressable>
  );
  const inp = (v: string, on: (t: string) => void, ph: string, id: string, extra: any = {}) => <TextInput testID={id} value={v} onChangeText={on} placeholder={ph} placeholderTextColor={colors.muted} style={cs.input} {...extra} />;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="esocial-card">
      <Text style={cs.nome}>eSocial (eMensageria)</Text>
      <Text style={cs.p}>Ambiente: {d.ambiente === "producao" ? "produção" : "produção restrita (testes)"}. 1 crédito libera 20 eventos. O status dos eventos se atualiza sozinho a cada 10 minutos; se vier crítica, você recebe um aviso no app.</Text>
      <SeletorVista testID="esocial-ver" valor={vista} onEscolher={(v) => { setVista(v); setPrevia(null); }} opcoes={[
        { valor: "eventos", titulo: "Eventos enviados e novo envio", testID: "esocial-ver-eventos" },
        { valor: "certificados", titulo: `Certificados (${d.certificados.length})`, testID: "esocial-ver-certificados" },
        { valor: "empresas", titulo: `Empresas transmissoras (${d.transmissores.length})`, testID: "esocial-ver-empresas" }]} />
      <CaixaErro erro={erro} onDispensar={() => setErro(null)} testID="esocial-erro" />
      {ok ? <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]} testID="esocial-ok">{ok}</Text> : null}
      {vista === "certificados" ? (<>
        {d.certificados.map((c: any) => <Text key={c.id} style={cs.p} testID={`esocial-cert-${c.id}`}>{c.nome} · {c.nrinsc} · {c.status || "—"}{c.mensagem_erro ? ` · ${c.mensagem_erro}` : ""}</Text>)}
        {inp(cert.nome, (t) => setCert({ ...cert, nome: t }), "Nome do certificado", "esocial-cert-nome")}
        {inp(cert.nrinsc, (t) => setCert({ ...cert, nrinsc: so(t) }), "CNPJ ou CPF do titular (só números)", "esocial-cert-doc", { keyboardType: "number-pad" })}
        <Pressable onPress={escolherPfx} style={es.secundario} testID="esocial-cert-arquivo"><Text style={es.secundarioT}>{cert.arq || "Escolher arquivo .pfx"}</Text></Pressable>
        {inp(cert.senha, (t) => setCert({ ...cert, senha: t }), "Senha do certificado", "esocial-cert-senha", { secureTextEntry: true, autoCapitalize: "none" })}
        <Text style={es.small}>O certificado e a senha vão direto, por conexão segura, para a eMensageria. O app não guarda nenhum dos dois.</Text>
        {btn("Cadastrar certificado", () => rodar(async () => { const r = await api<any>("/office/esocial/certificados", { method: "POST", body: JSON.stringify({ nome: cert.nome, nrinsc: cert.nrinsc, certificado: cert.b64, senha: cert.senha }) }); setCert({ nome: "", nrinsc: "", senha: "", b64: "", arq: "" }); if (r.aviso) setErro({ texto: `Cadastro salvo, mas a eMensageria avisou: ${r.aviso}` }); return "Certificado cadastrado."; }), "esocial-cert-salvar", !cert.b64 || !cert.senha || cert.nome.length < 2)}
      </>) : null}
      {vista === "empresas" ? (<>
        {d.transmissores.map((t: any) => <Text key={t.id} style={cs.p} testID={`esocial-trans-${t.id}`}>{t.nome_empresa} · {t.nrinsc}</Text>)}
        {inp(tr.nome_empresa, (t) => setTr({ ...tr, nome_empresa: t }), "Nome da empresa", "esocial-trans-nome")}
        {inp(tr.nrinsc, (t) => setTr({ ...tr, nrinsc: so(t) }), "CNPJ raiz do empregador (8 números) ou CPF", "esocial-trans-doc", { keyboardType: "number-pad" })}
        {inp(tr.transmissor_nrinsc, (t) => setTr({ ...tr, transmissor_nrinsc: so(t) }), "CNPJ ou CPF de quem transmite", "esocial-trans-transmissor", { keyboardType: "number-pad" })}
        <Text style={cs.label}>Certificado</Text>
        {d.certificados.length ? d.certificados.map((c: any) => (
          <Pressable key={c.id} onPress={() => setTr({ ...tr, certificado: String(c.id) })} style={[cs.chip, tr.certificado === String(c.id) && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]} testID={`esocial-trans-cert-${c.id}`}><Text style={cs.chipT}>{c.nome}</Text></Pressable>
        )) : <Text style={es.small}>Cadastre um certificado primeiro.</Text>}
        {btn("Cadastrar empresa", () => rodar(async () => { await api("/office/esocial/transmissores", { method: "POST", body: JSON.stringify(tr) }); setTr({ nome_empresa: "", nrinsc: "", transmissor_nrinsc: "", certificado: "" }); return "Empresa cadastrada."; }), "esocial-trans-salvar", !tr.certificado || tr.nome_empresa.length < 2)}
      </>) : null}
      {vista === "eventos" ? (<>
        {d.eventos.map((x: any) => (
          <View key={x.em_id} style={es.bloco} testID={`esocial-ev-${x.em_id}`}>
            <Text style={es.blocoT}>{x.evento} · {x.nrinsc} · {x.status || (x.pendente ? "na fila" : "enviado")}</Text>
            {x.recibo ? <Text style={es.small}>Recibo: {x.recibo}</Text> : null}
            {x.mensagens?.length ? <Text style={[es.small, { color: colors.error, fontWeight: "800" }]} testID={`esocial-ev-critica-${x.em_id}`}>Crítica do eSocial: corrija e envie de novo</Text> : null}
            {(x.mensagens || []).map((m: string, i: number) => <Text key={i} style={[es.small, { color: colors.error }]}>• {m}</Text>)}
            <Pressable onPress={() => rodar(async () => { await api(`/office/esocial/eventos/${x.em_id}`); })} style={{ minHeight: 44, justifyContent: "center" }} testID={`esocial-ev-atualizar-${x.em_id}`}><Text style={[es.small, { fontWeight: "800", color: colors.brandPrimary }]}>Atualizar status</Text></Pressable>
          </View>
        ))}
        <Text style={cs.label}>Novo envio</Text>
        {inp(ev.evento, (t) => { setEv({ ...ev, evento: t.toLowerCase() }); setPrevia(null); }, "Evento (ex.: s2200)", "esocial-ev-tipo", { autoCapitalize: "none" })}
        {inp(ev.nrinsc, (t) => { setEv({ ...ev, nrinsc: so(t) }); setPrevia(null); }, "CNPJ raiz ou CPF", "esocial-ev-doc", { keyboardType: "number-pad" })}
        <TextInput testID="esocial-ev-xml" value={ev.xml} onChangeText={(t) => { setEv({ ...ev, xml: t }); setPrevia(null); }} placeholder="Cole aqui o XML do evento" placeholderTextColor={colors.muted} multiline style={[cs.input, { minHeight: 120, textAlignVertical: "top" }]} />
        {previa ? <View style={es.bloco} testID="esocial-conferencia"><Text style={es.blocoT}>Conferência</Text><Text style={es.small}>{previa.evento} · empregador {previa.nrinsc} · {previa.ambiente === "producao" ? "produção" : "produção restrita"} · {previa.creditos}</Text></View> : null}
        {btn(previa ? "Confirmar envio" : "Conferir antes de enviar", () => rodar(async () => {
          const body = JSON.stringify({ evento: ev.evento, nrinsc: ev.nrinsc, tpinsc: ev.nrinsc.length === 11 ? 2 : 1, evento_xml: ev.xml, confirmar: !!previa });
          const r = await api<any>("/office/esocial/eventos", { method: "POST", body });
          if (r.previa) { setPrevia(r); return; }
          setPrevia(null); setEv({ ...ev, xml: "" }); return "Evento enviado. O envio aceito pela API não garante aceitação pelo eSocial: acompanhe o status.";
        }), "esocial-ev-enviar", !ev.xml.trim() || !/^s\d{4}$/.test(ev.evento) || ev.nrinsc.length < 8)}
      </>) : null}
    </View>
  );
}
