import { useCallback, useMemo, useRef, useState } from "react";
import { ActivityIndicator, Pressable, Share, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import AsyncStorage from "@react-native-async-storage/async-storage";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { LeitorCodigo } from "@/src/components/pdv/LeitorCodigo";
import { CaixaPainel } from "@/src/components/pdv/CaixaPainel";
import { VendaAcoes } from "@/src/components/pdv/VendaAcoes";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { Dica } from "@/src/components/ui/Dica";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "@/src/components/office/crm/estilo";
import { enfileirar, onSincronizou, semRede, SyncStatusBanner } from "@/src/utils/filaOffline";
import { parseNum } from "@/src/utils/numero";
import { useEffect } from "react";

const num = (t: string) => parseNum(t);
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
const FORMAS: [string, string][] = [["dinheiro", "Dinheiro"], ["pix", "Pix"], ["credito", "Crédito"], ["debito", "Débito"], ["crediario", "Crediário"]];
type Linha = { item_id: string; nome: string; preco: number; qtd: number; unidade: string; oferta?: boolean; cheio?: number; lp?: { leve: number; pague: number } | null };
// leve N pague M: a cada N unidades inteiras, N-M saem de graça (o servidor calcula igual)
const gratis = (l: Linha) => (l.lp ? Math.floor(l.qtd / l.lp.leve) * (l.lp.leve - l.lp.pague) : 0);
const sub = (l: Linha) => Math.round(l.preco * (l.qtd - gratis(l)) * 100) / 100;
/** Combos completos no carrinho (mesma regra do servidor): maior economia primeiro, quantas vezes couberem. */
function linhasCombo(cart: Linha[], combos: any[]) {
  const saldo: Record<string, number> = {}, preco: Record<string, number> = {};
  cart.forEach((l) => { saldo[l.item_id] = (saldo[l.item_id] || 0) + l.qtd - gratis(l); preco[l.item_id] = l.preco; });
  const cs = combos.filter((c) => c.ativo && c.itens.every((x: any) => x.item_id in saldo))
    .map((c) => ({ ...c, eco: Math.round((c.itens.reduce((t: number, x: any) => t + (preco[x.item_id] || 0) * x.qtd, 0) - c.preco) * 100) / 100 }))
    .sort((a, b) => b.eco - a.eco);
  const out: { nome: string; n: number; valor: number }[] = [];
  for (const c of cs) {
    if (c.eco <= 0) continue;
    const n = Math.min(...c.itens.map((x: any) => Math.floor(saldo[x.item_id] / x.qtd)));
    if (n <= 0) continue;
    c.itens.forEach((x: any) => { saldo[x.item_id] -= n * x.qtd; });
    out.push({ nome: c.nome, n, valor: Math.round(c.eco * n * 100) / 100 });
  }
  return out;
}

/** PDV (frente de caixa): leitor de código (câmera, USB ou Bluetooth), carrinho, desconto, vários pagamentos, troco e comprovante pelo WhatsApp. */
export default function Pdv() {
  const router = useRouter();
  const [caixa, setCaixa] = useState<any>(undefined);
  const [cat, setCat] = useState<any[]>([]);
  const [busca, setBusca] = useState("");
  const [cart, setCart] = useState<Linha[]>([]);
  const [desc, setDesc] = useState("");
  const [descPct, setDescPct] = useState(false);
  const [pags, setPags] = useState<{ forma: string; valor: string }[]>([{ forma: "dinheiro", valor: "" }]);
  const [clientes, setClientes] = useState<any[]>([]);
  const [cli, setCli] = useState<any>(null);
  const [buscaCli, setBuscaCli] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [fim, setFim] = useState<any>(null);
  const [osProntas, setOsProntas] = useState<any[]>([]);
  const [osSel, setOsSel] = useState<any>(null);
  const [combos, setCombos] = useState<any[]>([]);  // OS concluída trazida para o caixa: serviço + peças
  const pend = useRef<string>(uid());  // código da venda em andamento: reenviar não duplica
  const carregar = useCallback(() => {
    api<any>("/office/pdv/caixa").then((r) => { setCaixa(r.caixa); AsyncStorage.setItem("pdv_caixa", JSON.stringify(r.caixa)).catch(() => {}); })
      .catch((e) => (semRede(e) ? AsyncStorage.getItem("pdv_caixa").then((v) => setCaixa(v ? JSON.parse(v) : null)) : (setCaixa(null), setMsg({ ok: false, t: msgErro(e) }))));  // sem internet: segue com o caixa guardado
    api<any>("/office/os?status=realizada").then((r) => setOsProntas(r.os || [])).catch(() => {});
    api<any>("/office/gestao/combos").then((r) => { setCombos(r.combos || []); AsyncStorage.setItem("pdv_combos", JSON.stringify(r.combos || [])).catch(() => {}); })
      .catch(() => AsyncStorage.getItem("pdv_combos").then((v) => v && setCombos(JSON.parse(v))).catch(() => {}));
    api<any>("/office/gestao/estoque").then((r) => { setCat(r.itens || []); AsyncStorage.setItem("pdv_catalogo", JSON.stringify(r.itens || [])).catch(() => {}); })
      .catch(() => AsyncStorage.getItem("pdv_catalogo").then((v) => v && setCat(JSON.parse(v))).catch(() => {}));  // sem internet: usa o catálogo guardado
  }, []);
  useFocusEffect(carregar);
  useEffect(() => onSincronizou(carregar), [carregar]);  // fila enviada: atualiza caixa, catálogo e OS
  const add = (i: any) => {
    setFim(null); setMsg(null);
    setCart((c) => { const k = c.findIndex((x) => x.item_id === i.item_id); if (k >= 0) { const n = [...c]; n[k] = { ...n[k], qtd: n[k].qtd + 1 }; return n; } return [...c, { item_id: i.item_id, nome: i.nome, preco: Number(i.preco_vigente ?? i.preco ?? 0), qtd: 1, unidade: i.unidade || "un", oferta: !!i.em_oferta, cheio: Number(i.preco || 0), lp: i.leve_pague || null }]; });  // oferta válida: o caixa já usa o preço promocional
  };
  const porCodigo = (codigo: string) => {
    const c = codigo.trim();
    if (!c) return;
    const i = cat.find((x) => x.codigo_barras === c || x.sku === c || x.item_id === c);
    if (i) { add(i); setBusca(""); return; }
    api<any>(`/office/pdv/produto?codigo=${encodeURIComponent(c)}`).then((r) => { add(r.item); setBusca(""); }).catch((e) => setMsg({ ok: false, t: msgErro(e) }));
  };
  const achados = useMemo(() => { const q = busca.trim().toLowerCase(); return q.length < 2 ? [] : cat.filter((i) => i.nome.toLowerCase().includes(q) || (i.sku || "").toLowerCase() === q).slice(0, 8); }, [busca, cat]);
  const importarOs = (o: any) => {
    setFim(null); setMsg(null); setOsSel(o);
    setCart((o.pecas || []).map((p: any) => ({ item_id: p.item_id, nome: p.nome, preco: p.preco, qtd: p.qtd, unidade: "un" })));
  };
  const cmb = useMemo(() => linhasCombo(cart, combos), [cart, combos]);
  const bruto = Math.round((cart.reduce((t, l) => t + sub(l), 0) - cmb.reduce((t, c) => t + c.valor, 0) + (osSel ? Number(osSel.valor || 0) : 0)) * 100) / 100;
  const desconto = Math.min(bruto, descPct ? Math.round(bruto * num(desc)) / 100 : num(desc));
  const total = Math.round((bruto - desconto) * 100) / 100;
  const pago = pags.reduce((t, p) => t + num(p.valor), 0);
  const falta = Math.max(0, Math.round((total - pago) * 100) / 100);
  const troco = Math.max(0, Math.round((pago - total) * 100) / 100);
  const temCred = pags.some((p) => p.forma === "crediario");
  const semValor = pags.length > 1 && falta > 0;  // várias formas: os valores precisam fechar o total
  const qtd = (k: number, d: number) => setCart((c) => c.flatMap((l, i) => (i !== k ? [l] : l.qtd + d > 0 ? [{ ...l, qtd: l.qtd + d }] : [])));
  const finalizar = async () => {
    setBusy(true); setMsg(null);
    const pg = pags.filter((p) => num(p.valor) > 0).map((p) => ({ forma: p.forma, valor: num(p.valor) }));
    if (pags.length === 1 && !num(pags[0].valor)) pg.push({ forma: pags[0].forma, valor: total });  // vazio = total, só com uma forma de pagamento
    const corpo = { client_uuid: pend.current, itens: cart.map((l) => ({ item_id: l.item_id, qtd: l.qtd })), desconto, pagamentos: pg, client_id: temCred ? cli?.client_id : null, os_id: osSel?.os_id || null };
    const limpar = () => { setCart([]); setDesc(""); setPags([{ forma: "dinheiro", valor: "" }]); setCli(null); setOsSel(null); pend.current = uid(); };
    try {
      const r = await api<any>("/office/pdv/vendas", { method: "POST", body: JSON.stringify(corpo) });
      setFim(r); limpar(); carregar();
    } catch (e) {
      if (semRede(e)) {  // sem internet: a venda fica no celular e vai sozinha quando a conexão voltar (o mesmo código não duplica)
        await enfileirar("venda", "/office/pdv/vendas", corpo);
        const linhas = [...cart.map((l) => `${l.qtd} x ${l.nome}${gratis(l) ? ` (${gratis(l)} grátis)` : ""} — ${money(sub(l))}`), ...(osSel ? [`Serviço OS nº ${osSel.numero} — ${money(osSel.valor)}`] : [])];
        setFim({ numero: "(offline)", total, troco, offline: true, comprovante: `Comprovante de venda (aguardando sincronizar)\n${linhas.join("\n")}\nTotal: ${money(total)}${troco ? `\nTroco: ${money(troco)}` : ""}` });
        if (osSel) setOsProntas((l) => l.filter((x) => x.os_id !== osSel.os_id));  // não importa a mesma OS duas vezes
        limpar();
      } else setMsg({ ok: false, t: msgErro(e, "A venda não foi registrada. Toque de novo: ela não será duplicada.") });
    }
    finally { setBusy(false); }
  };
  const abrirClientes = () => { if (!clientes.length) api<any>("/office/clients").then((r) => setClientes(r.clients || r.clientes || r || [])).catch(() => {}); };
  if (caixa === undefined) return <View style={s.root}><ScreenHeader title="PDV · Frente de caixa" /><ActivityIndicator color={colors.brandPrimary} style={{ marginTop: spacing.xl }} /></View>;
  return (
    <View style={s.root}>
      <ScreenHeader title="PDV · Frente de caixa" acao={{ texto: "Vendas", icone: "receipt-text-outline", testID: "pdv-vendas-dia", onPress: () => router.push("/pdv-vendas" as any) }} />
      <KeyboardAwareScrollView contentContainerStyle={s.body} keyboardShouldPersistTaps="handled" bottomOffset={24}>
        <SyncStatusBanner />
        {!caixa ? <Dica rotulo="Como usar o caixa" testID="pdv-dica" t="1) Abra o caixa com o troco do dia. 2) Leia o código de barras pela câmera, pelo leitor USB/Bluetooth ou digite. 3) Escolha a forma de pagamento; em dinheiro o app calcula o troco. Sem internet, a venda fica guardada e sobe sozinha quando a conexão voltar. Sangria e fechamento conferem o caixa por forma de pagamento. A venda baixa o estoque e entra no Financeiro." /> : null}
        {!caixa ? <CaixaPainel caixa={caixa} onMudou={(c) => setCaixa(c)} /> : null}
        {fim ? (
          <View style={[s.card, { borderColor: colors.success }]} testID="pdv-venda-ok">
            <Text style={s.h}>{fim.offline ? "Venda guardada sem internet" : `Venda nº ${fim.numero} registrada`} · {money(fim.total)}</Text>
            {fim.offline ? <Text style={s.warn}>Ela vai para o servidor sozinha quando a internet voltar (estoque, caixa e financeiro).</Text> : null}
            {fim.troco ? <Text style={[s.h, { color: colors.success }]} testID="pdv-troco-final">Troco: {money(fim.troco)}</Text> : null}
            {(fim.alertas || []).map((a: string) => <Text key={a} style={s.warn}>{a}</Text>)}
            <Pressable testID="pdv-compartilhar" onPress={() => Share.share({ message: fim.comprovante }).catch(() => {})} style={s.btn}>
              <MaterialCommunityIcons name="share-variant" size={20} color={colors.brandPrimary} /><Text style={s.btnT}>Compartilhar comprovante</Text>
            </Pressable>
            {fim.offline ? null : <VendaAcoes venda={fim} comprovante={fim.comprovante} onMudou={carregar} />}
          </View>
        ) : null}
        {caixa ? (<>
          {osProntas.length && !osSel ? (
            <View style={s.card} testID="pdv-os-prontas">
              <Text style={s.h}>Importar OS concluída</Text>
              {osProntas.map((o) => (
                <Pressable key={o.os_id} testID={`pdv-os-${o.os_id}`} onPress={() => importarOs(o)} style={s.item}>
                  <Text style={[s.t, { flex: 1 }]} numberOfLines={2}>Nº {o.numero} · {o.cliente} · {o.func_nome}</Text><Text style={s.p}>{money(Number(o.valor || 0) + Number(o.total_pecas || 0))}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}
          {osSel ? (
            <View style={[s.card, { borderColor: colors.brandPrimary }]} testID="pdv-os-sel">
              <Text style={s.t}>OS nº {osSel.numero} · {osSel.cliente}: serviço {money(osSel.valor)} + peças no carrinho</Text>
              <Pressable testID="pdv-os-tirar" onPress={() => { setOsSel(null); setCart([]); }} style={s.btn}><Text style={s.btnT}>Tirar a OS do caixa</Text></Pressable>
            </View>
          ) : null}
          <LeitorCodigo onLer={porCodigo} testID="pdv-leitor" />
          <TextInput testID="pdv-busca" style={s.in} value={busca} onChangeText={setBusca} onSubmitEditing={() => (achados.length === 1 ? (add(achados[0]), setBusca("")) : porCodigo(busca))}
            placeholder="Código de barras, SKU ou nome do produto" placeholderTextColor={colors.muted} autoFocus returnKeyType="search" blurOnSubmit={false} />
          {achados.map((i) => (
            <Pressable key={i.item_id} testID={`pdv-achado-${i.item_id}`} onPress={() => { add(i); setBusca(""); }} style={s.item}>
              <Text style={[s.t, { flex: 1 }]}>{i.nome}</Text><Text style={[s.p, i.em_oferta && { color: colors.success, fontWeight: "800" }]}>{i.em_oferta ? `🏷 ${money(i.preco_vigente)} (de ${money(i.preco)})` : money(i.preco)} · saldo {i.saldo}</Text>
            </Pressable>
          ))}
          {!cat.length ? <Pressable onPress={() => router.push("/escritorio" as any)}><Text style={s.p}>Nenhum produto no estoque ainda. Cadastre em Início → Financeiro → Estoque (com o código de barras).</Text></Pressable> : null}
          <View style={s.card} testID="pdv-carrinho">
            <Text style={s.h}>Carrinho</Text>
            {osSel && Number(osSel.valor) ? <Text style={s.t}>Serviço OS nº {osSel.numero} · {money(osSel.valor)}</Text> : null}
            {!cart.length && !osSel ? <Text style={s.p}>Leia um código ou busque o produto para começar.</Text> : cart.map((l, k) => (
              <View key={l.item_id} style={s.linha} testID={`pdv-linha-${l.item_id}`}>
                <View style={{ flex: 1, minWidth: 0 }}><Text style={s.t} numberOfLines={2}>{l.nome}</Text><Text style={[s.p, l.oferta && { color: colors.success, fontWeight: "700" }]} testID="pdv-linha-preco">{l.oferta ? `🏷 Oferta ${money(l.preco)} (de ${money(l.cheio || 0)})` : money(l.preco)} / {l.unidade} · {money(sub(l))}</Text>{l.lp ? <Text style={[s.p, { color: colors.success, fontWeight: "700" }]} testID="pdv-linha-lp">🎁 Leve {l.lp.leve} pague {l.lp.pague}{gratis(l) ? ` · ${gratis(l)} grátis` : ` · faltam ${l.lp.leve - (l.qtd % l.lp.leve)} para ganhar`}</Text> : null}</View>
                <Pressable testID={`pdv-menos-${l.item_id}`} onPress={() => qtd(k, -1)} style={s.qb} accessibilityLabel="Menos um"><Text style={s.qbT}>−</Text></Pressable>
                <Text style={[s.t, { minWidth: 28, textAlign: "center" }]} testID={`pdv-qtd-${l.item_id}`}>{l.qtd}</Text>
                <Pressable testID={`pdv-mais-${l.item_id}`} onPress={() => qtd(k, 1)} style={s.qb} accessibilityLabel="Mais um"><Text style={s.qbT}>+</Text></Pressable>
              </View>
            ))}
            {cmb.map((c) => <Text key={c.nome} style={[s.p, { color: colors.success, fontWeight: "800" }]} testID="pdv-combo">🧺 Combo {c.nome}{c.n > 1 ? ` (${c.n}×)` : ""}: − {money(c.valor)}</Text>)}
            {cart.length || osSel ? (<>
              <Text style={s.p}>Desconto (opcional) em:</Text>
              <View style={s.row}>
                <TextInput testID="pdv-desconto" style={[s.in, { flex: 1 }]} value={desc} onChangeText={setDesc} placeholder={descPct ? "Ex.: 10 (%)" : "Ex.: 5,00 (R$)"} keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
                <Pressable testID="pdv-desc-tipo" onPress={() => setDescPct(!descPct)} style={s.btn} accessibilityLabel={descPct ? "Desconto em porcentagem; tocar para reais" : "Desconto em reais; tocar para porcentagem"}>
                  <Text style={s.btnT}>{descPct ? "% ⇄ R$" : "R$ ⇄ %"}</Text>
                </Pressable>
              </View>
              <Text style={s.total} testID="pdv-total">Total {money(total)}{desconto ? ` (desconto ${money(desconto)})` : ""}</Text>
            </>) : null}
          </View>
          {cart.length || osSel ? (
            <View style={s.card} testID="pdv-pagamento">
              <Text style={s.h}>Pagamento</Text>
              {pags.map((p, k) => (
                <View key={k} style={{ gap: spacing.xs }}>
                  <View style={s.row}>
                    {FORMAS.map(([f, t]) => (
                      <Pressable key={f} testID={`pdv-pag-${k}-${f}`} onPress={() => setPags(pags.map((x, i) => (i === k ? { ...x, forma: f } : x)))} style={[s.chip, p.forma === f && s.chipOn]}>
                        <Text style={[s.chipT, p.forma === f && s.chipTOn]}>{t}</Text>
                      </Pressable>
                    ))}
                  </View>
                  <TextInput testID={`pdv-pag-${k}-valor`} style={s.in} value={p.valor} onChangeText={(v) => setPags(pags.map((x, i) => (i === k ? { ...x, valor: v } : x)))}
                    placeholder={pags.length === 1 ? `Valor recebido (vazio = ${money(total)})` : "Valor"} keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
                </View>
              ))}
              {pags.length < 4 ? <Pressable testID="pdv-pag-add" onPress={() => setPags([...pags, { forma: FORMAS.map(([f]) => f).find((f) => !pags.some((p) => p.forma === f)) || "pix", valor: falta ? String(falta).replace(".", ",") : "" }])} style={s.btn}><Text style={s.btnT}>+ Outra forma de pagamento</Text></Pressable> : null}
              {temCred ? (
                <View style={{ gap: spacing.xs }} testID="pdv-crediario">
                  <Text style={s.p}>Crediário: escolha quem vai pagar depois (vence em 30 dias, fica em “a receber”).</Text>
                  {cli ? <Text style={s.t}>Cliente: {cli.name}</Text> : null}
                  <TextInput testID="pdv-cli-busca" style={s.in} value={buscaCli} onFocus={abrirClientes} onChangeText={setBuscaCli} placeholder="Buscar cliente" placeholderTextColor={colors.muted} />
                  {buscaCli.length >= 2 ? clientes.filter((c) => (c.name || "").toLowerCase().includes(buscaCli.toLowerCase())).slice(0, 5).map((c) => (
                    <Pressable key={c.client_id} testID={`pdv-cli-${c.client_id}`} onPress={() => { setCli(c); setBuscaCli(""); }} style={s.item}><Text style={s.t}>{c.name}</Text></Pressable>
                  )) : null}
                </View>
              ) : null}
              {pago > 0 && falta > 0 ? <Text style={s.warn} testID="pdv-falta">Faltam {money(falta)}</Text> : null}
              {troco > 0 ? <Text style={[s.total, { color: colors.success }]} testID="pdv-troco">Troco {money(troco)}</Text> : null}
              <Pressable testID="pdv-finalizar" disabled={busy || (pago > 0 && falta > 0) || semValor || (temCred && !cli)} onPress={finalizar}
                style={[s.btnOn, (busy || (pago > 0 && falta > 0) || semValor || (temCred && !cli)) && { opacity: 0.5 }]} accessibilityRole="button">
                {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnOnT}>Finalizar venda · {money(total)}</Text>}
              </Pressable>
            </View>
          ) : null}
        </>) : null}
        {msg ? <Text style={msg.ok ? s.ok : s.err} testID="pdv-msg">{msg.t}</Text> : null}
        {caixa ? (<>
          <CaixaPainel caixa={caixa} onMudou={(c) => setCaixa(c)} />
          <Dica rotulo="Como usar o caixa" testID="pdv-dica" t="Leia o código de barras pela câmera, pelo leitor USB/Bluetooth ou digite. Escolha a forma de pagamento; em dinheiro o app calcula o troco. Sem internet, a venda fica guardada e sobe sozinha quando a conexão voltar. Sangria, suprimento e fechamento ficam no painel do caixa, logo acima. A venda baixa o estoque e entra no Financeiro." />
        </>) : null}
      </KeyboardAwareScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl * 2, maxWidth: "100%", width: "100%", alignSelf: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.divider, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  total: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "right" },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.divider, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  item: { minHeight: 48, flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.xs, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.divider },
  qb: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceSecondary },
  qbT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  row: { flexDirection: "row", gap: spacing.xs, flexWrap: "wrap", alignItems: "center" },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.divider, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  chipTOn: { color: colors.onBrandPrimary },
  btn: { minHeight: 48, flexDirection: "row", gap: spacing.xs, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  btnOn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
  warn: { fontSize: fontSize.sm, color: colors.warning, fontWeight: "700" },
});
