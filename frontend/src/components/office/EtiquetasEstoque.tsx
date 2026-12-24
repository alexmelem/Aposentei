import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, Text, TextInput, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { colors, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { cs } from "./crm/estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { Lampada } from "@/src/components/planejamento/PlanAjuda";
import { bluetoothDisponivel, imprimirTspl, procurarImpressoras, type Impressora } from "@/src/utils/etiquetaBluetooth";

const TAMS: [string, string][] = [["50x30", "50 × 30 mm"], ["40x25", "40 × 25 mm"], ["60x40", "60 × 40 mm"], ["100x50", "100 × 50 mm"]];
const CHAVE_IMP = "etiquetadora_bt";

/** Etiquetas: PDF (qualquer etiquetadora) ou direto na etiquetadora Bluetooth (TSPL, só no app instalado). Também etiqueta promocional. */
export function EtiquetasEstoque({ itens }: { itens: any[] }) {
  const [sel, setSel] = useState<string[]>([]);
  const [qtd, setQtd] = useState("1");
  const [tam, setTam] = useState("50x30");
  const [preco, setPreco] = useState(true);
  const [promo, setPromo] = useState(false);
  const [aberto, setAberto] = useState(false);
  const [imps, setImps] = useState<Impressora[] | null>(null);
  const [bt, setBt] = useState<{ busy?: boolean; t?: string; ok?: boolean } | null>(null);
  const hojeBR = (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; })();
  const comPromo = itens.filter((i) => i.preco_promo && i.promo_ate && i.promo_ate >= hojeBR);  // só ofertas ainda válidas
  const q = Math.max(1, Number(qtd) || 1);
  const params = () => `ids=${sel.join(",")}&qtd=${q}&tam=${tam}&preco=${preco}&promo=${promo}`;
  const imprimir = async () => {
    const t = encodeURIComponent((await getToken()) || "");
    Linking.openURL(`${API_URL}/api/office/gestao/estoque/etiquetas.pdf?${params()}&token=${t}`);
  };
  const enviarBt = async (imp: Impressora) => {
    setBt({ busy: true, t: `Enviando para ${imp.nome}…` });
    try {
      const r = await fetch(`${API_URL}/api/office/gestao/estoque/etiquetas.tspl?${params()}`, { headers: { Authorization: `Bearer ${(await getToken()) || ""}` } });
      if (!r.ok) throw new Error("tspl");
      await imprimirTspl(imp.id, await r.text());
      await AsyncStorage.setItem(CHAVE_IMP, JSON.stringify(imp));
      setBt({ ok: true, t: `Etiquetas enviadas para ${imp.nome}.` });
    } catch {
      setBt({ ok: false, t: "Não foi possível imprimir. Confira se a etiquetadora está ligada, perto do celular e no modo TSPL, ou use o PDF." });
    }
  };
  const bluetooth = async () => {
    const salva = await AsyncStorage.getItem(CHAVE_IMP).catch(() => null);
    if (salva) { enviarBt(JSON.parse(salva)); return; }
    procurar();
  };
  const procurar = async () => {
    setImps([]); setBt({ busy: true, t: "Procurando etiquetadoras por perto…" });
    try { await procurarImpressoras((i) => setImps((l) => [...(l || []), i])); setBt(null); }
    catch (e: any) { setBt({ ok: false, t: String(e?.message) === "permissao_negada" ? "Permita o Bluetooth para achar a etiquetadora (Configurações do celular)." : "Ligue o Bluetooth do celular e tente de novo." }); }
  };
  if (!itens.length) return null;
  if (!aberto) return <Pressable testID="gest-etq-abrir" onPress={() => setAberto(true)} style={[cs.chip, { alignSelf: "flex-start" }]} accessibilityRole="button"><Text style={cs.chipT}>🖨 Imprimir etiquetas (etiquetadora)</Text></Pressable>;
  const lista = promo ? comPromo : itens;
  return (
    <View style={cs.card} testID="gest-etq">
      <Lampada texto="PDF: funciona com qualquer etiquetadora (uma etiqueta por página, imprima em escala 100%). Bluetooth: no app instalado, manda direto para etiquetadoras térmicas TSPL (Elgin, Argox, Knup e similares) com Bluetooth BLE. A promocional mostra DE/POR e a validade da oferta cadastrada no produto." testID="gest-etq-lamp">
        <Text style={cs.label}>Imprimir etiquetas com código de barras</Text>
      </Lampada>
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        <Pressable testID="gest-etq-normal" onPress={() => { setPromo(false); setSel([]); }} style={[cs.chip, !promo && cs.chipOn]}><Text style={[cs.chipT, !promo && cs.chipTOn]}>Etiqueta de preço</Text></Pressable>
        <Pressable testID="gest-etq-promo" onPress={() => { setPromo(true); setSel([]); }} style={[cs.chip, promo && cs.chipOn]}><Text style={[cs.chipT, promo && cs.chipTOn]}>🏷 Promocional</Text></Pressable>
      </View>
      {promo && !comPromo.length ? <Text style={cs.p} testID="gest-etq-sem-promo">Nenhum produto com oferta válida. Em “Editar produto”, informe o preço de oferta e até quando vale.</Text> : null}
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        {lista.length ? <Pressable testID="gest-etq-todos" onPress={() => setSel(sel.length === lista.length ? [] : lista.map((i) => i.item_id))} style={cs.chip}>
          <Text style={cs.chipT}>{sel.length === lista.length ? "Limpar" : "Marcar todos"}</Text>
        </Pressable> : null}
        {lista.map((i) => {
          const on = sel.includes(i.item_id);
          return (
            <Pressable key={i.item_id} testID={`gest-etq-item-${i.item_id}`} onPress={() => setSel(on ? sel.filter((x) => x !== i.item_id) : [...sel, i.item_id])} style={[cs.chip, on && cs.chipOn]} accessibilityState={{ selected: on }}>
              <Text style={[cs.chipT, on && cs.chipTOn]}>{on ? "✓ " : ""}{i.nome}</Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={cs.label}>Tamanho da etiqueta</Text>
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        {TAMS.map(([k, t]) => (
          <Pressable key={k} testID={`gest-etq-tam-${k}`} onPress={() => setTam(k)} style={[cs.chip, tam === k && cs.chipOn]}><Text style={[cs.chipT, tam === k && cs.chipTOn]}>{t}</Text></Pressable>
        ))}
      </View>
      <View style={[cs.row, { alignItems: "center", gap: spacing.sm }]}>
        <Text style={cs.p}>Etiquetas de cada produto</Text>
        <TextInput testID="gest-etq-qtd" value={qtd} onChangeText={(t) => setQtd(String(Math.min(100, Number(t.replace(/\D/g, "")) || 0) || ""))} keyboardType="number-pad" style={[cs.input, { width: 80 }]} placeholderTextColor={colors.muted} />
        {!promo ? <Pressable testID="gest-etq-preco" onPress={() => setPreco(!preco)} style={[cs.chip, preco && cs.chipOn]}><Text style={[cs.chipT, preco && cs.chipTOn]}>{preco ? "✓ " : ""}Com preço</Text></Pressable> : null}
      </View>
      <BotaoAcao testID="gest-etq-imprimir" disabled={!sel.length} onPress={imprimir} icon="file-pdf-box" title={sel.length ? `PDF com ${sel.length * q} etiqueta(s)` : "Marque os produtos"} />
      {bluetoothDisponivel() ? (<>
        <BotaoAcao testID="gest-etq-bt" disabled={!sel.length || !!bt?.busy} onPress={bluetooth} icon="bluetooth" title="Imprimir na etiquetadora Bluetooth" />
        <Pressable testID="gest-etq-bt-trocar" onPress={procurar} style={{ minHeight: 44, justifyContent: "center", alignItems: "center" }}><Text style={cs.p}>Escolher outra etiquetadora</Text></Pressable>
        {imps?.length ? imps.map((i) => (
          <Pressable key={i.id} testID={`gest-etq-bt-${i.id}`} disabled={!sel.length} onPress={() => { setImps(null); enviarBt(i); }} style={cs.chip}><Text style={cs.chipT}>🖨 {i.nome}</Text></Pressable>
        )) : null}
      </>) : <Text style={cs.p} testID="gest-etq-bt-aviso">Impressão direta pelo Bluetooth: disponível no app instalado pela loja.</Text>}
      {bt ? <View style={[cs.row, { alignItems: "center" }]}>{bt.busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}<Text style={[cs.p, bt.ok === false && { color: colors.error }, bt.ok && { color: colors.success }]} testID="gest-etq-bt-msg">{bt.t}</Text></View> : null}
      <Pressable testID="gest-etq-fechar" onPress={() => setAberto(false)} style={{ minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityRole="button"><Text style={cs.p}>Fechar</Text></Pressable>
    </View>
  );
}
