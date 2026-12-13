import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Doc = { doc_id: string; tipo: string; arquivo: string; origem: string; enviado_em: string | null; lido_em: string | null; lido: boolean; ilegivel: boolean };
const dt = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : "");

/** Pasta do cliente: todos os documentos já enviados (ficha e casos), com a data de envio e a data de cada leitura. */
export function PastaCliente({ docs }: { docs: Doc[] }) {
  const lidos = docs.filter((d) => d.lido).length;
  return (
    <View style={s.card} testID="pasta-cliente">
      <View style={s.cab}>
        <MaterialCommunityIcons name="folder-account-outline" size={24} color={colors.brandPrimary} />
        <Text style={s.t} accessibilityRole="header">Pasta do cliente</Text>
      </View>
      <Text style={s.small}>{docs.length ? `${docs.length} documento(s), ${lidos} já lido(s). Os relatórios não pedem de novo o que já está aqui.` : "Nenhum documento ainda. Envie pelo checklist abaixo."}</Text>
      {docs.map((d) => (
        <View key={d.doc_id} style={s.item} testID={`pasta-doc-${d.doc_id}`}>
          <MaterialCommunityIcons name={d.ilegivel ? "file-alert-outline" : d.lido ? "file-check-outline" : "file-clock-outline"} size={22}
            color={d.ilegivel ? colors.error : d.lido ? colors.success : colors.warning} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.nome}>{d.tipo}</Text>
            {d.arquivo ? <Text style={s.small} numberOfLines={1}>{d.arquivo}</Text> : null}
            <Text style={s.small}>{d.origem} · enviado em {dt(d.enviado_em) || "—"}</Text>
            <Text style={[s.small, { color: d.ilegivel ? colors.error : d.lido ? colors.success : colors.warning, fontWeight: "700" }]}>
              {d.ilegivel ? "Ilegível: envie de novo" : d.lido ? `Lido em ${dt(d.lido_em) || "data não registrada"}` : "Ainda não lido"}
            </Text>
          </View>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  item: { flexDirection: "row", gap: spacing.sm, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  nome: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 15, color: colors.muted, lineHeight: 21 },
});
