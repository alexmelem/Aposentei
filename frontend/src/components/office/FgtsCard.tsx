import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { tomarAlvo } from "@/src/utils/servicoAlvo";
import { SeletorVista } from "@/src/components/ui/SeletorVista";
import { etapasEstilo as es } from "@/src/components/ui/Etapas";
import { CaixaErro, lerErro, type Erro } from "./EsocialCard";
import { cs } from "./crm/estilo";
import * as DocumentPicker from "expo-document-picker";
import { base64 } from "./CertificadoIc";

const TIPOS: Record<string, string> = { crf: "Certidão de regularidade (CRF)", guia_rapida: "Guia rápida do FGTS", guias: "Guias emitidas do FGTS" };
const brl = (v: any) => (v === null || v === undefined || v === "" ? "—" : String(v));

/** FGTS pela Infosimples: CRF da Caixa e guias do FGTS Digital, com conferência antes de consultar (cada consulta concluída usa crédito fiscal). */
export function FgtsCard() {
  const [d, setD] = useState<any>(null);
  const [tipo, setTipo] = useState(() => tomarAlvo("info-") || "crf");
  const [f, setF] = useState({ cnpj: "", periodo: "", login_cpf: "", login_senha: "" });
  const [previa, setPrevia] = useState<any>(null);
  const [erro, setErro] = useState<Erro>(null);
  const [busy, setBusy] = useState(false);
  const [clientes, setClientes] = useState<any[]>([]);
  const [cli, setCli] = useState("");
  const [acesso, setAcesso] = useState<"cert" | "gov">("cert");
  const [cert, setCert] = useState<{ nome: string; b64: string } | null>(null);
  const [certSenha, setCertSenha] = useState("");
  const escolherCert = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/x-pkcs12", "application/octet-stream", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    if (!/\.(pfx|p12)$/i.test(a.name || "")) { setErro({ texto: "Escolha o certificado A1 (.pfx ou .p12)." }); return; }
    setCert({ nome: a.name, b64: base64(await (await fetch(a.uri)).arrayBuffer()) }); setPrevia(null);
  };
  useEffect(() => { api<any[]>("/office/clients").then((r) => setClientes(r || [])).catch(() => setClientes([])); }, []);
  const load = useCallback(() => { api<any>("/office/fgts/consultas").then(setD).catch((e) => { setD({ consultas: [] }); setErro(lerErro(e)); }); }, []);
  useEffect(() => { load(); }, [load]);
  const so = (t: string) => t.replace(/\D/g, "");
  const muda = (p: Partial<typeof f>) => { setF({ ...f, ...p }); setPrevia(null); };
  const abrir = async (cid: string, i: number) => {
    try {
      const r = await api<any>(`/office/fgts/consultas/${cid}/doc/${i}`);
      const url = `${API_URL}${r.url}`;
      if (Platform.OS === "web") (globalThis as any).location.assign(url); else await Linking.openURL(url);  // sem janela nova: o Safari não bloqueia
    } catch (e) { setErro(lerErro(e)); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const valido = tipo === "crf" ? f.cnpj.length === 11 || f.cnpj.length === 14
    : (acesso === "cert" ? !!cert && !!certSenha : f.login_cpf.length === 11 && !!f.login_senha) && (!f.periodo || /^\d{4}(0[1-9]|1[0-2])$/.test(f.periodo));
  const consultar = async () => {
    setBusy(true);
    try {
      const body: any = { tipo, confirmar: !!previa, cnpj: f.cnpj || null, client_id: cli || null };
      if (tipo !== "crf") Object.assign(body, { periodo: f.periodo || null },
        acesso === "cert" ? { cert_b64: cert?.b64, cert_senha: certSenha } : { login_cpf: f.login_cpf, login_senha: f.login_senha });
      const r = await api<any>("/office/fgts/consultas", { method: "POST", body: JSON.stringify(body) });
      setErro(null);
      if (r.previa) { setPrevia(r); return; }
      setPrevia(null); setF({ ...f, login_senha: "" }); setCertSenha(""); load();
    } catch (e) { setErro(lerErro(e)); setPrevia(null); } finally { setBusy(false); }
  };
  const inp = (v: string, on: (t: string) => void, ph: string, id: string, extra: any = {}) => <TextInput testID={id} value={v} onChangeText={on} placeholder={ph} placeholderTextColor={colors.muted} style={cs.input} {...extra} />;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="fgts-card">
      <Text style={cs.nome}>FGTS e certidão da Caixa</Text>
      <Text style={cs.p}>Cada consulta concluída usa crédito fiscal (1 crédito libera 20 consultas). Se a Caixa não responder, nada é cobrado.</Text>
      {d.configurado === false ? <Text style={[cs.p, { color: colors.warning }]} testID="fgts-nao-configurado">A consulta ainda não foi ativada pela equipe do Aposentei!.</Text> : null}
      <SeletorVista testID="fgts-tipo" valor={tipo} onEscolher={(v) => { setTipo(v); setPrevia(null); }} opcoes={Object.entries(TIPOS).map(([valor, titulo]) => ({ valor, titulo, testID: `fgts-tipo-${valor}` }))} />
      {inp(f.cnpj, (t) => muda({ cnpj: so(t).slice(0, 14) }), tipo === "crf" ? "CNPJ ou CPF do empregador" : "CNPJ representado (opcional)", "fgts-cnpj", { keyboardType: "number-pad" })}
      {tipo !== "crf" ? (<>
        {inp(f.periodo, (t) => muda({ periodo: so(t).slice(0, 6) }), "Período AAAAMM (opcional)", "fgts-periodo", { keyboardType: "number-pad" })}
        <SeletorVista testID="fgts-acesso" valor={acesso} onEscolher={(v) => { setAcesso(v as any); setPrevia(null); }}
          opcoes={[{ valor: "cert", titulo: "Certificado digital A1", testID: "fgts-acesso-cert" }, { valor: "gov", titulo: "Login gov.br", testID: "fgts-acesso-gov" }]} />
        {acesso === "cert" ? (<>
          <Pressable onPress={escolherCert} testID="fgts-cert-escolher" style={[cs.chip, { minHeight: 44, justifyContent: "center" }]} accessibilityRole="button">
            <Text style={cs.chipT}>{cert ? `Certificado: ${cert.nome}` : "Escolher o certificado (.pfx)"}</Text>
          </Pressable>
          {inp(certSenha, (t) => { setCertSenha(t); setPrevia(null); }, "Senha do certificado", "fgts-cert-senha", { secureTextEntry: true, autoCapitalize: "none" })}
        </>) : (<>
          {inp(f.login_cpf, (t) => muda({ login_cpf: so(t).slice(0, 11) }), "CPF do gov.br", "fgts-login-cpf", { keyboardType: "number-pad" })}
          {inp(f.login_senha, (t) => muda({ login_senha: t }), "Senha do gov.br", "fgts-login-senha", { secureTextEntry: true, autoCapitalize: "none" })}
        </>)}
        <Text style={es.small}>O certificado e as senhas vão só nesta consulta, por conexão segura e cifrados, e não ficam guardados no app.</Text>
      </>) : null}
      {clientes.length ? (<>
        <Text style={cs.label}>Guardar na pasta do cliente (opcional)</Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
          {clientes.slice(0, 30).map((c) => (
            <Pressable key={c.client_id} onPress={() => { setCli(cli === c.client_id ? "" : c.client_id); setPrevia(null); }} testID={`fgts-cli-${c.client_id}`}
              style={[cs.chip, cli === c.client_id && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]} accessibilityState={{ selected: cli === c.client_id }}>
              <Text style={cs.chipT}>{c.name}</Text>
            </Pressable>
          ))}
        </View>
        {cli ? <Text style={es.small}>A guia ou a certidão em PDF vai sozinha para a pasta desse cliente, no mês da consulta.</Text> : null}
      </>) : null}
      <CaixaErro erro={erro} onDispensar={() => setErro(null)} testID="fgts-erro" />
      {previa ? <View style={es.bloco} testID="fgts-conferencia"><Text style={es.blocoT}>Conferência</Text><Text style={es.small}>{TIPOS[tipo]} · {f.cnpj || "sem CNPJ representado"}{f.periodo ? ` · período ${f.periodo}` : ""}{cli ? ` · pasta de ${clientes.find((c) => c.client_id === cli)?.name || "cliente"}` : ""} · {previa.creditos}</Text></View> : null}
      <Pressable testID="fgts-consultar" disabled={busy || !valido} onPress={consultar} style={[es.principal, (busy || !valido) && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : null}<Text style={es.principalT}>{busy && previa ? "Consultando a Caixa (pode levar alguns minutos)" : previa ? "Confirmar consulta" : "Conferir antes de consultar"}</Text>
      </Pressable>
      {d.consultas?.length ? <Text style={cs.label}>Consultas deste espaço</Text> : null}
      {(d.consultas || []).map((c: any) => {
        const r = c.resultado || {};
        return (
          <View key={c.cid} style={es.bloco} testID={`fgts-res-${c.cid}`}>
            <Text style={es.blocoT}>{TIPOS[c.tipo]} · {c.alvo || "—"}{c.periodo ? ` · ${c.periodo}` : ""}</Text>
            {c.tipo === "crf" ? <Text style={es.small}>Situação: {brl(r.situacao)} · {r.razao_social || r.nome || ""}{r.validade_fim_data ? ` · válida até ${r.validade_fim_data}` : ""}{r.crf ? ` · CRF ${r.crf}` : ""}</Text> : null}
            {c.tipo === "crf" && r.validade_fim_data ? <Text style={es.small}>Você recebe um aviso no app 10 dias antes de vencer e outro quando vencer.</Text> : null}
            {c.tipo === "guia_rapida" ? <Text style={es.small}>Competência {brl(r.competencia)} · vence {brl(r.data_vencimento)} · {brl(r.quantidade_trabalhadores)} trabalhador(es) · total {brl(r.valor_total)}</Text> : null}
            {c.tipo === "guias" ? (r.guias || []).map((g: any, i: number) => <Text key={i} style={es.small}>• {g.numero || "guia"} · {g.situacao || ""} · vence {brl(g.data_vencimento)} · {brl(g.valor_total)}</Text>) : null}
            {c.cliente ? <Text style={[es.small, { color: c.na_pasta ? colors.success : colors.warning }]} testID={`fgts-pasta-${c.cid}`}>{c.na_pasta ? `Guardado na pasta de ${c.cliente}` : `Sem PDF para guardar na pasta de ${c.cliente}`}</Text> : null}
            {r.parcial ? <Text style={[es.small, { color: colors.warning }]}>A Caixa devolveu resultado parcial: confira no documento.</Text> : null}
            {Array.from({ length: c.n_docs || 0 }).map((_, i) => (
              <Pressable key={i} onPress={() => abrir(c.cid, i)} style={{ minHeight: 44, justifyContent: "center" }} testID={`fgts-doc-${c.cid}-${i}`}><Text style={[es.small, { fontWeight: "800", color: colors.brandPrimary }]}>Abrir documento {i + 1}</Text></Pressable>
            ))}
          </View>
        );
      })}
    </View>
  );
}
