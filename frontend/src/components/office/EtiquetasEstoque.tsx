import { useState } from "react";
import { Linking, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { cs } from "./crm/estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { Lampada } from "@/src/components/planejamento/PlanAjuda";

const TAMS: [string, string][] = [["50x30", "50 × 30 mm"], ["40x25", "40 × 25 mm"], ["60x40", "60 × 40 mm"], ["100x50", "100 × 50 mm"]];

/** Etiquetas para etiquetadora térmica: escolha os produtos, a quantidade e o tamanho do rolo; abre o PDF para imprimir. */
export function EtiquetasEstoque({ itens }: { itens: any[] }) {
  const [sel, setSel] = useState<string[]>([]);
  const [qtd, setQtd] = useState("1");
  const [tam, setTam] = useState("50x30");
  const [preco, setPreco] = useState(true);
  const [aberto, setAberto] = useState(false);
  const imprimir = async () => {
    const t = encodeURIComponent((await getToken()) || "");
    Linking.openURL(`${API_URL}/api/office/gestao/estoque/etiquetas.pdf?ids=${sel.join(",")}&qtd=${Math.max(1, Number(qtd) || 1)}&tam=${tam}&preco=${preco}&token=${t}`);
  };
  if (!itens.length) return null;
  if (!aberto) return <Pressable testID="gest-etq-abrir" onPress={() => setAberto(true)} style={[cs.chip, { alignSelf: "flex-start" }]} accessibilityRole="button"><Text style={cs.chipT}>🖨 Imprimir etiquetas (etiquetadora)</Text></Pressable>;
  return (
    <View style={cs.card} testID="gest-etq">
      <Lampada texto="Funciona com etiquetadoras térmicas (Zebra, Elgin, Argox, Brother e outras): o PDF sai com uma etiqueta por página, no tamanho do rolo. Na impressão, escolha a etiquetadora, o mesmo tamanho de papel e escala 100% (tamanho real)." testID="gest-etq-lamp">
        <Text style={cs.label}>Imprimir etiquetas com código de barras</Text>
      </Lampada>
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        <Pressable testID="gest-etq-todos" onPress={() => setSel(sel.length === itens.length ? [] : itens.map((i) => i.item_id))} style={cs.chip}>
          <Text style={cs.chipT}>{sel.length === itens.length ? "Limpar" : "Marcar todos"}</Text>
        </Pressable>
        {itens.map((i) => {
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
        <Pressable testID="gest-etq-preco" onPress={() => setPreco(!preco)} style={[cs.chip, preco && cs.chipOn]}><Text style={[cs.chipT, preco && cs.chipTOn]}>{preco ? "✓ " : ""}Com preço</Text></Pressable>
      </View>
      <BotaoAcao testID="gest-etq-imprimir" disabled={!sel.length} onPress={imprimir} icon="printer-outline" title={sel.length ? `Gerar ${sel.length * Math.max(1, Number(qtd) || 1)} etiqueta(s)` : "Marque os produtos"} />
      <Pressable testID="gest-etq-fechar" onPress={() => setAberto(false)} style={{ minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityRole="button"><Text style={cs.p}>Fechar</Text></Pressable>
    </View>
  );
}
