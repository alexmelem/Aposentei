import { CobrarLanc } from "./CobrarLanc";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs, money } from "./crm/estilo";
import { Opcoes } from "./crm/Folha";
import { SeletorVista } from "@/src/components/ui/SeletorVista";
import { NfseCard } from "./NfseCard";
import { RelatorioCaixa } from "./RelatorioCaixa";
import { Conciliacao } from "./Conciliacao";
import { BaixasSugeridas } from "./BaixasSugeridas";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { MovsItem, NotaXmlEntrada } from "./NotaXmlEntrada";
import { LeitorCodigo } from "@/src/components/pdv/LeitorCodigo";
import { parseNum } from "@/src/utils/numero";
import { EtiquetasEstoque } from "./EtiquetasEstoque";
import { OfertasPainel } from "./OfertasPainel";

const hojeBr = () => { const d = new Date(); return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`; };
const iso = (br: string) => { const m = br.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
const num = (t: string) => parseNum(t);
const br = (i: string) => (i ? `${i.slice(8, 10)}/${i.slice(5, 7)}/${i.slice(0, 4)}` : "");
const In = (p: any) => <TextInput placeholderTextColor={colors.muted} style={[cs.input, p.style]} {...p} />;

function useCarga<T>(url: string) {
  const [d, setD] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<T>(url).then((x) => { setD(x); setErr(null); }).catch((e) => setErr(msgErro(e))), [url]);
  useEffect(() => { load(); }, [load]);
  return { d, err, setErr, load };
}

const FORMAS: [string, string][] = [["pix", "Pix"], ["credito", "Crédito"], ["debito", "Débito"], ["boleto", "Boleto"], ["dinheiro", "Dinheiro"], ["transferencia", "Transferência"]];
const FORMA_NOME: Record<string, string> = Object.fromEntries(FORMAS);

function Financeiro({ tipoInicial, empresa }: { tipoInicial?: string; empresa?: boolean }) {
  const [mes, setMes] = useState("");
  const { d, err, setErr, load } = useCarga<any>(`/office/gestao/financeiro${mes ? `?mes=${mes}` : ""}`);
  const [f, setF] = useState({ tipo: tipoInicial || "receber", descricao: "", valor: "", venc: hojeBr(), forma: "", pessoa: "", parcelas: "1", total: "total" });
  const [apagar, setApagar] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState("");
  const [salvando, setSalvando] = useState(false);
  const nParc = Math.max(1, Math.min(120, parseInt(f.parcelas || "1", 10) || 1));
  const salvar = async () => {
    if (salvando) return;
    setSalvando(true);
    try {
      const r = await api<any>("/office/gestao/lancamentos", { method: "POST", body: JSON.stringify({ tipo: f.tipo, descricao: f.descricao, valor: num(f.valor), vencimento: iso(f.venc), forma: f.forma, pessoa: f.pessoa.trim(), parcelas: nParc, valor_e_total: f.total === "total" }) });
      setOkMsg(r.lanc_ids ? `${r.lanc_ids.length} parcelas lançadas, uma por mês.` : "Lançamento feito.");
      setF({ ...f, descricao: "", valor: "", pessoa: "", parcelas: "1" }); load();
    } catch (e) { setErr(msgErro(e)); setOkMsg(""); } finally { setSalvando(false); }
  };
  const mudar = async (id: string, body: any) => { try { await api(`/office/gestao/lancamentos/${id}`, { method: "PATCH", body: JSON.stringify(body) }); load(); } catch (e) { setErr(msgErro(e)); } };
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const fl = d.fluxo;
  const ant = (n: number) => { const [a, m] = d.mes.split("-").map(Number); const x = new Date(a, m - 1 + n, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; };
  return (
    <View style={{ gap: spacing.md }} testID="gest-fin">
      <View style={[cs.row, { justifyContent: "space-between" }]}>
        <Pressable testID="gest-fin-ant" onPress={() => setMes(ant(-1))} style={{ width: 48, height: 48, alignItems: "center", justifyContent: "center" }} accessibilityRole="button" accessibilityLabel="Mês anterior"><Text style={[cs.nome, { fontSize: 30, color: colors.brandPrimary }]}>‹</Text></Pressable>
        <View style={{ flex: 1, alignItems: "center" }}><Text style={cs.p}>Fluxo de caixa</Text><Text style={[cs.nome, { color: colors.brandPrimary }]}>{d.mes.slice(5)}/{d.mes.slice(0, 4)}</Text></View>
        <Pressable testID="gest-fin-prox" onPress={() => setMes(ant(1))} style={{ width: 48, height: 48, alignItems: "center", justifyContent: "center" }} accessibilityRole="button" accessibilityLabel="Próximo mês"><Text style={[cs.nome, { fontSize: 30, color: colors.brandPrimary }]}>›</Text></Pressable>
      </View>
      <View style={cs.card} testID="gest-fluxo">
        <Text style={cs.t}>Entradas {money(fl.entradas)} · Saídas {money(fl.saidas)}</Text>
        <Text style={[cs.nome, { color: fl.saldo_mes >= 0 ? colors.success : colors.error }]}>Saldo do mês {money(fl.saldo_mes)}</Text>
        <Text style={cs.p}>A receber {money(fl.a_receber)} · A pagar {money(fl.a_pagar)} · Previsto {money(fl.previsto)}</Text>
        {fl.atrasado_receber || fl.atrasado_pagar ? <Text style={cs.err}>Em atraso: receber {money(fl.atrasado_receber)} · pagar {money(fl.atrasado_pagar)}</Text> : null}
      </View>
      {(d.por_forma || []).length ? (
        <View style={cs.card} testID="gest-por-forma">
          <Text style={cs.t}>Entradas e saídas do mês por forma</Text>
          {d.por_forma.map((x: any) => (
            <View key={x.forma || "na"} style={[cs.row, { justifyContent: "space-between", flexWrap: "wrap" }]} testID={`gest-forma-${x.forma || "na"}`}>
              <Text style={[cs.p, { flex: 1, minWidth: 130, fontWeight: "700", color: colors.onSurface }]}>{x.nome} ({x.qtd})</Text>
              <Text style={[cs.p, { color: colors.success }]}>+ {money(x.entradas)}</Text>
              <Text style={[cs.p, { minWidth: 100, textAlign: "right" }]}>− {money(x.saidas)}</Text>
            </View>
          ))}
        </View>
      ) : null}
      <View style={cs.card}>
        <Text style={cs.label}>Novo lançamento</Text>
        <Opcoes itens={[["receber", "A receber"], ["pagar", "A pagar"]]} valor={f.tipo} onMudar={(v) => setF({ ...f, tipo: v })} prefixo="gest-lanc-tipo" />
        <In testID="gest-lanc-desc" value={f.descricao} onChangeText={(t: string) => setF({ ...f, descricao: t })} placeholder="Descrição (ex.: mensalidade de dezembro)" />
        <View style={cs.row}>
          <View style={{ flex: 1 }}><In testID="gest-lanc-valor" value={f.valor} onChangeText={(t: string) => setF({ ...f, valor: t })} placeholder="Valor" keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><In testID="gest-lanc-venc" value={f.venc} onChangeText={(t: string) => setF({ ...f, venc: t })} placeholder="Vence (dd/mm/aaaa)" /></View>
        </View>
        <In testID="gest-lanc-pessoa" value={f.pessoa} onChangeText={(t: string) => setF({ ...f, pessoa: t })} placeholder={f.tipo === "receber" ? "Nome de quem paga" : "Nome de quem recebe"} maxLength={120} />
        <Text style={cs.p}>Forma de {f.tipo === "receber" ? "entrada" : "saída"}</Text>
        <Opcoes itens={FORMAS} valor={f.forma} onMudar={(v) => setF({ ...f, forma: v })} prefixo="gest-lanc-forma" />
        <View style={[cs.row, { alignItems: "center" }]}>
          <View style={{ width: 110 }}><In testID="gest-lanc-parcelas" value={f.parcelas} onChangeText={(t: string) => setF({ ...f, parcelas: t.replace(/\D/g, "").slice(0, 3) })} placeholder="Parcelas" keyboardType="number-pad" /></View>
          <Text style={[cs.p, { flex: 1 }]}>{nParc > 1 ? `Parcelado em ${nParc}x: uma conta por mês a partir do vencimento.` : "Parcelas (1 = à vista)"}</Text>
        </View>
        {nParc > 1 ? <>
          <Opcoes itens={[["total", "Valor é o total"], ["parcela", "Valor é de cada parcela"]]} valor={f.total} onMudar={(v) => setF({ ...f, total: v })} prefixo="gest-lanc-valtipo" />
          {num(f.valor) > 0 ? <Text style={cs.p} testID="gest-lanc-previa">{nParc}x de {money(f.total === "total" ? Math.floor((num(f.valor) * 100) / nParc) / 100 : num(f.valor))}{f.total === "total" && Math.round(num(f.valor) * 100) % nParc ? " (a 1ª leva os centavos que sobram)" : ""} · total {money(f.total === "total" ? num(f.valor) : num(f.valor) * nParc)}</Text> : null}
        </> : null}
        <BotaoAcao testID="gest-lanc-salvar" disabled={salvando || f.descricao.length < 2 || !(num(f.valor) > 0) || !iso(f.venc)} onPress={salvar} icon="plus-circle-outline" title={nParc > 1 ? `Lançar ${nParc} parcelas` : "Lançar"} />
        {okMsg ? <Text style={[cs.p, { color: colors.success }]} testID="gest-lanc-ok">{okMsg}</Text> : null}
      </View>
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {d.lancamentos.map((l: any) => (
        <View key={l.lanc_id} style={[cs.card, cs.row, { flexWrap: "wrap" }]} testID="gest-lanc">
          <View style={{ flex: 1, minWidth: 180 }}>
            <Text style={cs.t}>{l.tipo === "receber" ? "↓ " : "↑ "}{l.descricao}{l.cliente_nome ? ` · ${l.cliente_nome}` : ""}</Text>
            <Text style={[cs.p, l.situacao === "atrasado" && { color: colors.error }]}>{money(l.valor)} · vence {br(l.vencimento)} · {l.situacao === "pago" ? `pago em ${br(l.pago_em)}` : l.situacao}</Text>
            {l.pessoa || l.forma ? <Text style={cs.p} testID="gest-lanc-info">{[l.pessoa, FORMA_NOME[l.forma]].filter(Boolean).join(" · ")}</Text> : null}
          </View>
          <Pressable testID="gest-lanc-pago" onPress={() => mudar(l.lanc_id, { pago: !l.pago_em })} style={[cs.chip, !l.pago_em && cs.chipOn]}><Text style={[cs.chipT, !l.pago_em && cs.chipTOn]}>{l.pago_em ? "Desfazer" : l.tipo === "receber" ? "Recebido" : "Pago"}</Text></Pressable>
          <CobrarLanc l={l} onMudou={load} />
          <Pressable testID="gest-lanc-remover" onPress={() => (apagar === l.lanc_id ? mudar(l.lanc_id, { remover: true }) : setApagar(l.lanc_id))} style={cs.chip}><Text style={[cs.chipT, { color: colors.error }]}>{apagar === l.lanc_id ? "Confirmar exclusão" : "Excluir"}</Text></Pressable>
        </View>
      ))}
      <Text style={cs.p}>Notas emitidas entram sozinhas em “a receber”; notas de fornecedor lançadas entram em “a pagar”. Você recebe aviso na véspera e no atraso.</Text>
      <BaixasSugeridas onMudou={load} />
      <Conciliacao onMudou={load} />
      {empresa ? <RelatorioCaixa mes={d.mes} /> : null}
    </View>
  );
}

function NotasRecebidas() {
  const { d, err, setErr, load } = useCarga<any>("/office/gestao/notas-recebidas");
  const [f, setF] = useState({ fornecedor: "", numero: "", valor: "", emissao: hojeBr(), venc: "" });
  const salvar = async () => { try { await api("/office/gestao/notas-recebidas", { method: "POST", body: JSON.stringify({ fornecedor: f.fornecedor, numero: f.numero, valor: num(f.valor), emissao: iso(f.emissao), vencimento: iso(f.venc) }) }); setF({ fornecedor: "", numero: "", valor: "", emissao: hojeBr(), venc: "" }); load(); } catch (e) { setErr(msgErro(e)); } };
  return (
    <View style={{ gap: spacing.md }} testID="gest-nr">
      <NotaXmlEntrada onMudou={load} />
      <View style={cs.card}>
        <Text style={cs.label}>Lançar nota de fornecedor</Text>
        <In testID="gest-nr-forn" value={f.fornecedor} onChangeText={(t: string) => setF({ ...f, fornecedor: t })} placeholder="Fornecedor" />
        <View style={cs.row}><View style={{ flex: 1 }}><In testID="gest-nr-num" value={f.numero} onChangeText={(t: string) => setF({ ...f, numero: t })} placeholder="Nº da nota" /></View><View style={{ flex: 1 }}><In testID="gest-nr-valor" value={f.valor} onChangeText={(t: string) => setF({ ...f, valor: t })} placeholder="Valor" keyboardType="decimal-pad" /></View></View>
        <View style={cs.row}><View style={{ flex: 1 }}><In testID="gest-nr-emissao" value={f.emissao} onChangeText={(t: string) => setF({ ...f, emissao: t })} placeholder="Emissão" /></View><View style={{ flex: 1 }}><In testID="gest-nr-venc" value={f.venc} onChangeText={(t: string) => setF({ ...f, venc: t })} placeholder="Vencimento" /></View></View>
        <BotaoAcao testID="gest-nr-salvar" disabled={!iso(f.venc) || !iso(f.emissao) || !(num(f.valor) > 0)} onPress={salvar} icon="plus-circle-outline" title="Lançar (vira conta a pagar)" />
      </View>
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {(d?.notas || []).map((n: any) => <View key={n.nr_id} style={cs.card}><Text style={cs.t}>NF {n.numero} · {n.fornecedor}</Text><Text style={cs.p}>{money(n.valor)} · emitida {br(n.emissao)} · vence {br(n.vencimento)}</Text></View>)}
    </View>
  );
}

export function Estoque({ venda }: { venda?: boolean }) {
  const { d, err, setErr, load } = useCarga<any>("/office/gestao/estoque");
  const [vendido, setVendido] = useState<string | null>(null);
  const [f, setF] = useState({ nome: "", unidade: "un", minimo: "", preco: "", codigo_barras: "", ncm: "" });
  const [qtd, setQtd] = useState<Record<string, string>>({});
  const [gerado, setGerado] = useState<string | null>(null);
  const [busca, setBusca] = useState<{ busy?: boolean; t?: string } | null>(null);
  const ultBusca = useRef({ c: "", t: 0 });
  const buscar = async (codigo: string) => {  // lê o código da embalagem e já traz o nome do produto
    setF((x) => ({ ...x, codigo_barras: codigo }));
    if (!/^\d{8,14}$/.test(codigo)) return;
    if (ultBusca.current.c === codigo && Date.now() - ultBusca.current.t < 3000) return;  // toque + fim da edição: uma busca só
    ultBusca.current = { c: codigo, t: Date.now() };
    setBusca({ busy: true, t: "Procurando o produto…" });
    try {
      const r = await api<any>(`/office/gestao/produto-busca?codigo=${codigo}`);
      if (r.ja_cadastrado) setBusca({ t: `Esse código já é do produto “${r.nome}” no seu estoque.` });
      else if (r.encontrado) { setF((x) => ({ ...x, nome: x.nome || r.nome, ncm: x.ncm || r.ncm || "", unidade: r.unidade ? r.unidade.toLowerCase() : x.unidade })); setBusca({ t: `Encontrado (${r.fonte}): confira o nome e complete o preço.` }); }
      else if (r.codigo_invalido) setBusca({ t: "Esse código não confere (dígito verificador). Leia de novo ou digite com atenção." });
      else setBusca({ t: "Produto não encontrado nas bases. Digite o nome." });
    } catch (e) { setBusca({ t: msgErro(e) }); }
  };
  const criar = async () => { try { const r = await api<any>("/office/gestao/estoque", { method: "POST", body: JSON.stringify({ nome: f.nome, unidade: f.unidade || "un", minimo: num(f.minimo || "0"), preco: num(f.preco || "0"), codigo_barras: f.codigo_barras.trim(), ncm: f.ncm.trim() }) }); setGerado(f.codigo_barras.trim() ? null : `Código gerado: ${r.codigo_barras} (SKU ${r.sku}). Já dá para imprimir a etiqueta.`); setF({ nome: "", unidade: "un", minimo: "", preco: "", codigo_barras: "", ncm: "" }); load(); } catch (e) { setErr(msgErro(e)); } };
  const gerarCodigo = async (id: string) => { try { await api(`/office/gestao/estoque/${id}/gerar-codigo`, { method: "POST" }); load(); } catch (e) { setErr(msgErro(e)); } };
  const mov = async (id: string, tipo: string, ehVenda = false) => {
    try {
      const r = await api<any>(`/office/gestao/estoque/${id}/mov`, { method: "POST", body: JSON.stringify({ tipo, qtd: num(qtd[id] || "1"), venda: ehVenda }) });
      setVendido(ehVenda && r.lanc_id ? "Venda registrada: o valor entrou em “a receber” no Financeiro." : null); setErr(null); load();
    } catch (e) { setErr(msgErro(e)); }
  };
  const itens = (d?.itens || []).filter((i: any) => !venda || i.preco);  // na venda, só o que tem preço
  const hoje = (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; })();  // data local
  return (
    <View style={{ gap: spacing.md }} testID="gest-est">
      {venda ? (
        <View style={[cs.card, { borderColor: colors.success }]} testID="gest-venda-dica">
          <Text style={cs.nome}>Nova venda</Text>
          <Text style={cs.p}>Escolha o produto, informe a quantidade e toque em “Vender”. O estoque baixa e o valor entra sozinho em “a receber”.</Text>
          {d && !itens.length ? <Text style={cs.p}>Nenhum produto com preço de venda ainda. Cadastre abaixo com o preço.</Text> : null}
        </View>
      ) : null}
      {vendido ? <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]} testID="gest-venda-ok">{vendido}</Text> : null}
      <View style={cs.card}>
        <Text style={cs.label}>Novo item</Text>
        <In testID="gest-est-nome" value={f.nome} onChangeText={(t: string) => setF({ ...f, nome: t })} placeholder="Produto" />
        <View style={cs.row}><View style={{ flex: 1 }}><In testID="gest-est-un" value={f.unidade} onChangeText={(t: string) => setF({ ...f, unidade: t })} placeholder="Unidade" /></View><View style={{ flex: 1 }}><In testID="gest-est-min" value={f.minimo} onChangeText={(t: string) => setF({ ...f, minimo: t })} placeholder="Estoque mínimo" keyboardType="decimal-pad" /></View></View>
        <In testID="gest-est-preco" value={f.preco} onChangeText={(t: string) => setF({ ...f, preco: t })} placeholder="Preço de venda (opcional)" keyboardType="decimal-pad" />
        <In testID="gest-est-barras" value={f.codigo_barras} onChangeText={(t: string) => setF({ ...f, codigo_barras: t })} onEndEditing={() => buscar(f.codigo_barras.trim())} placeholder="Código de barras (vazio = o app gera)" />
        <In testID="gest-est-ncm" value={f.ncm} onChangeText={(t: string) => setF({ ...f, ncm: t })} placeholder="NCM (8 dígitos, para NFC-e)" keyboardType="number-pad" />
        <LeitorCodigo onLer={(c) => buscar(c)} testID="gest-est-leitor" />
        {f.codigo_barras.length >= 8 ? <Pressable testID="gest-est-buscar" onPress={() => buscar(f.codigo_barras.trim())} style={cs.chip}><Text style={cs.chipT}>🔎 Buscar o nome pelo código</Text></Pressable> : null}
        {busca ? <View style={[cs.row, { alignItems: "center" }]}>{busca.busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}<Text style={cs.p} testID="gest-est-busca-msg">{busca.t}</Text></View> : null}
        <Text style={cs.p}>Entradas e saídas por nota fiscal acontecem sozinhas: a NF do fornecedor (XML em “Notas lançadas”) dá entrada, e a NF-e/NFC-e emitida com “Produtos do estoque” dá baixa (cancelada, volta ao estoque).</Text>
        <BotaoAcao testID="gest-est-criar" disabled={f.nome.length < 2} onPress={criar} icon="plus-circle-outline" title="Adicionar item" />
      </View>
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {gerado ? <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]} testID="gest-est-gerado">{gerado}</Text> : null}
      {!venda ? <OfertasPainel versao={d} itens={d?.itens || []} /> : null}
      {!venda ? <EtiquetasEstoque itens={(d?.itens || []).filter((i: any) => i.codigo_barras || i.sku)} /> : null}
      {(venda && itens.length ? itens : d?.itens || []).map((i: any) => (
        <View key={i.item_id} style={[cs.card, i.baixo && { borderColor: colors.warning }]} testID="gest-est-item">
          <Text style={cs.t}>{i.nome} · saldo {i.saldo} {i.unidade}{i.preco ? ` · ${money(i.preco)}` : ""}{i.codigo_barras ? ` · ▮▮ ${i.codigo_barras}` : ""}{i.baixo ? " · ⚠ no mínimo, hora de repor" : ""}</Text>
          {i.preco_promo && i.promo_ate ? <Text style={[cs.p, { color: i.promo_ate >= hoje ? colors.success : colors.muted, fontWeight: "700" }]} testID="gest-est-promo">🏷 Oferta {money(i.preco_promo)} até {i.promo_ate.split("-").reverse().join("/")}{i.promo_ate < hoje ? " (vencida)" : ""}</Text> : null}
          {i.leve_qtd && i.qtd_ate ? <Text style={[cs.p, { color: i.qtd_ate >= hoje ? colors.success : colors.muted, fontWeight: "700" }]} testID="gest-est-lp">🎁 Leve {i.leve_qtd} pague {i.pague_qtd} até {i.qtd_ate.split("-").reverse().join("/")}{i.qtd_ate < hoje ? " (vencida)" : ""}</Text> : null}
          <View style={[cs.row, { flexWrap: "wrap" }]}>
            <In testID="gest-est-qtd" value={qtd[i.item_id] || ""} onChangeText={(t: string) => setQtd({ ...qtd, [i.item_id]: t })} placeholder="Qtd" keyboardType="decimal-pad" style={{ width: 90 }} />
            <Pressable testID="gest-est-entrada" onPress={() => mov(i.item_id, "entrada")} style={cs.chip}><Text style={cs.chipT}>+ Entrada</Text></Pressable>
            <Pressable testID="gest-est-saida" onPress={() => mov(i.item_id, "saida")} style={cs.chip}><Text style={cs.chipT}>− Saída</Text></Pressable>
            {i.preco ? <Pressable testID="gest-est-venda" onPress={() => mov(i.item_id, "saida", true)} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>Vender (lança a receber)</Text></Pressable> : null}
            {!i.codigo_barras ? <Pressable testID="gest-est-gerar-codigo" onPress={() => gerarCodigo(i.item_id)} style={cs.chip}><Text style={cs.chipT}>▮▮ Gerar código</Text></Pressable> : null}
          </View>
          <EditarItem i={i} onSalvo={load} />
          <MovsItem iid={i.item_id} />
        </View>
      ))}
    </View>
  );
}

function EditarItem({ i, onSalvo }: { i: any; onSalvo: () => void }) {
  const [f, setF] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const salvar = async () => {
    const ate = /^\d{2}\/\d{2}\/\d{4}$/.test(f.promo_ate) ? f.promo_ate.split("/").reverse().join("-") : "";
    if (f.promo_ate && !ate) { setErr("Validade da oferta: use DD/MM/AAAA."); return; }
    if (ate) { const [y, mo, da] = ate.split("-").map(Number); const t = new Date(y, mo - 1, da); if (t.getMonth() !== mo - 1 || t.getDate() !== da) { setErr("Validade da oferta: data inexistente."); return; } }
    if (num(f.preco_promo || "0") && num(f.preco || "0") && num(f.preco_promo) >= num(f.preco)) { setErr("O preço de oferta deve ser menor que o preço de venda."); return; }
    if (num(f.preco_promo || "0") && !ate) { setErr("Informe até quando vale a oferta."); return; }
    const lv = Number(f.leve_qtd || 0), pg = Number(f.pague_qtd || 0);
    const qa = /^\d{2}\/\d{2}\/\d{4}$/.test(f.qtd_ate) ? f.qtd_ate.split("/").reverse().join("-") : "";
    if (lv && (lv < 2 || pg < 1 || pg >= lv)) { setErr("Leve e pague: ex. leve 3 pague 2 (o pague deve ser menor)."); return; }
    if (lv && !qa) { setErr("Informe até quando vale o leve/pague (DD/MM/AAAA)."); return; }
    try {
      await api(`/office/gestao/estoque/${i.item_id}`, { method: "PATCH", body: JSON.stringify({ nome: f.nome, preco: num(f.preco || "0"), custo: num(f.custo || "0"), minimo: num(f.minimo || "0"), unidade: f.unidade || "un", sku: f.sku, categoria: f.categoria, codigo_barras: f.codigo_barras, ncm: f.ncm, preco_promo: num(f.preco_promo || "0"), promo_ate: num(f.preco_promo || "0") ? ate : "", leve_qtd: lv, pague_qtd: lv ? pg : 0, qtd_ate: lv ? qa : "" }) });
      setF(null); setErr(null); onSalvo();
    } catch (e) { setErr(msgErro(e)); }
  };
  if (!f) return <Pressable testID="gest-est-editar" onPress={() => setF({ nome: i.nome, preco: String(i.preco || ""), custo: String(i.custo || ""), minimo: String(i.minimo || ""), unidade: i.unidade || "un", sku: i.sku || "", categoria: i.categoria || "", codigo_barras: i.codigo_barras || "", ncm: i.ncm || "", preco_promo: i.preco_promo ? String(i.preco_promo) : "", promo_ate: i.promo_ate ? i.promo_ate.split("-").reverse().join("/") : "", leve_qtd: i.leve_qtd ? String(i.leve_qtd) : "", pague_qtd: i.pague_qtd ? String(i.pague_qtd) : "", qtd_ate: i.qtd_ate ? i.qtd_ate.split("-").reverse().join("/") : "" })} style={cs.chip}><Text style={cs.chipT}>Editar produto</Text></Pressable>;
  return (
    <View style={{ gap: spacing.xs }} testID="gest-est-edit-form">
      {([["nome", "Nome"], ["preco", "Preço de venda"], ["custo", "Custo"], ["minimo", "Estoque mínimo"], ["unidade", "Unidade"], ["sku", "SKU (código interno)"], ["categoria", "Categoria"], ["codigo_barras", "Código de barras"], ["ncm", "NCM (8 dígitos, para NFC-e)"], ["preco_promo", "Preço de oferta (etiqueta promocional)"], ["promo_ate", "Oferta válida até (DD/MM/AAAA)"], ["leve_qtd", "Leve (quantidade, ex.: 3)"], ["pague_qtd", "Pague (ex.: 2)"], ["qtd_ate", "Leve/pague válido até (DD/MM/AAAA)"]] as const).map(([k, t]) => (
        <In key={k} testID={`gest-est-edit-${k}`} value={f[k]} onChangeText={(v: string) => setF({ ...f, [k]: k === "promo_ate" || k === "qtd_ate" ? v.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2}\/\d{2})(\d)/, "$1/$2") : v })} placeholder={t} keyboardType={["preco", "custo", "minimo", "preco_promo", "promo_ate", "leve_qtd", "pague_qtd", "qtd_ate"].includes(k) ? "decimal-pad" : "default"} accessibilityLabel={t} />
      ))}
      <LeitorCodigo onLer={(c) => setF((x: any) => ({ ...x, codigo_barras: c }))} testID="gest-est-edit-leitor" />
      {err ? <Text style={cs.err}>{err}</Text> : null}
      <View style={cs.row}>
        <Pressable testID="gest-est-edit-salvar" onPress={salvar} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>Salvar</Text></Pressable>
        <Pressable onPress={() => setF(null)} style={cs.chip}><Text style={cs.chipT}>Cancelar</Text></Pressable>
      </View>
    </View>
  );
}

function Impostos() {
  const { d, err, setErr, load } = useCarga<any>("/office/gestao/impostos");
  const salvar = async (regime: string, tem: boolean) => { try { await api("/office/gestao/impostos", { method: "PUT", body: JSON.stringify({ regime, tem_funcionarios: tem }) }); load(); } catch (e) { setErr(msgErro(e)); } };
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={{ gap: spacing.md }} testID="gest-imp">
      <View style={cs.card}>
        <Text style={cs.label}>Regime da empresa</Text>
        <Opcoes itens={d.regimes.map((r: string) => [r, r])} valor={d.cfg.regime || ""} onMudar={(v) => salvar(v, !!d.cfg.tem_funcionarios)} prefixo="gest-imp-regime" />
        <Opcoes itens={[["sim", "Com funcionários"], ["nao", "Sem funcionários"]]} valor={d.cfg.tem_funcionarios ? "sim" : "nao"} onMudar={(v) => d.cfg.regime && salvar(d.cfg.regime, v === "sim")} prefixo="gest-imp-func" />
      </View>
      {err ? <Text style={cs.err}>{err}</Text> : null}
      {d.itens.map((o: any, i: number) => (
        <View key={i} style={cs.card} testID="gest-imp-item"><Text style={cs.t}>{o.nome}</Text><Text style={cs.p}>Competência {o.competencia} · vence {o.vencimento_br}</Text>{o.dica ? <Text style={[cs.p, { fontStyle: "italic" }]}>{o.dica}</Text> : null}</View>
      ))}
      {d.cfg.regime && !d.itens.length ? <Text style={cs.p}>Nada vencendo agora.</Text> : null}
    </View>
  );
}

/** Aba Gestão do Meu escritório: financeiro em todos os perfis; notas fiscais na empresa e na contabilidade; notas lançadas, estoque e impostos na empresa. */
export function GestaoCard({ kind, abaInicial, tipoInicial, fiscal }: { kind: string; abaInicial?: string; tipoInicial?: string; fiscal?: boolean }) {
  const [ativ, setAtiv] = useState<string | null>(null);
  useEffect(() => { if (kind === "empresa") api<any>("/office/gestao/impostos").then((r) => setAtiv(r.cfg?.atividade || "ambos")).catch(() => setAtiv("ambos")); }, [kind]);
  const servico = kind === "contabil" || kind === "escritorio" || (kind === "empresa" && ativ !== "comercio");
  const estoque = kind === "empresa" && ativ !== "servico";
  const todas: [string, string][] = [["fin", "Financeiro"], ...(servico ? [["nfse", "Notas fiscais"]] as [string, string][] : []),
    ...(kind === "empresa" ? [["nr", "Notas lançadas"]] as [string, string][] : []), ...(estoque ? [["est", "Estoque"]] as [string, string][] : []),
    ...(kind === "empresa" ? [["imp", "Impostos"]] as [string, string][] : [])];
  // empresa: a área Fiscal mostra notas e impostos; a área Financeiro mostra caixa e notas lançadas (o estoque tem aba própria); contábil e escritório veem tudo junto
  const abas = kind !== "empresa" ? todas : todas.filter(([k]) => (fiscal ? ["nfse", "imp"] : ["fin", "nr"]).includes(k));
  const ini = abaInicial || (fiscal ? "nfse" : "fin");
  const [aba, setAba] = useState(ini);
  const abaOk = abas.some(([k]) => k === aba) ? aba : abas[0]?.[0] || "fin";
  const [errAtiv, setErrAtiv] = useState<string | null>(null);
  const mudarAtiv = async (v: string) => {
    const antes = ativ; setAtiv(v); setAba("fin"); setErrAtiv(null);
    try { await api("/office/gestao/atividade", { method: "PUT", body: JSON.stringify({ atividade: v }) }); }
    catch (e) { setAtiv(antes); setErrAtiv(msgErro(e)); }
  };
  return (
    <View style={{ gap: spacing.md }} testID="gestao">
      {kind === "empresa" && ativ ? (
        <View style={cs.card} testID="gestao-ativ">
          <Text style={cs.label}>O que a empresa faz</Text>
          <Opcoes itens={[["servico", "Presta serviço"], ["comercio", "Vende produtos"], ["ambos", "Os dois"]]} valor={ativ} onMudar={mudarAtiv} prefixo="gestao-ativ" />
          <Text style={cs.p}>{ativ === "servico" ? "Notas de serviço (NFS-e), contratos e cobrança." : ativ === "comercio" ? "Estoque com preço, venda que já lança o valor a receber e aviso de reposição." : "Notas de serviço e estoque juntos."} O CRM acompanha a escolha.</Text>
          {errAtiv ? <Text style={cs.err} testID="gestao-ativ-erro">{errAtiv}</Text> : null}
        </View>
      ) : null}
      {abas.length > 1 ? <SeletorVista testID="gestao-ver" valor={abaOk} onEscolher={setAba}
        opcoes={abas.map(([k, l]) => ({ valor: k, titulo: k === "fin" && kind === "empresa" ? "Caixa (a receber e a pagar)" : l, testID: `gestao-aba-${k}` }))} /> : null}
      {abaOk === "fin" ? <Financeiro tipoInicial={tipoInicial} empresa={kind === "empresa"} /> : abaOk === "nfse" ? <NfseCard /> : abaOk === "nr" ? <NotasRecebidas /> : abaOk === "est" ? <Estoque venda={abaInicial === "venda"} /> : <Impostos />}
    </View>
  );
}
