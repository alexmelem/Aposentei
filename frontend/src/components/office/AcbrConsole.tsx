import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Platform, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { tomarAlvo } from "@/src/utils/servicoAlvo";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./crm/estilo";
import { GradeAcoes, iconeAcao } from "@/src/components/GradeAcoes";
import { BotaoAcao } from "@/src/components/BotaoAcao";

const ORDEM_G = ["NF-e", "NFC-e", "MDF-e", "CT-e", "CT-e OS", "NFS-e", "NFCom", "DC-e", "Distribuição de NF-e", "Empresa e configurações", "Consulta CNPJ", "CEP"];

type Op = { id: string; metodo: string; caminho: string; grupo: string; nome: string; params: { nome: string; onde: string; obrig: boolean }[]; corpo: boolean; emissao: boolean };

/** Todas as operações da ACBr (NF-e, NFC-e, CT-e, MDF-e, NFCom, DC-e, NFS-e, distribuição, configurações, CEP e CNPJ) para os emitentes do espaço. */
export function AcbrConsole() {
  const [ops, setOps] = useState<Op[] | null>(null);
  const [emits, setEmits] = useState<any[]>([]);
  const [cnpj, setCnpj] = useState("");
  const [op, setOp] = useState<Op | null>(null);
  const [vals, setVals] = useState<Record<string, string>>({});
  const [corpo, setCorpo] = useState("{}");
  const [conf, setConf] = useState(false);  // tela de conferência antes de emitir/enviar
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api<any>("/office/acbr/operacoes").then((r) => {
      setOps(r.operacoes);
      const a = tomarAlvo("acbr-");  // serviço tocado no catálogo: já abre o formulário dele
      const o = a ? (r.operacoes as Op[]).find((x) => x.id === a) : null;
      if (o) setOp(o);
    }).catch((e) => { tomarAlvo("acbr-"); setOps([]); setErr(msgErro(e)); });
    api<any>("/office/nfse/estado").then((x) => { setEmits(x.emitentes || []); if (x.emitentes?.[0]) setCnpj(x.emitentes[0].cnpj); }).catch(() => {});
  }, []);
  const ICONE_G: Record<string, string> = { "NF-e": "file-document-outline", "NFC-e": "receipt", "MDF-e": "truck-outline", "CT-e": "truck-delivery-outline", "CT-e OS": "bus",
    "NFS-e": "file-certificate-outline", NFCom: "phone-outline", "DC-e": "file-sign", "Distribuição de NF-e": "inbox-arrow-down-outline", "Empresa e configurações": "domain", CEP: "map-marker-outline", "Consulta CNPJ": "magnify" };
  const acoes = useMemo(() => [...(ops || [])].sort((a, b) => ORDEM_G.indexOf(a.grupo) - ORDEM_G.indexOf(b.grupo)).map((o) => ({ id: o.id, nome: o.nome, grupo: o.grupo, icone: iconeAcao(o.nome),
    sub: o.id === "post:/nfe" ? "Nota fiscal de produto" : o.id === "get:/nfe/cadastro-contribuinte" ? "Situação cadastral na SEFAZ" : o.id === "get:/nfe" ? "Todas as notas emitidas" : undefined })), [ops]);
  const jsonOk = (() => { try { JSON.parse(corpo || "{}"); return true; } catch { return false; } })();
  const campos = (op?.params || []).filter((p) => p.nome !== "cpf_cnpj");
  const falta = !op || campos.some((p) => p.obrig && !(vals[p.nome] || "").trim()) || (op.corpo && !jsonOk);
  const escolher = (id: string) => { const o = (ops || []).find((x) => x.id === id) || null; setOp(op?.id === id ? null : o); setVals({}); setCorpo("{}"); setConf(false); setRes(null); setErr(null); };
  const executar = async () => {
    if (!op) return;
    setBusy(true); setErr(null); setRes(null);
    try {
      const r = await api<any>("/office/acbr/executar", { method: "POST", body: JSON.stringify({ op: op.id, cnpj: cnpj || null, params: vals, corpo: op.corpo ? JSON.parse(corpo || "{}") : null, confirmar: op.metodo !== "GET" }) });
      if (r.arquivo_b64) {
        if (Platform.OS === "web") {
          const bin = Uint8Array.from(atob(r.arquivo_b64), (c) => c.charCodeAt(0));
          const url = URL.createObjectURL(new Blob([bin], { type: r.tipo }));
          const link = document.createElement("a"); link.href = url; link.download = `documento.${r.tipo.includes("pdf") ? "pdf" : "xml"}`; link.click();
          setTimeout(() => URL.revokeObjectURL(url), 30000);
          setRes("Arquivo baixado.");
        } else setRes("Arquivo pronto. Para baixar o PDF ou o XML, abra o Aposentei! no navegador.");
      } else setRes(JSON.stringify(r.resposta, null, 2).slice(0, 4000));
      setConf(false);
    } catch (e) { setErr(msgErro(e)); } finally { setBusy(false); }
  };
  if (!ops) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="acbr-console">
      <Text style={cs.nome}>Todas as funções fiscais (ACBr)</Text>
      <Text style={cs.p}>NF-e, NFC-e, CT-e, MDF-e, NFCom, DC-e, NFS-e, notas recebidas, configurações, CEP e CNPJ. 1 crédito libera 20 documentos (emitir, cancelar, eventos ou envio por e-mail). O primeiro PDF ou XML de cada documento sai sem gastar.</Text>
      {emits.length ? (
        <View style={[cs.row, { flexWrap: "wrap", gap: spacing.xs }]}>
          {emits.map((m) => (
            <Pressable key={m.cnpj} testID={`acbr-emit-${m.cnpj}`} onPress={() => setCnpj(m.cnpj)} style={[cs.chip, cnpj === m.cnpj && cs.chipOn]}>
              <Text style={[cs.chipT, cnpj === m.cnpj && cs.chipTOn]}>{m.nome_razao_social || m.cnpj}</Text>
            </Pressable>
          ))}
        </View>
      ) : <Text style={cs.p}>Cadastre a empresa emitente em Notas fiscais para usar as funções que pedem emitente.</Text>}
      <GradeAcoes testID="acbr" acoes={acoes} frequentes={["post:/nfe", "get:/nfe/cadastro-contribuinte", "get:/nfe"]} selecionada={op?.id} busca="Buscar serviço ou documento"
        onEscolher={(a) => escolher(a.id)} iconeGrupo={(g) => ICONE_G[g] || "folder-outline"} renderAberta={() => op ? (
          <View style={[cs.card, { gap: spacing.sm, borderColor: colors.brandPrimary }]} testID="acbr-form">
            <Text style={cs.nome}>{op.nome}</Text>
            {!conf ? (<>
              {campos.map((p) => (
                <TextInput key={p.nome} testID={`acbr-campo-${p.nome}`} value={vals[p.nome] || ""} onChangeText={(t) => setVals((v) => ({ ...v, [p.nome]: t }))}
                  placeholder={`${p.nome}${p.obrig ? " (obrigatório)" : ""}`} placeholderTextColor={colors.muted} autoCapitalize="none" style={cs.input} />
              ))}
              {op.corpo ? (<>
                <Text style={cs.label}>Dados do documento (JSON, no formato da documentação da ACBr)</Text>
                <TextInput testID="acbr-corpo" value={corpo} onChangeText={setCorpo} multiline autoCapitalize="none" style={[cs.input, { minHeight: 120, textAlignVertical: "top" }]} />
                {!jsonOk ? <Text style={cs.err}>Os dados precisam estar no formato JSON.</Text> : null}
              </>) : null}
              <BotaoAcao testID="acbr-executar" title={op.metodo === "GET" ? "Consultar" : op.emissao ? "Emitir" : "Continuar"} icon={op.metodo === "GET" ? "magnify" : "file-check-outline"} loading={busy} disabled={falta}
                onPress={() => (op.metodo === "GET" ? executar() : setConf(true))} />
            </>) : (
              <View style={{ gap: spacing.sm }} testID="acbr-conferencia">
                <Text style={cs.label}>Conferência</Text>
                <Text style={cs.p}>Empresa emitente: {emits.find((m) => m.cnpj === cnpj)?.nome_razao_social || cnpj || "—"}</Text>
                {campos.filter((p) => (vals[p.nome] || "").trim()).map((p) => <Text key={p.nome} style={cs.p}>{p.nome}: {vals[p.nome]}</Text>)}
                {op.corpo ? <Text style={[cs.p, { fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace", fontSize: 14 }]} selectable>{JSON.stringify(JSON.parse(corpo || "{}"), null, 2).slice(0, 3000)}</Text> : null}
                {op.emissao ? <Text style={cs.p}>1 crédito libera 20 emissões.</Text> : null}
                <BotaoAcao testID="acbr-confirmar" title={op.emissao ? "Confirmar emissão" : "Confirmar"} icon="check-circle" loading={busy} onPress={executar} />
                <Pressable testID="acbr-voltar" onPress={() => setConf(false)} style={{ minHeight: 48, alignItems: "center", justifyContent: "center" }} accessibilityRole="button">
                  <Text style={[cs.label, { color: colors.brandPrimary }]}>Voltar e corrigir</Text>
                </Pressable>
              </View>
            )}
          </View>
        ) : null} />
      {err ? <Text style={cs.err} testID="acbr-erro">{err}</Text> : null}
      {res ? <Text style={[cs.p, { fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace", fontSize: 14 }]} selectable testID="acbr-res">{res}</Text> : null}
    </View>
  );
}
