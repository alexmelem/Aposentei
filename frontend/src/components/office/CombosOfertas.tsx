import { useCallback, useEffect, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs, money } from "./crm/estilo";

const isoDe = (br: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(br) ? br.split("/").reverse().join("-") : "");
const mascara = (v: string) => v.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2}\/\d{2})(\d)/, "$1/$2");

/** Combos: dois ou mais produtos por um preço fechado; o caixa aplica sozinho quando todos estão na venda. */
export function CombosOfertas({ itens, onMudou }: { itens: any[]; onMudou: () => void }) {
  const [lista, setLista] = useState<any[]>([]);
  const [novo, setNovo] = useState(false);
  const [sel, setSel] = useState<Record<string, number>>({});
  const [nome, setNome] = useState("");
  const [preco, setPreco] = useState("");
  const [ate, setAte] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/office/gestao/combos").then((r) => setLista(r.combos || [])).catch(() => {}); }, []);
  useEffect(() => { load(); }, [load]);
  const cheio = itens.filter((i) => sel[i.item_id]).reduce((t, i) => t + Number(i.preco || 0) * sel[i.item_id], 0);
  const salvar = async () => {
    const ids = Object.keys(sel).filter((k) => sel[k] > 0);
    const p = Number(preco.replace(/\./g, "").replace(",", "."));
    if (ids.length < 2) { setMsg({ ok: false, t: "Escolha pelo menos 2 produtos." }); return; }
    if (!nome.trim() || !(p > 0)) { setMsg({ ok: false, t: "Dê um nome e o preço do combo." }); return; }
    if (ate && !isoDe(ate)) { setMsg({ ok: false, t: "Validade: use DD/MM/AAAA (ou deixe vazio)." }); return; }
    try {
      await api("/office/gestao/combos", { method: "POST", body: JSON.stringify({ nome: nome.trim(), preco: p, ate: isoDe(ate), itens: ids.map((k) => ({ item_id: k, qtd: sel[k] })) }) });
      setNovo(false); setSel({}); setNome(""); setPreco(""); setAte(""); setMsg({ ok: true, t: "Combo criado. O caixa já aplica." }); load(); onMudou();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
  };
  const remover = async (id: string) => { try { await api(`/office/gestao/combos/${id}`, { method: "DELETE" }); load(); onMudou(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } };
  return (
    <View style={{ gap: spacing.xs }} testID="gest-combos">
      {lista.map((c) => (
        <View key={c.combo_id} style={[cs.row, { alignItems: "center", gap: spacing.xs }]} testID="gest-combo-item">
          <Text style={[cs.p, { flex: 1, color: c.ativo ? colors.onSurface : colors.muted }]}>🧺 {c.nome}: {c.itens.map((x: any) => `${x.qtd}× ${x.nome}`).join(" + ")} por {money(c.preco)} (de {money(c.cheio)}){c.ate ? ` · até ${c.ate.split("-").reverse().join("/")}` : ""}{c.ativo ? "" : " · vencido"}</Text>
          <Pressable onPress={() => remover(c.combo_id)} style={cs.chip} testID="gest-combo-remover" accessibilityLabel="Remover combo"><Text style={cs.chipT}>Remover</Text></Pressable>
        </View>
      ))}
      {!novo ? <Pressable testID="gest-combo-novo" onPress={() => setNovo(true)} style={[cs.chip, { alignSelf: "flex-start" }]}><Text style={cs.chipT}>+ Novo combo</Text></Pressable> : (
        <View style={{ gap: spacing.xs }}>
          <Text style={cs.p}>Toque nos produtos (cada toque soma 1 unidade; toque longo tira):</Text>
          <View style={[cs.row, { flexWrap: "wrap" }]}>
            {itens.filter((i) => i.preco).map((i) => {
              const n = sel[i.item_id] || 0;
              return (
                <Pressable key={i.item_id} testID={`gest-combo-prod-${i.item_id}`} onPress={() => setSel({ ...sel, [i.item_id]: Math.min(50, n + 1) })} onLongPress={() => setSel({ ...sel, [i.item_id]: 0 })} style={[cs.chip, n > 0 && cs.chipOn]}>
                  <Text style={[cs.chipT, n > 0 && cs.chipTOn]}>{n > 0 ? `${n}× ` : ""}{i.nome}</Text>
                </Pressable>
              );
            })}
          </View>
          {cheio ? <Text style={cs.p} testID="gest-combo-cheio">Separados: {money(cheio)}</Text> : null}
          <TextInput testID="gest-combo-nome" value={nome} onChangeText={setNome} placeholder="Nome do combo (ex.: Café da manhã)" placeholderTextColor={colors.muted} style={cs.input} />
          <TextInput testID="gest-combo-preco" value={preco} onChangeText={setPreco} placeholder="Preço do combo (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} style={cs.input} />
          <TextInput testID="gest-combo-ate" value={ate} onChangeText={(t) => setAte(mascara(t))} placeholder="Válido até DD/MM/AAAA (vazio = sem prazo)" keyboardType="number-pad" placeholderTextColor={colors.muted} style={cs.input} />
          <View style={[cs.row, { gap: spacing.xs }]}>
            <Pressable testID="gest-combo-salvar" onPress={salvar} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>Criar combo</Text></Pressable>
            <Pressable testID="gest-combo-cancelar" onPress={() => { setNovo(false); setSel({}); }} style={cs.chip}><Text style={cs.chipT}>Cancelar</Text></Pressable>
          </View>
        </View>
      )}
      {msg ? <Text style={msg.ok ? [cs.p, { color: colors.success, fontWeight: "700" }] : cs.err} testID="gest-combo-msg">{msg.t}</Text> : null}
    </View>
  );
}
