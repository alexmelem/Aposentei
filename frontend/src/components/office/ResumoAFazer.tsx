import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { cs } from "./crm/estilo";

type Item = { nivel: string; icone: string; texto: string; aba: string; case_id?: string | null };
const COR: Record<string, string> = { urgente: colors.error, erro: colors.error, atencao: colors.warning, info: colors.brandPrimary };
const ROT: Record<string, string> = { urgente: "Urgente", erro: "Pendência", atencao: "Atenção", info: "A fazer" };

/** Acompanhamento: o que falta fazer para o cliente (prazos, serviços parados, documentos, CNIS, publicações e cadastro). */
export function ResumoAFazer({ cid, onIr }: { cid: string; onIr: (aba: string, caso?: string | null) => void }) {
  const [d, setD] = useState<{ itens: Item[]; urgentes: number } | null>(null);
  const [erro, setErro] = useState(false);
  useFocusEffect(useCallback(() => {
    setD(null); setErro(false);
    api<any>(`/office/clients/${cid}/a-fazer`).then(setD).catch(() => setErro(true));
  }, [cid]));
  return (
    <View style={[cs.card, { gap: spacing.sm, borderLeftWidth: 4, borderLeftColor: d?.urgentes ? colors.error : colors.success }]} testID="acomp-afazer">
      <Text style={cs.nome}>O que falta fazer{d ? ` · ${d.itens.length}` : ""}</Text>
      {erro ? <Text style={[cs.p, { color: colors.error }]}>Não foi possível carregar o resumo agora.</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : !d.itens.length ? (
        <Text style={[cs.p, { color: colors.success, fontWeight: "800" }]} testID="acomp-afazer-vazio">Tudo em dia com este cliente.</Text>
      ) : d.itens.map((x, i) => (
        <Pressable key={i} onPress={() => onIr(x.aba, x.case_id)} testID={`acomp-afazer-${i}`} accessibilityRole="button"
          style={({ pressed }) => [{ flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingVertical: spacing.xs, borderTopWidth: i ? 1 : 0, borderTopColor: colors.divider }, pressed && { opacity: 0.7 }]}>
          <MaterialCommunityIcons name={x.icone as any} size={22} color={COR[x.nivel] || colors.brandPrimary} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={{ fontSize: 12, fontWeight: "800", color: COR[x.nivel] || colors.brandPrimary }}>{ROT[x.nivel] || "A fazer"}</Text>
            <Text style={[cs.p, { color: colors.onSurface }]}>{x.texto}</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
        </Pressable>
      ))}
    </View>
  );
}
