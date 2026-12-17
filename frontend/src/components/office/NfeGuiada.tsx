import AsyncStorage from "@react-native-async-storage/async-storage";
import { useAuth } from "@/src/utils/auth";
import { useEffect, useState } from "react";
import { Platform, Pressable, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs, money } from "./crm/estilo";

type Item = { codigo?: string; descricao: string; ncm: string; cfop: string; unidade: string; quantidade: string; valor_unitario: string };
const VAZIO: Item = { descricao: "", ncm: "", cfop: "5102", unidade: "UN", quantidade: "1", valor_unitario: "" };
const DEST = [["nome", "Nome de quem compra"], ["documento", "CPF ou CNPJ"], ["email", "E-mail (opcional)"], ["logradouro", "Rua"], ["numero", "Número"], ["bairro", "Bairro"],
  ["municipio", "Cidade"], ["codigo_municipio", "Código IBGE da cidade (7 números)"], ["uf", "UF"], ["cep", "CEP"]] as const;
const PAG: [string, string][] = [["17", "PIX"], ["01", "Dinheiro"], ["03", "Crédito"], ["04", "Débito"], ["15", "Boleto"], ["99", "Outros"]];

/** NF-e e NFC-e guiadas: formulário simples, autopreenchimento só quando pedido (o usuário escolhe o que aplicar), conferência e confirmação. */
export function NfeGuiada() {
  const [modelo, setModelo] = useState<55 | 65>(55);
  const [emits, setEmits] = useState<any[]>([]);
  const [cnpj, setCnpj] = useState("");
  const [clientes, setClientes] = useState<any[]>([]);
  const [cid, setCid] = useState<string | null>(null);
  const [nat, setNat] = useState("Venda de mercadoria");
  const [dest, setDest] = useState<Record<string, string>>({});
  const [itens, setItens] = useState<Item[]>([{ ...VAZIO }]);
  const [pag, setPag] = useState("17");
  const [sug, setSug] = useState<{ fonte: string; dados: any } | null>(null);
  const [marc, setMarc] = useState<Record<string, boolean>>({});
  const [xml, setXml] = useState<string | null>(null);
  const [conf, setConf] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const { user } = useAuth() as any;
  const chaveUlt = `nfe_ultima:${user?.user_id || ""}:${cnpj}`;  // por usuário e emitente: nunca mistura contas
  const [ultima, setUltima] = useState<any>(null);  // serviço recorrente: "Preencher igual" à última nota emitida
  useEffect(() => { AsyncStorage.getItem(chaveUlt).then((v) => setUltima(v ? JSON.parse(v) : null)).catch(() => {}); }, [chaveUlt]);
  const igual = () => { if (!ultima) return; setModelo(ultima.modelo); setNat(ultima.nat); setDest(ultima.dest || {}); setItens(ultima.itens?.length ? ultima.itens : [{ ...VAZIO }]); setPag(ultima.pag); setCid(ultima.cid || null); setMsg({ ok: true, t: "Preenchido igual à última nota. Confira valores e datas antes de emitir." }); };
  useEffect(() => {
    api<any>("/office/nfse/estado").then((x) => { setEmits(x.emitentes || []); if (x.emitentes?.[0]) setCnpj(x.emitentes[0].cnpj); }).catch(() => {});
    api<any>("/office/clients").then((r) => setClientes((r.clients || r.clientes || r || []).slice?.(0, 200) || [])).catch(() => {});
  }, []);
  const form = () => ({ natureza: nat, consumidor_final: modelo === 65 || (dest.documento || "").replace(/\D/g, "").length !== 14, destinatario: dest, pagamento: { forma: pag },
    itens: itens.map((i) => ({ ...i, quantidade: Number(String(i.quantidade).replace(",", ".")), valor_unitario: Number(String(i.valor_unitario).replace(",", ".")) })) });
  const total = itens.reduce((t, i) => t + Number(String(i.quantidade).replace(",", ".") || 0) * Number(String(i.valor_unitario).replace(",", ".") || 0), 0);
  const pedirSug = async (fonte: string) => {
    setMsg(null); setSug(null);
    try {
      const d = fonte === "xml" ? await api<any>("/office/acbr/autopreencher/xml", { method: "POST", body: JSON.stringify({ xml }) })
        : await api<any>(`/office/acbr/autopreencher?fonte=${fonte}${cid ? `&client_id=${cid}` : ""}`);
      setSug({ fonte, dados: d });
      setMarc({ destinatario: !!d.destinatario, itens: !!(d.itens?.length), natureza: !!d.natureza, pagamento: !!d.pagamento });
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
  };
  const aplicar = () => {
    if (!sug) return;
    const d = sug.dados;
    if (marc.destinatario && d.destinatario) setDest((o) => ({ ...o, ...Object.fromEntries(Object.entries(d.destinatario).filter(([, v]) => v)) as any }));
    if (marc.itens && d.itens?.length) setItens(d.itens.map((i: any) => ({ ...VAZIO, ...i, quantidade: String(i.quantidade || 1), valor_unitario: String(i.valor_unitario || "") })));
    if (marc.natureza && d.natureza) setNat(d.natureza);
    if (marc.pagamento && d.pagamento?.forma) setPag(d.pagamento.forma);
    setSug(null); setMsg({ ok: true, t: "Dados aplicados. Confira antes de emitir." });
  };
  const addProduto = (p: any) => { setItens((x) => [...x.filter((i) => i.descricao), { ...VAZIO, ...p, quantidade: "1", valor_unitario: String(p.valor_unitario || "") }]); setSug(null); };
  const conferir = async () => {
    setBusy(true); setMsg(null);
    try { setConf(await api<any>("/office/acbr/nfe-guiada", { method: "POST", body: JSON.stringify({ modelo, cnpj, client_id: cid, form: form() }) })); }
    catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const emitir = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/acbr/nfe-guiada", { method: "POST", body: JSON.stringify({ modelo, cnpj, client_id: cid, form: form(), confirmar: true }) });
      const u = { modelo, nat, dest, itens, pag, cid }; setUltima(u); AsyncStorage.setItem(chaveUlt, JSON.stringify(u)).catch(() => {});
      setConf(null); setMsg({ ok: true, t: `Nota enviada à SEFAZ (situação: ${r.resposta?.status || "processando"}). ${cid ? "Quando autorizada, o PDF e o XML vão para a pasta do cliente." : ""}` });
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const lerArquivo = () => {
    if (Platform.OS !== "web") { setMsg({ ok: false, t: "Para importar o XML, cole o conteúdo do arquivo no campo abaixo." }); setXml(xml ?? ""); return; }
    const inp = document.createElement("input"); inp.type = "file"; inp.accept = ".xml,text/xml";
    inp.onchange = async () => { const f = inp.files?.[0]; if (f) setXml(await f.text()); }; inp.click();
  };
  useEffect(() => { if (xml && xml.length > 20 && Platform.OS === "web") pedirSug("xml"); }, [xml]); // eslint-disable-line react-hooks/exhaustive-deps
  const chip = (on: boolean) => [cs.chip, on && cs.chipOn];
  const Linha = ({ k, ok }: { k: string; ok: boolean }) => (
    <Pressable testID={`nfeg-marc-${k}`} onPress={() => setMarc((m) => ({ ...m, [k]: !m[k] }))} disabled={!ok} accessibilityRole="checkbox" accessibilityState={{ checked: !!marc[k] }} style={[cs.row, { minHeight: 44, opacity: ok ? 1 : 0.4 }]}>
      <MaterialCommunityIcons name={marc[k] ? "checkbox-marked" : "checkbox-blank-outline"} size={24} color={colors.brandPrimary} />
      <Text style={[cs.p, { flex: 1 }]}>{{ destinatario: "Dados de quem compra", itens: "Itens da nota", natureza: "Natureza da operação", pagamento: "Forma de pagamento" }[k]}</Text>
    </Pressable>
  );
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="nfe-guiada">
      <Text style={cs.nome}>Nota de produto guiada (NF‑e e NFC‑e)</Text>
      <View style={[cs.row, { gap: spacing.sm }]}>
        {([[55, "NF-e"], [65, "NFC-e (cupom)"]] as const).map(([m, l]) => (
          <Pressable key={m} testID={`nfeg-modelo-${m}`} disabled={!!conf} onPress={() => setModelo(m)} style={[...chip(modelo === m), { flexGrow: 1 }]}><Text style={[cs.chipT, modelo === m && cs.chipTOn, { textAlign: "center" }]}>{l}</Text></Pressable>
        ))}
      </View>
      {emits.length > 1 ? <View style={[cs.row, { flexWrap: "wrap", gap: spacing.xs }]}>{emits.map((m) => (
        <Pressable key={m.cnpj} testID={`nfeg-emit-${m.cnpj}`} disabled={!!conf} onPress={() => setCnpj(m.cnpj)} style={chip(cnpj === m.cnpj)}><Text style={[cs.chipT, cnpj === m.cnpj && cs.chipTOn]}>{m.nome || m.cnpj}</Text></Pressable>))}</View> : null}
      {!emits.length ? <Text style={cs.p}>Sugestão: cadastre a empresa emitente (com endereço e inscrição estadual) em Notas fiscais para começar.</Text> : null}
      {!conf && ultima ? <Pressable testID="nfeg-igual" onPress={igual} style={[cs.row, { minHeight: 48, gap: 6, borderWidth: 1.5, borderColor: colors.brandPrimary, borderRadius: 10, paddingHorizontal: spacing.md, alignSelf: "flex-start" }]} accessibilityRole="button">
        <MaterialCommunityIcons name="content-copy" size={20} color={colors.brandPrimary} /><Text style={[cs.label, { color: colors.brandPrimary }]}>Preencher igual à última nota</Text></Pressable> : null}
      {!conf ? (<>
        <Text style={cs.label}>Cliente da nota (o PDF e o XML vão para a pasta dele)</Text>
        <View style={[cs.row, { flexWrap: "wrap", gap: spacing.xs }]}>
          {clientes.slice(0, 12).map((c) => (
            <Pressable key={c.client_id} testID={`nfeg-cliente-${c.client_id}`} onPress={() => setCid(cid === c.client_id ? null : c.client_id)} style={chip(cid === c.client_id)}>
              <Text style={[cs.chipT, cid === c.client_id && cs.chipTOn]}>{c.name || c.nome}</Text>
            </Pressable>
          ))}
        </View>
        <View style={[cs.card, { gap: spacing.xs, backgroundColor: colors.brandTertiary }]} testID="nfeg-auto">
          <Text style={cs.label}>Autopreenchimento</Text>
          <Text style={cs.p}>Quer adiantar? Escolha de onde vêm os dados. Nada é preenchido sem você confirmar.</Text>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
            <BotaoAcao testID="nfeg-auto-cliente" icon="account-outline" title="Dados do cliente" disabled={!cid} onPress={() => pedirSug("cliente")} />
            <BotaoAcao testID="nfeg-auto-estoque" icon="package-variant" title="Produtos do estoque" onPress={() => pedirSug("estoque")} />
            <BotaoAcao testID="nfeg-auto-ultima" icon="history" title="Repetir a última nota" disabled={!cid} onPress={() => pedirSug("ultima")} />
            <BotaoAcao testID="nfeg-auto-xml" icon="file-import-outline" title="Importar de XML" onPress={lerArquivo} />
          </View>
          {xml !== null && Platform.OS !== "web" ? (<>
            <TextInput testID="nfeg-xml" value={xml} onChangeText={setXml} multiline placeholder="Cole aqui o conteúdo do XML" placeholderTextColor={colors.muted} style={[cs.input, { minHeight: 90, textAlignVertical: "top" }]} />
            <BotaoAcao testID="nfeg-xml-ler" icon="file-search-outline" title="Ler o XML" disabled={(xml || "").length < 20} onPress={() => pedirSug("xml")} />
          </>) : null}
          {sug?.fonte === "estoque" ? (
            <View style={{ gap: spacing.xs }} testID="nfeg-produtos">
              <Text style={cs.p}>Toque no produto para incluir na nota:</Text>
              {(sug.dados.produtos || []).length ? sug.dados.produtos.map((p: any) => (
                <Pressable key={p.codigo || p.descricao} onPress={() => addProduto(p)} style={[cs.row, { minHeight: 48 }]}>
                  <MaterialCommunityIcons name="plus-circle-outline" size={24} color={colors.brandPrimary} />
                  <Text style={[cs.p, { flex: 1 }]}>{p.descricao} · {money(p.valor_unitario)}{p.ncm ? "" : " · sem NCM no estoque"}</Text>
                </Pressable>
              )) : <Text style={cs.p}>O estoque ainda não tem produtos.</Text>}
            </View>
          ) : sug ? (
            <View style={{ gap: 2 }} testID="nfeg-sugestao">
              <Text style={cs.p}>Encontrei estes dados. Marque o que quer aplicar:</Text>
              {sug.dados.destinatario ? <Text style={cs.p}>Quem compra: {sug.dados.destinatario.nome} {sug.dados.destinatario.documento}</Text> : null}
              {sug.dados.itens?.length ? <Text style={cs.p}>Itens: {sug.dados.itens.map((i: any) => i.descricao).join(", ")}</Text> : null}
              {(["destinatario", "itens", "natureza", "pagamento"] as const).map((k) => <Linha key={k} k={k} ok={!!(k === "itens" ? sug.dados.itens?.length : sug.dados[k])} />)}
              <BotaoAcao testID="nfeg-aplicar" icon="check" title="Aplicar o que marquei" onPress={aplicar} />
            </View>
          ) : null}
        </View>
        <Text style={cs.label}>Natureza da operação</Text>
        <TextInput testID="nfeg-natureza" value={nat} onChangeText={setNat} style={cs.input} />
        <Text style={cs.label}>Quem compra {modelo === 65 ? "(opcional no cupom)" : ""}</Text>
        {DEST.map(([k, l]) => <TextInput key={k} testID={`nfeg-dest-${k}`} value={dest[k] || ""} onChangeText={(t) => setDest((o) => ({ ...o, [k]: t }))} placeholder={l} placeholderTextColor={colors.muted} style={cs.input} autoCapitalize={k === "uf" ? "characters" : "none"} />)}
        <Text style={cs.label}>Itens</Text>
        {itens.map((i, n) => (
          <View key={n} style={{ gap: spacing.xs }} testID={`nfeg-item-${n}`}>
            <TextInput value={i.descricao} onChangeText={(t) => setItens((x) => x.map((y, j) => (j === n ? { ...y, descricao: t } : y)))} placeholder={`Item ${n + 1}: descrição`} placeholderTextColor={colors.muted} style={cs.input} />
            <View style={[cs.row, { gap: spacing.xs }]}>
              {(["ncm", "cfop", "quantidade", "valor_unitario"] as const).map((k) => (
                <TextInput key={k} value={String(i[k] ?? "")} onChangeText={(t) => setItens((x) => x.map((y, j) => (j === n ? { ...y, [k]: t } : y)))} keyboardType={k === "ncm" || k === "cfop" ? "number-pad" : "decimal-pad"}
                  placeholder={{ ncm: "NCM", cfop: "CFOP", quantidade: "Qtd.", valor_unitario: "Valor R$" }[k]} placeholderTextColor={colors.muted} style={[cs.input, { flex: 1, minWidth: 0 }]} />
              ))}
            </View>
          </View>
        ))}
        <BotaoAcao testID="nfeg-add-item" icon="plus" title="Incluir item" perigo={false} onPress={() => setItens((x) => [...x, { ...VAZIO }])} />
        <Text style={cs.label}>Pagamento</Text>
        <View style={[cs.row, { flexWrap: "wrap", gap: spacing.xs }]}>{PAG.map(([k, l]) => (
          <Pressable key={k} testID={`nfeg-pag-${k}`} onPress={() => setPag(k)} style={chip(pag === k)}><Text style={[cs.chipT, pag === k && cs.chipTOn]}>{l}</Text></Pressable>))}</View>
        <Text style={cs.nome}>Total: {money(total)}</Text>
        <BotaoAcao testID="nfeg-emitir" icon="file-check-outline" title="Emitir" loading={busy} disabled={!cnpj || !itens.some((i) => i.descricao)} onPress={conferir} />
      </>) : (
        <View style={{ gap: spacing.xs }} testID="nfeg-conferencia">
          <Text style={cs.label}>Conferência</Text>
          <Text style={cs.p}>{modelo === 55 ? "NF-e" : "NFC-e"} nº {conf.numero} · {conf.itens} item(ns) · total {money(conf.total)}</Text>
          <Text style={cs.p}>Emitente: {emits.find((m) => m.cnpj === cnpj)?.nome || cnpj}</Text>
          <Text style={cs.p}>Quem compra: {dest.nome || "consumidor"} {dest.documento || ""}{dest.logradouro ? ` · ${dest.logradouro}, ${dest.numero || "s/n"} - ${dest.municipio || ""}/${dest.uf || ""}` : ""}</Text>
          {itens.filter((i) => i.descricao).map((i, n) => <Text key={n} style={cs.p}>• {i.descricao} · {i.quantidade} x {money(Number(String(i.valor_unitario).replace(",", ".")))} · NCM {i.ncm} · CFOP {i.cfop}</Text>)}
          <Text style={cs.p}>Natureza: {nat} · Pagamento: {PAG.find((p) => p[0] === pag)?.[1]}</Text>
          {conf.avisos?.length ? (<View style={{ gap: spacing.xs }} testID="nfeg-avisos">
            <Text style={[cs.label, { color: colors.error }]}>Antes de emitir, vale ajustar:</Text>
            {conf.avisos.map((a: string) => <Text key={a} style={cs.p}>• {a}</Text>)}
          </View>) : null}
          <BotaoAcao testID="nfeg-confirmar" icon="check-circle" title={conf.avisos?.length ? "Conferi e quero emitir assim" : "Confirmar emissão"} loading={busy} onPress={emitir} />
          <Text style={cs.p}>1 crédito libera 20 emissões.</Text>
          <Pressable testID="nfeg-voltar" onPress={() => setConf(null)} style={{ minHeight: 48, alignItems: "center", justifyContent: "center" }}><Text style={[cs.label, { color: colors.brandPrimary }]}>Voltar e corrigir</Text></Pressable>
        </View>
      )}
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error }]} testID="nfeg-msg">{msg.t}</Text> : null}
    </View>
  );
}
