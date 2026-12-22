import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { msgErro } from "@/src/utils/erro";
import { base64 } from "./CertificadoIc";
import { cs } from "./crm/estilo";
import { Opcoes } from "./crm/Folha";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { NfEventoFolha } from "./NfEventoFolha";

const ST: Record<string, [string, string]> = { autorizada: ["Autorizada", colors.success], processando: ["Processando", colors.warning], enviando: ["Enviando", colors.warning],
  negada: ["Negada", colors.error], erro: ["Erro", colors.error], cancelada: ["Cancelada", colors.muted], cancelando: ["Cancelando", colors.warning] };
const VAZIO_EMIT = { cnpj: "", nome_razao_social: "", inscricao_municipal: "", email: "", regime: "simples", logradouro: "", numero: "", bairro: "", codigo_municipio: "", uf: "", cep: "" };
const VAZIO_NOTA = { tomador_doc: "", tomador_nome: "", tomador_email: "", valor: "", descricao: "", codigo_servico: "", aliquota: "" };

function Campo({ id, v, set, ph, kb }: { id: string; v: string; set: (t: string) => void; ph: string; kb?: any }) {
  return <TextInput testID={`nf-${id}`} value={v} onChangeText={set} placeholder={ph} placeholderTextColor={colors.muted} style={cs.input} keyboardType={kb} />;
}

/** NFS-e pela conta ACBr da plataforma: cadastro da empresa, certificado, emissão com prévia e conferência, lista, PDF/XML e cancelamento. */
export function NfseCard({ tomador }: { tomador?: { doc?: string; nome?: string; email?: string } } = {}) {
  const [e, setE] = useState<any>(null);
  const [notas, setNotas] = useState<any[]>([]);
  const [emit, setEmit] = useState<any>(VAZIO_EMIT);
  const [cad, setCad] = useState(false);
  const [cert, setCert] = useState<{ cnpj: string; nome?: string; b64?: string; senha: string } | null>(null);
  const [cnpj, setCnpj] = useState("");
  const [nota, setNota] = useState<any>(tomador ? { ...VAZIO_NOTA, tomador_doc: tomador.doc || "", tomador_nome: tomador.nome || "", tomador_email: tomador.email || "" } : VAZIO_NOTA);
  const [previa, setPrevia] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [evento, setEvento] = useState<{ nota: any; modo: "cancelar" | "substituir" } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async (atualizar = false) => {
    try {
      const x = await api<any>("/office/nfse/estado"); setE(x);
      const pronto = x.emitentes.find((m: any) => m.certificado_ok);
      if (pronto && !x.emitentes.some((m: any) => m.cnpj === cnpj)) setCnpj(pronto.cnpj);  // troca de empresa ativa: o CNPJ anterior sai
      if (x.empresa_ativa?.cnpj) setEmit((v: any) => (v.cnpj ? v : { ...v, cnpj: x.empresa_ativa.cnpj, nome_razao_social: v.nome_razao_social || x.empresa_ativa.nome }));
      setNotas((await api<any>(`/office/nfse/notas${atualizar ? "?atualizar=true" : ""}`)).notas);
    } catch (ex) { setErr(msgErro(ex)); }
  }, [cnpj]);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<any>, ok?: string) => {
    setBusy(true); setErr(null); setMsg(null);
    try { await f(); if (ok) setMsg(ok); await load(); } catch (ex) { setErr(msgErro(ex)); } finally { setBusy(false); }
  };
  const corpoNota = () => ({ cnpj, ...nota, valor: Number(String(nota.valor).replace(/\./g, "").replace(",", ".")), aliquota: nota.aliquota ? Number(String(nota.aliquota).replace(",", ".")) : null, tomador_email: nota.tomador_email || null });
  const escolherCert = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/x-pkcs12", "application/octet-stream", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    if (!/\.(pfx|p12)$/i.test(a.name || "")) { setErr("Escolha o certificado A1 (.pfx ou .p12)."); return; }
    setCert((c) => ({ ...(c as any), nome: a.name, b64: "" }));
    const b64 = base64(await (await fetch(a.uri)).arrayBuffer());
    setCert((c) => ({ ...(c as any), b64 }));
  };
  const arquivo = async (n: any, tipo: string) => baixarPdf(`${API_URL}/api/office/nfse/notas/${n.nf_id}/${tipo}?token=${encodeURIComponent((await getToken()) || "")}`, `NFS-e ${n.numero || n.numero_dps}`);
  if (!e) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const prontos = e.emitentes.filter((m: any) => m.certificado_ok);
  return (
    <View style={{ gap: spacing.md }} testID="nf-card">
      <View style={cs.card}>
        <View style={cs.row}><MaterialCommunityIcons name="file-document-edit-outline" size={24} color={colors.brandPrimary} /><Text style={[cs.nome, { flex: 1 }]}>Notas fiscais de serviço (NFS-e)</Text></View>
        <Text style={cs.p}>1 crédito libera 20 notas (emitir ou cancelar). Cadastro e consulta não gastam crédito. O primeiro PDF e XML de cada nota sai sem gastar e fica guardado na pasta do cliente.</Text>
        {e.producao ? <Text style={[cs.p, { color: colors.warning }]} testID="nf-producao">Ambiente de produção: a nota emitida tem valor fiscal.</Text> : <Text style={cs.p}>Ambiente de testes (homologação).</Text>}
      </View>

      <View style={cs.card} testID="nf-emitentes">
        <Text style={cs.label}>Empresa que emite</Text>
        {e.empresa_ativa ? <Text style={[cs.p, { fontWeight: "700" }]} testID="nf-empresa-ativa">Empresa ativa: {e.empresa_ativa.nome}{e.empresa_ativa.cnpj ? ` · CNPJ ${e.empresa_ativa.cnpj.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5")}` : ""}. Notas e histórico abaixo são só dela.</Text> : null}
        {e.emitentes.map((m: any) => (
          <View key={m.cnpj} style={[cs.row, { flexWrap: "wrap" }]}>
            <Text style={[cs.t, { flex: 1 }]}>{m.nome} · {m.cnpj}</Text>
            <Text style={[cs.badgeT, { color: m.certificado_ok ? colors.success : colors.warning }]}>{m.certificado_ok ? "Pronta para emitir" : "Falta o certificado"}</Text>
            {!m.certificado_ok ? <Pressable testID="nf-cert-abrir" onPress={() => setCert({ cnpj: m.cnpj, senha: "" })} style={cs.chip}><Text style={cs.chipT}>Enviar certificado A1</Text></Pressable> : null}
          </View>
        ))}
        {cert ? (
          <View style={{ gap: spacing.sm }}>
            <Pressable testID="nf-cert-escolher" onPress={escolherCert} style={cs.chip}><Text style={cs.chipT}>{cert.nome ? `Arquivo: ${cert.nome}` : "Escolher arquivo .pfx"}</Text></Pressable>
            <TextInput testID="nf-cert-senha" value={cert.senha} onChangeText={(t) => setCert({ ...cert, senha: t })} secureTextEntry placeholder="Senha do certificado" placeholderTextColor={colors.muted} style={cs.input} />
            <Text style={cs.p}>O certificado vai direto para a ACBr e não fica guardado no Aposentei..</Text>
            <BotaoAcao testID="nf-cert-enviar" disabled={busy || !cert.b64 || !cert.senha} onPress={() => run(() => api(`/office/nfse/emitentes/${cert.cnpj}/certificado`, { method: "PUT", body: JSON.stringify({ pfx_b64: cert.b64, senha: cert.senha }) }).then(() => setCert(null)), "Certificado enviado: a empresa já pode emitir.")} icon="send-outline" title="Enviar certificado" />
          </View>
        ) : null}
        {cad ? (
          <View style={{ gap: spacing.sm }}>
            <Campo id="emit-cnpj" v={emit.cnpj} set={(t) => setEmit({ ...emit, cnpj: t })} ph="CNPJ" kb="number-pad" />
            <Campo id="emit-nome" v={emit.nome_razao_social} set={(t) => setEmit({ ...emit, nome_razao_social: t })} ph="Razão social" />
            <Campo id="emit-im" v={emit.inscricao_municipal} set={(t) => setEmit({ ...emit, inscricao_municipal: t })} ph="Inscrição municipal" />
            <Campo id="emit-email" v={emit.email} set={(t) => setEmit({ ...emit, email: t })} ph="E-mail" kb="email-address" />
            <Opcoes itens={[["simples", "Simples Nacional"], ["mei", "MEI"], ["normal", "Presumido ou Real"]]} valor={emit.regime} onMudar={(v) => setEmit({ ...emit, regime: v })} prefixo="nf-emit-regime" />
            <Campo id="emit-log" v={emit.logradouro} set={(t) => setEmit({ ...emit, logradouro: t })} ph="Rua" />
            <View style={cs.row}><View style={{ flex: 1 }}><Campo id="emit-num" v={emit.numero} set={(t) => setEmit({ ...emit, numero: t })} ph="Número" /></View><View style={{ flex: 2 }}><Campo id="emit-bairro" v={emit.bairro} set={(t) => setEmit({ ...emit, bairro: t })} ph="Bairro" /></View></View>
            <View style={cs.row}><View style={{ flex: 2 }}><Campo id="emit-ibge" v={emit.codigo_municipio} set={(t) => setEmit({ ...emit, codigo_municipio: t.replace(/\D/g, "").slice(0, 7) })} ph="Código IBGE da cidade" kb="number-pad" /></View><View style={{ flex: 1 }}><Campo id="emit-uf" v={emit.uf} set={(t) => setEmit({ ...emit, uf: t.toUpperCase().slice(0, 2) })} ph="UF" /></View></View>
            <Campo id="emit-cep" v={emit.cep} set={(t) => setEmit({ ...emit, cep: t.replace(/\D/g, "").slice(0, 8) })} ph="CEP" kb="number-pad" />
            <BotaoAcao testID="nf-emit-salvar" disabled={busy} onPress={() => run(() => api("/office/nfse/emitentes", { method: "POST", body: JSON.stringify({ ...emit, inscricao_municipal: emit.inscricao_municipal || null }) }).then(() => { setCad(false); setEmit(VAZIO_EMIT); }), "Empresa cadastrada. Agora envie o certificado A1.")} icon="account-plus-outline" title="Cadastrar empresa (1 uso)" />
          </View>
        ) : <Pressable testID="nf-emit-novo" onPress={() => setCad(true)} style={cs.chip}><Text style={cs.chipT}>+ Cadastrar empresa emitente</Text></Pressable>}
      </View>

      {prontos.length ? (
        <View style={cs.card} testID="nf-emitir">
          <Text style={cs.label}>Emitir nota</Text>
          {prontos.length > 1 ? <Opcoes itens={prontos.map((m: any) => [m.cnpj, m.nome])} valor={cnpj} onMudar={setCnpj} prefixo="nf-emitente" /> : null}
          <Campo id="toma-doc" v={nota.tomador_doc} set={(t) => { setNota({ ...nota, tomador_doc: t }); setPrevia(null); }} ph="CPF ou CNPJ do tomador" kb="number-pad" />
          <Campo id="toma-nome" v={nota.tomador_nome} set={(t) => { setNota({ ...nota, tomador_nome: t }); setPrevia(null); }} ph="Nome do tomador" />
          <Campo id="toma-email" v={nota.tomador_email} set={(t) => setNota({ ...nota, tomador_email: t })} ph="E-mail do tomador (opcional)" kb="email-address" />
          <View style={cs.row}><View style={{ flex: 1 }}><Campo id="valor" v={nota.valor} set={(t) => { setNota({ ...nota, valor: t }); setPrevia(null); }} ph="Valor (R$)" kb="decimal-pad" /></View><View style={{ flex: 1 }}><Campo id="aliquota" v={nota.aliquota} set={(t) => { setNota({ ...nota, aliquota: t }); setPrevia(null); }} ph="ISS (%)" kb="decimal-pad" /></View></View>
          <Campo id="codigo" v={nota.codigo_servico} set={(t) => { setNota({ ...nota, codigo_servico: t.replace(/\D/g, "").slice(0, 6) }); setPrevia(null); }} ph="Código do serviço (tributação nacional, 6 dígitos)" kb="number-pad" />
          <TextInput testID="nf-descricao" value={nota.descricao} onChangeText={(t) => { setNota({ ...nota, descricao: t }); setPrevia(null); }} multiline placeholder="Descrição do serviço" placeholderTextColor={colors.muted} style={[cs.input, { minHeight: 80, textAlignVertical: "top" }]} />
          {!previa ? (
            <Pressable testID="nf-conferir" disabled={busy} onPress={() => run(async () => setPrevia(await api<any>("/office/nfse/notas", { method: "POST", body: JSON.stringify({ ...corpoNota(), confirmar: false }) })))} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>Conferir antes de emitir</Text></Pressable>
          ) : (
            <View style={{ gap: spacing.sm }} testID="nf-previa">
              {previa.avisos.length ? previa.avisos.map((a: any, i: number) => <Text key={i} style={a.nivel === "erro" ? cs.err : cs.p}>{a.nivel === "erro" ? "✕ " : a.nivel === "alerta" ? "⚠ " : "💡 "}{a.texto}</Text>) : <Text style={[cs.p, { color: colors.success }]}>Nada a corrigir encontrado.</Text>}
              <Text style={cs.t}>Emitir {previa.producao ? "nota real" : "nota de teste"} de {Number(previa.valor).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} para {previa.tomador}?</Text>
              <View style={cs.chips}>
                <Pressable testID="nf-confirmar" disabled={busy || enviando} onPress={() => { setEnviando(true); run(() => api("/office/nfse/notas", { method: "POST", body: JSON.stringify({ ...corpoNota(), confirmar: true }) }).then(() => { setNota(VAZIO_NOTA); setPrevia(null); }), "Nota enviada. A prefeitura costuma autorizar em instantes: toque em Atualizar.").finally(() => setEnviando(false)); }} style={[cs.chip, cs.chipOn, (busy || enviando) && { opacity: 0.6 }]}><Text style={[cs.chipT, cs.chipTOn]}>{enviando ? "Enviando…" : "Confirmar e emitir"}</Text></Pressable>
                <Pressable testID="nf-voltar" onPress={() => setPrevia(null)} style={cs.chip}><Text style={cs.chipT}>Corrigir</Text></Pressable>
              </View>
            </View>
          )}
        </View>
      ) : null}
      {msg ? <Text style={[cs.p, { color: colors.success }]} testID="nf-msg">{msg}</Text> : null}
      {err ? <Text style={cs.err} testID="nf-erro">{err}</Text> : null}

      <View style={cs.card} testID="nf-lista">
        <View style={cs.row}><Text style={[cs.label, { flex: 1 }]}>Notas emitidas ({notas.length})</Text>
          <Pressable testID="nf-atualizar" onPress={() => run(() => load(true))} style={cs.chip}><Text style={cs.chipT}>Atualizar</Text></Pressable></View>
        {!notas.length ? <Text style={cs.p}>Nenhuma nota ainda.</Text> : null}
        {notas.map((n) => (
          <View key={n.nf_id} style={{ gap: spacing.xs, paddingVertical: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider }}>
            <View style={cs.row}><Text style={[cs.t, { flex: 1 }]}>{n.tomador_nome} · R$ {Number(n.valor).toFixed(2).replace(".", ",")}</Text><Text style={[cs.badgeT, { color: (ST[n.status] || ST.erro)[1] }]}>{(ST[n.status] || [n.status])[0]}</Text></View>
            <Text style={cs.p}>{n.numero ? `Nº ${n.numero} · ` : ""}{n.criado_br} · {n.descricao.slice(0, 80)}</Text>
            {(n.mensagens || []).length && n.status !== "autorizada" ? <Text style={cs.err}>{n.mensagens.join(" · ")}</Text> : null}
            {n.status === "autorizada" ? (
              <View style={cs.chips}>
                <Pressable testID="nf-pdf" onPress={() => arquivo(n, "pdf")} style={cs.chip}><Text style={cs.chipT}>PDF</Text></Pressable>
                <Pressable testID="nf-xml" onPress={() => arquivo(n, "xml")} style={cs.chip}><Text style={cs.chipT}>XML</Text></Pressable>
                <Pressable testID="nf-cancelar" onPress={() => setEvento({ nota: n, modo: "cancelar" })} style={cs.chip}><Text style={[cs.chipT, { color: colors.error }]}>Cancelar</Text></Pressable>
                <Pressable testID="nf-substituir" onPress={() => setEvento({ nota: n, modo: "substituir" })} style={cs.chip}><Text style={cs.chipT}>Substituir</Text></Pressable>
              </View>
            ) : null}
          </View>
        ))}
      </View>
      <NfEventoFolha key={evento ? `${evento.nota.nf_id}-${evento.modo}` : "fechado"} nota={evento?.nota} modo={evento?.modo || null} onFechar={() => setEvento(null)} onFeito={(t) => { setEvento(null); setMsg(t); load(); }} />
    </View>
  );
}
