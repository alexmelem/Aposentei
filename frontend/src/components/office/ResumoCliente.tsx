import { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { CATALOGO_SERVICOS_APOSENTEI } from "@/src/screens/AposenteiTelaServicosTrilha";
import { ATALHOS } from "@/src/catalogoUnificado";

const NOMES: Record<string, string> = Object.fromEntries([...ATALHOS, ...CATALOGO_SERVICOS_APOSENTEI].map((x) => [x.slug, x.nome]));
const data = (s?: string | null) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");

/** Resumo da ficha do cliente: casos, serviços em andamento, documentos e cartas enviadas. */
export function ResumoCliente({ cid }: { cid: string }) {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api<any>(`/office/clients/${cid}/resumo`).then(setD).catch(() => setD(false)); }, [cid]);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return <Text style={s.erro}>Não foi possível carregar o resumo do cliente. Tente de novo.</Text>;
  const andamento = d.servicos.filter((x: any) => !x.concluido);
  const nums: [string, string, number, string][] = [["casos", "Casos", d.casos.length, "folder-outline"], ["andamento", "Em andamento", andamento.length, "progress-clock"],
    ["documentos", "Documentos", d.documentos, "file-document-outline"], ["cartas", "Cartas enviadas", d.cartas.length, "email-fast-outline"]];
  return (
    <View style={s.box} testID={`resumo-cliente-${cid}`}>
      <Text style={s.h}>Ficha do cliente</Text>
      <View style={s.grade}>
        {nums.map(([k, t, n, i]) => (
          <View key={k} style={s.num} testID={`resumo-${k}`}>
            <MaterialCommunityIcons name={i as any} size={20} color={colors.brandPrimary} />
            <Text style={s.n}>{n}</Text><Text style={s.p}>{t}</Text>
          </View>
        ))}
      </View>
      <Text style={s.sub}>Serviços</Text>
      {d.servicos.length ? d.servicos.map((x: any) => (
        <View key={`${x.caso_id}-${x.codigo}`} style={s.linha} testID={`resumo-servico-${x.codigo}`}>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.t} numberOfLines={2}>{NOMES[x.codigo] || x.nome}</Text>
            <Text style={s.p} numberOfLines={1}>{x.caso}{x.atualizado_em ? ` · ${data(x.atualizado_em)}` : ""}</Text>
          </View>
          <View style={[s.pill, { backgroundColor: x.concluido ? colors.success : colors.brandTertiary }]}>
            <Text style={[s.pillT, { color: x.concluido ? colors.onSuccess : colors.onBrandTertiary }]}>{x.concluido ? "Concluído" : x.etapa}</Text>
          </View>
        </View>
      )) : <Text style={s.p}>Nenhum serviço começado para este cliente.</Text>}
      <Text style={s.sub}>Cartas e documentos enviados</Text>
      {d.cartas.length ? d.cartas.map((c: any, i: number) => (
        <View key={i} style={s.linha} testID={`resumo-carta-${i}`}>
          <MaterialCommunityIcons name={c.canal === "WhatsApp" ? "whatsapp" : "email-outline"} size={20} color={colors.brandPrimary} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.t} numberOfLines={2}>{c.titulo}</Text>
            <Text style={s.p} numberOfLines={2}>{c.canal}{c.destino ? ` para ${c.destino}` : ""} · {data(c.enviado_em)}{c.aberto ? " · aberto" : ""}</Text>
          </View>
        </View>
      )) : <Text style={s.p}>Nenhuma carta enviada ainda.</Text>}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  num: { flexGrow: 1, flexBasis: 140, maxWidth: 260, minHeight: 72, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceTertiary, gap: 2 },
  n: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  erro: { fontSize: fontSize.sm, color: colors.error },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.border },
  pill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12 },
  pillT: { fontSize: 14, fontWeight: "800" },
});
