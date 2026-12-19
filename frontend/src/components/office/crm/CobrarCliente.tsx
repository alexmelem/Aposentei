import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Image, Linking, Pressable, Text, TextInput, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { colors } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { compartilhar } from "@/src/utils/compartilhar";
import { cs, money } from "./estilo";

const FORMAS: [string, string][] = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];
const TIPOS: [string, string][] = [["avulsa", "Avulsa"], ["parcelada", "Parcelada"], ["mensal", "Mensal"]];
const PAGO = ["RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"];
const situacao = (st: string) => (PAGO.includes(st) ? ["Paga", colors.success] : st === "OVERDUE" ? ["Vencida", colors.error] : st === "DELETED" ? ["Cancelada", colors.muted] : ["Em aberto", colors.warning]);
const dt = (iso?: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");
const amanha = () => { const d = new Date(Date.now() + 864e5); return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`; };
const isoDe = (br: string) => { const m = br.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
const numero = (v: string) => Number(v.replace(/\./g, "").replace(",", ".")) || 0;

function Chips({ itens, valor, set, id }: { itens: [string, string][]; valor: string; set: (v: string) => void; id: string }) {
  return (
    <View style={[cs.row, { flexWrap: "wrap" }]}>
      {itens.map(([k, t]) => (
        <Pressable key={k} testID={`${id}-${k}`} onPress={() => set(k)} accessibilityRole="radio" accessibilityState={{ checked: valor === k }} aria-checked={valor === k} style={[cs.chip, valor === k && cs.chipOn]}>
          <Text style={[cs.chipT, valor === k && cs.chipTOn]}>{t}</Text>
        </Pressable>
      ))}
    </View>
  );
}

/** Cobrar o cliente cadastrado: avulsa, parcelada ou mensal, pela Conta Digital ou pela conta Asaas própria. Vira conta a receber, com lembrete e baixa sozinha. */
export function CobrarCliente({ clientId }: { clientId: string }) {
  const [op, setOp] = useState<any>(null);
  const [lista, setLista] = useState<any>(null);
  const [aberto, setAberto] = useState(false);
  const [f, setF] = useState({ conta: "", tipo: "avulsa", forma: "PIX", valor: "", venc: amanha(), parcelas: "3", descricao: "", doc: "" });
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [feita, setFeita] = useState<any>(null);
  const [copiado, setCopiado] = useState("");
  const set = (k: string) => (v: string) => setF((x) => ({ ...x, [k]: v }));
  const load = useCallback(() => {
    api<any>(`/office/cobrancas?client_id=${clientId}`).then(setLista).catch(() => setLista({ cobrancas: [], assinaturas: [] }));
  }, [clientId]);
  useEffect(() => {
    api<any>("/office/cobrancas/opcoes").then((o) => { setOp(o); setF((x) => ({ ...x, conta: o.digital ? "digital" : o.propria ? "propria" : "" })); }).catch(() => setOp({ semAcesso: true }));
    load();
  }, [load]);
  if (!op || !lista) return <ActivityIndicator color={colors.brandPrimary} />;
  if (op.semAcesso) return null;
  const contas: [string, string][] = [...(op.digital ? [["digital", "Conta Digital"] as [string, string]] : []), ...(op.propria ? [["propria", "Minha conta Asaas"] as [string, string]] : [])];
  const gerar = async () => {
    setErr(""); setFeita(null);
    const valor = numero(f.valor), venc = isoDe(f.venc);
    if (valor < 5) return setErr("Informe o valor (mínimo R$ 5,00).");
    if (!venc) return setErr("Informe o vencimento no formato dd/mm/aaaa.");
    const n = Number(f.parcelas) || 0;
    if (f.tipo === "parcelada" && (n < 2 || n > 24)) return setErr("Parcele em 2 a 24 vezes.");
    if (f.tipo === "parcelada" && valor / n < 5) return setErr("Cada parcela precisa ser de pelo menos R$ 5,00.");
    setBusy("gerar");
    try {
      const r = await api<any>("/office/cobrancas", { method: "POST", body: JSON.stringify({ client_id: clientId, conta: f.conta, tipo: f.tipo, forma: f.forma, valor, vencimento: venc,
        parcelas: f.tipo === "parcelada" ? Number(f.parcelas) || 0 : 1, descricao: f.descricao, cpfCnpj: f.doc }) });
      setFeita(r); setAberto(false); load();
    } catch (e) { setErr(msgErro(e, "Não foi possível gerar a cobrança agora.")); } finally { setBusy(""); }
  };
  const cancelar = async (url: string, id: string) => {
    setBusy(id); setErr("");
    try { await api(url, { method: "DELETE" }); load(); } catch (e) { setErr(msgErro(e, "Não foi possível cancelar agora.")); } finally { setBusy(""); }
  };
  const copiar = async (txt: string, id: string) => { await Clipboard.setStringAsync(txt); setCopiado(id); };
  const temTaxa = op.taxa_pct > 0 && !op.sandbox_plataforma && !(f.conta === "propria" && op.propria_sandbox);
  const ativas = lista.assinaturas.filter((a: any) => a.status === "ATIVA");
  const parc = f.tipo === "parcelada" && numero(f.valor) && Number(f.parcelas) ? numero(f.valor) / Number(f.parcelas) : 0;
  return (
    <View style={cs.card} testID="cob-cliente">
      <Text style={cs.label}>Cobranças</Text>
      {!contas.length ? <Text style={cs.p} testID="cob-sem-conta">Para cobrar este cliente, abra a Conta Digital ou ligue a conta Asaas do escritório no Financeiro.</Text> : (<>
        <Text style={cs.p}>Cada cobrança entra no Financeiro como conta a receber. O cliente recebe o lembrete no WhatsApp um dia antes do vencimento, o recibo quando pagar e, se não pagar, o Pix ou boleto de novo três dias depois. A conta é baixada sozinha quando ele pagar.{temTaxa ? ` Taxa da plataforma: ${String(op.taxa_pct).replace(".", ",")}% de cada cobrança paga.` : ""}</Text>
        {feita ? (
          <View style={{ gap: 6 }} testID="cob-feita">
            <Text style={[cs.p, { color: colors.success, fontWeight: "700" }]}>{feita.criadas > 1 ? `${feita.criadas} cobranças criadas.` : "Cobrança criada."} Primeira: {money(feita.primeira.valor)}, vence {dt(feita.primeira.vencimento)}.</Text>
            {feita.primeira.imagem ? <Image source={{ uri: `data:image/png;base64,${feita.primeira.imagem}` }} style={{ width: 160, height: 160, alignSelf: "center" }} accessibilityLabel="QR Code Pix" /> : null}
            <View style={[cs.row, { flexWrap: "wrap" }]}>
              {feita.primeira.copia_cola || feita.primeira.linha ? <Pressable testID="cob-feita-copiar" onPress={() => copiar(feita.primeira.copia_cola || feita.primeira.linha, "feita")} style={cs.chip}>
                <Text style={cs.chipT}>{copiado === "feita" ? "Copiado" : feita.primeira.copia_cola ? "Copiar Pix" : "Copiar linha"}</Text></Pressable> : null}
              {feita.primeira.link ? <Pressable testID="cob-feita-enviar" onPress={() => compartilhar(`Pagamento: ${feita.primeira.link}`, "Cobrança")} style={cs.chip}><Text style={cs.chipT}>Enviar link</Text></Pressable> : null}
            </View>
          </View>
        ) : null}
        {!aberto ? <Pressable testID="cob-nova" onPress={() => { setAberto(true); setFeita(null); }} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>Nova cobrança</Text></Pressable> : (
          <View style={{ gap: 6 }} testID="cob-form">
            {contas.length > 1 ? <><Text style={cs.label}>Receber na</Text><Chips id="cob-conta" itens={contas} valor={f.conta} set={set("conta")} /></> : null}
            {f.conta === "propria" && op.propria_sandbox ? <Text style={cs.p}>A sua conta Asaas está em modo de teste: não há taxa da plataforma e nenhum dinheiro de verdade.</Text> : null}
            <Text style={cs.label}>Tipo</Text>
            <Chips id="cob-tipo" itens={TIPOS} valor={f.tipo} set={set("tipo")} />
            <Text style={cs.label}>Forma de pagamento</Text>
            <Chips id="cob-forma" itens={FORMAS} valor={f.forma} set={set("forma")} />
            <TextInput testID="cob-valor" value={f.valor} onChangeText={set("valor")} keyboardType="decimal-pad" style={cs.input} placeholderTextColor={colors.muted}
              placeholder={f.tipo === "parcelada" ? "Valor total (R$)" : f.tipo === "mensal" ? "Valor da mensalidade (R$)" : "Valor (R$)"} />
            {f.tipo === "parcelada" ? (<>
              <TextInput testID="cob-parcelas" value={f.parcelas} onChangeText={set("parcelas")} keyboardType="number-pad" style={cs.input} placeholder="Número de parcelas (2 a 24)" placeholderTextColor={colors.muted} />
              {parc ? <Text style={cs.p}>{f.parcelas}x de {money(parc)}, uma por mês.</Text> : null}
            </>) : null}
            <TextInput testID="cob-venc" value={f.venc} onChangeText={set("venc")} keyboardType="number-pad" style={cs.input} placeholderTextColor={colors.muted}
              placeholder={f.tipo === "avulsa" ? "Vencimento (dd/mm/aaaa)" : "Primeiro vencimento (dd/mm/aaaa)"} />
            {f.tipo === "mensal" ? <Text style={cs.p}>A cobrança se repete todo mês nesse dia, até você cancelar.</Text> : null}
            <TextInput testID="cob-desc" value={f.descricao} onChangeText={set("descricao")} style={cs.input} placeholder="Descrição (ex.: Honorários)" placeholderTextColor={colors.muted} />
            <TextInput testID="cob-doc" value={f.doc} onChangeText={set("doc")} keyboardType="number-pad" style={cs.input} placeholder="CPF/CNPJ (se não estiver no cadastro)" placeholderTextColor={colors.muted} />
            {err ? <Text style={cs.err} testID="cob-erro">{err}</Text> : null}
            <View style={cs.row}>
              <Pressable testID="cob-gerar" disabled={!!busy} onPress={gerar} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>{busy === "gerar" ? "Gerando…" : "Gerar cobrança"}</Text></Pressable>
              <Pressable testID="cob-cancelar-form" onPress={() => { setAberto(false); setErr(""); }} style={cs.chip}><Text style={cs.chipT}>Cancelar</Text></Pressable>
            </View>
          </View>
        )}
      </>)}
      {!aberto && err ? <Text style={cs.err} testID="cob-erro-lista">{err}</Text> : null}
      {ativas.map((a: any) => (
        <View key={a.assin_id} style={{ gap: 4, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 8 }} testID={`cob-assin-${a.assin_id}`}>
          <Text style={cs.p}><Text style={{ fontWeight: "700", color: colors.onSurface }}>Mensalidade {money(a.valor)}</Text> · {a.descricao} · {a.conta === "propria" ? "minha conta Asaas" : "Conta Digital"}</Text>
          <Pressable testID={`cob-assin-cancelar-${a.assin_id}`} disabled={!!busy} onPress={() => cancelar(`/office/cobrancas/assinaturas/${a.assin_id}`, a.assin_id)} style={cs.chip}>
            <Text style={cs.chipT}>{busy === a.assin_id ? "Cancelando…" : "Cancelar mensalidade"}</Text>
          </Pressable>
        </View>
      ))}
      {lista.cobrancas.map((c: any) => { const [rot, cor] = situacao(c.status); const cod = c.copia_cola || c.linha; return (
        <View key={c.asaas_id} style={{ gap: 4, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 8 }} testID={`cob-item-${c.asaas_id}`}>
          <View style={[cs.row, { justifyContent: "space-between" }]}>
            <Text style={[cs.p, { flex: 1, color: colors.onSurface, fontWeight: "700" }]}>{c.descricao} · {money(c.valor)}</Text>
            <Text style={[cs.p, { color: cor, fontWeight: "700" }]}>{rot}</Text>
          </View>
          <Text style={cs.p}>Vence {dt(c.vencimento)} · {c.forma === "PIX" ? "Pix" : c.forma === "BOLETO" ? "Boleto" : "Cartão"} · {c.conta === "propria" ? "minha conta Asaas" : "Conta Digital"}{c.lembrete_status === "enviado" ? " · lembrete enviado" : ""}{c.vencida_status === "enviado" ? " · reenviada após o vencimento" : ""}{c.recibo_status === "enviado" ? " · recibo enviado" : ""}</Text>
          {!PAGO.includes(c.status) && c.status !== "DELETED" ? (
            <View style={[cs.row, { flexWrap: "wrap" }]}>
              {cod ? <Pressable testID={`cob-copiar-${c.asaas_id}`} onPress={() => copiar(cod, c.asaas_id)} style={cs.chip}><Text style={cs.chipT}>{copiado === c.asaas_id ? "Copiado" : c.copia_cola ? "Copiar Pix" : "Copiar linha"}</Text></Pressable> : null}
              {c.link ? <Pressable testID={`cob-enviar-${c.asaas_id}`} onPress={() => compartilhar(`Pagamento: ${c.link}`, "Cobrança")} style={cs.chip}><Text style={cs.chipT}>Enviar link</Text></Pressable> : null}
              {c.pdf ? <Pressable testID={`cob-pdf-${c.asaas_id}`} onPress={() => Linking.openURL(c.pdf)} style={cs.chip}><Text style={cs.chipT}>Boleto PDF</Text></Pressable> : null}
              {!c.assinatura ? <Pressable testID={`cob-cancelar-${c.asaas_id}`} disabled={!!busy} onPress={() => cancelar(`/office/cobrancas/${c.asaas_id}`, c.asaas_id)} style={cs.chip}>
                <Text style={cs.chipT}>{busy === c.asaas_id ? "Cancelando…" : "Cancelar"}</Text></Pressable> : null}
            </View>
          ) : null}
        </View>); })}
    </View>
  );
}
