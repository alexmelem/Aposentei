import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const GAT: Record<string, string> = { falha_tecnica: "Falha técnica", documento_nao_verificavel: "Documento não verificável", consumo_parcial: "Consumo parcial", arrependimento: "Arrependimento (7 dias)", cancelamento: "Cancelamento após 7 dias (multa 30%)" };

/** Equipe: estornos com estado, prazo e decisão (aprovar ou recusar com motivo escrito). */
export default function AdminEstornos() {
  const [rows, setRows] = useState<any[] | null>(null);
  const [mot, setMot] = useState<Record<string, string>>({});
  const load = useCallback(() => { api<any[]>("/admin/estornos").then(setRows).catch(() => setRows([])); }, []);
  useFocusEffect(load);
  const decidir = (id: string, aprovar: boolean) => api(`/admin/estornos/${id}/decidir`, { method: "POST", body: JSON.stringify({ aprovar, motivo: mot[id] || null }) }).then(load).catch(load);
  return (
    <View style={s.root}>
      <ScreenHeader title="Estornos" />
      <ScrollView contentContainerStyle={s.scroll}><Blocos>
        {rows === null ? <ActivityIndicator color={colors.brandPrimary} /> : !rows.length ? <Text style={s.small}>Nenhum estorno.</Text> : rows.map((e) => (
          <View key={e.estorno_id} style={s.card} testID={`adm-estorno-${e.estorno_id}`}>
            <Text style={s.t}>{e.titular} · {e.servico}</Text>
            <Text style={s.small}>{GAT[e.gatilho] || e.gatilho} · {e.acompanhamento.estado}{e.escalado ? " · prazo estourado" : ""}</Text>
            <Text style={s.small}>{e.acompanhamento.valor}</Text>
            {e.memoria ? <Text style={s.small}>{e.memoria.conta}</Text> : null}
            {e.estado === "em_analise" ? (<>
              <TextInput value={mot[e.estorno_id] || ""} onChangeText={(v) => setMot({ ...mot, [e.estorno_id]: v })} placeholder="Motivo (obrigatório para recusar)" placeholderTextColor={colors.muted} style={s.input} />
              <View style={{ flexDirection: "row", gap: spacing.sm }}>
                <Pressable testID={`adm-aprovar-${e.estorno_id}`} onPress={() => decidir(e.estorno_id, true)} style={s.btn}><Text style={s.btnT}>Aprovar</Text></Pressable>
                <Pressable testID={`adm-recusar-${e.estorno_id}`} disabled={!(mot[e.estorno_id] || "").trim()} onPress={() => decidir(e.estorno_id, false)} style={[s.btnO, !(mot[e.estorno_id] || "").trim() && { opacity: 0.5 }]}><Text style={s.btnOT}>Recusar</Text></Pressable>
              </View>
            </>) : null}
          </View>
        ))}
      </Blocos></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  small: { fontSize: fontSize.sm, color: colors.muted },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.xs },
  input: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, padding: spacing.sm, color: colors.onSurface },
  btn: { flex: 1, minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.error, alignItems: "center", justifyContent: "center" },
  btnOT: { fontWeight: "700", color: colors.error },
});
