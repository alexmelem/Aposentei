import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { cs } from "./crm/estilo";
import { ResumoAFazer } from "./ResumoAFazer";

const FILTROS = [["", "Tudo"], ["documento", "Documentos"], ["servico", "Serviços"], ["peca", "Peças"], ["relatorio", "Relatórios"], ["prazo", "Prazos"], ["carta", "Mensagens"], ["publicacao", "Publicações"]] as const;
const quando = (iso: string) => { const d = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso); return isNaN(d.getTime()) ? iso : d.toLocaleDateString("pt-BR") + (iso.length > 10 ? ` ${d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : ""); };

/** Acompanhamento: linha do tempo com os últimos atos do cliente escolhido. */
export function LinhaDoTempo({ cid, onEscolher, onIr }: { cid: string | null; onEscolher: () => void; onIr?: (aba: string, caso?: string | null) => void }) {
  const [d, setD] = useState<{ cliente: string; itens: any[] } | null>(null);
  const [erro, setErro] = useState("");
  const [f, setF] = useState("");
  useFocusEffect(useCallback(() => {
    if (!cid) return;
    setD(null); setErro("");
    api<any>(`/office/clients/${cid}/linha-do-tempo`).then(setD).catch(() => setErro("Não foi possível carregar o acompanhamento agora."));
  }, [cid]));
  if (!cid) return (
    <View style={cs.card} testID="acomp-sem-cliente">
      <Text style={cs.nome}>Acompanhamento do cliente</Text>
      <Text style={cs.p}>Escolha um cliente para ver a linha do tempo com tudo o que aconteceu: documentos, serviços, peças, relatórios, prazos, mensagens e publicações.</Text>
      <Pressable onPress={onEscolher} style={[cs.chip, { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" }]} testID="acomp-escolher" accessibilityRole="button"><Text style={cs.chipT}>Escolher cliente</Text></Pressable>
    </View>
  );
  const itens = (d?.itens || []).filter((x) => !f || x.tipo === f || (f === "servico" && x.tipo === "andamento"));
  return (<>
    {onIr ? <ResumoAFazer cid={cid} onIr={onIr} /> : null}
    <View style={[cs.card, { gap: spacing.sm }]} testID="acomp-linha">
      <Text style={cs.nome}>Acompanhamento · {d?.cliente || "…"}</Text>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
        {FILTROS.map(([id, t]) => (
          <Pressable key={id} onPress={() => setF(id)} style={[cs.chip, { minHeight: 40, justifyContent: "center" }, f === id && { backgroundColor: colors.brandPrimary }]} testID={`acomp-f-${id || "tudo"}`} accessibilityRole="button" accessibilityState={{ selected: f === id }}>
            <Text style={[cs.chipT, f === id && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      {erro ? <Text style={[cs.p, { color: colors.error }]}>{erro}</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : !itens.length ? <Text style={cs.p} testID="acomp-vazio">Nada registrado ainda.</Text> : (
        <View>
          {itens.map((x, i) => (
            <View key={`${x.tipo}-${i}`} style={{ flexDirection: "row", gap: spacing.sm }} testID={`acomp-item-${i}`}>
              <View style={{ alignItems: "center", width: 32 }}>
                <View style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" }}>
                  <MaterialCommunityIcons name={x.icone as any} size={18} color={colors.brandPrimary} />
                </View>
                {i < itens.length - 1 ? <View style={{ flex: 1, width: 2, backgroundColor: colors.divider }} /> : null}
              </View>
              <View style={{ flex: 1, paddingBottom: spacing.md }}>
                <Text style={[cs.p, { color: colors.onSurface, fontWeight: "800" }]}>{x.titulo}</Text>
                {x.sub ? <Text style={cs.p}>{x.sub}</Text> : null}
                <Text style={[cs.p, { fontSize: 12 }]}>{quando(String(x.em))}</Text>
              </View>
            </View>
          ))}
        </View>
      )}
    </View>
  </>);
}
