import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { cs } from "./crm/estilo";

const TIPO = { servico: "Resultados dos serviços", peca: "Peças", simplificado: "Relatórios simplificados" } as const;

/** Relatórios do cliente escolhido: resultados dos serviços, peças e relatórios simplificados de todos os casos. */
export function RelatoriosCliente({ cid, onEscolher }: { cid: string | null; onEscolher: () => void }) {
  const [d, setD] = useState<any[] | null>(null);
  const [erro, setErro] = useState("");
  useFocusEffect(useCallback(() => {
    if (!cid) return;
    setD(null); setErro("");
    api<any>(`/office/clients/${cid}/relatorios`).then((r) => setD(r.itens)).catch(() => setErro("Não foi possível carregar os relatórios agora."));
  }, [cid]));
  const abrir = async (pdf: string) => Linking.openURL(`${API_URL}/api${pdf}?token=${encodeURIComponent((await getToken()) || "")}`);
  if (!cid) return (
    <View style={cs.card} testID="rel-sem-cliente">
      <Text style={cs.nome}>Relatórios do cliente</Text>
      <Text style={cs.p}>Escolha um cliente para ver os relatórios, resultados e peças de todos os casos dele.</Text>
      <Pressable onPress={onEscolher} style={[cs.chip, { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" }]} testID="rel-escolher" accessibilityRole="button"><Text style={cs.chipT}>Escolher cliente</Text></Pressable>
    </View>
  );
  return (
    <View style={{ gap: spacing.md }} testID="rel-cliente">
      {erro ? <Text style={[cs.p, { color: colors.error }]}>{erro}</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : !d.length ? (
        <View style={cs.card}><Text style={cs.p} testID="rel-vazio">Nenhum relatório deste cliente ainda. Os resultados dos serviços, as peças e os relatórios aparecem aqui.</Text></View>
      ) : (Object.keys(TIPO) as (keyof typeof TIPO)[]).filter((t) => d.some((x) => x.tipo === t)).map((t) => (
        <View key={t} style={[cs.card, { gap: spacing.sm }]} testID={`rel-grupo-${t}`}>
          <Text style={cs.nome}>{TIPO[t]} · {d.filter((x) => x.tipo === t).length}</Text>
          {d.filter((x) => x.tipo === t).map((x) => (
            <View key={x.id} style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider }}>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={[cs.p, { color: colors.onSurface, fontWeight: "800" }]} numberOfLines={2}>{x.titulo}</Text>
                <Text style={cs.p} numberOfLines={1}>{x.caso} · {x.em ? new Date(x.em).toLocaleDateString("pt-BR") : ""}</Text>
              </View>
              <Pressable onPress={() => abrir(x.pdf)} style={[cs.chip, { minHeight: 44, justifyContent: "center", flexShrink: 0, maxWidth: 110 }]} testID={`rel-abrir-${x.id}`} accessibilityRole="button"><Text style={cs.chipT} numberOfLines={1}>PDF</Text></Pressable>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}
