import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const COR: Record<string, string> = { "Relatório pronto": colors.success, Analisando: colors.warning, "Documentos lidos": colors.info, "Documentos enviados": colors.brandPrimary, Iniciada: colors.muted };
const FERRAMENTA = ["leitura-cnis", "leitura-ppp"];

/** Consultas em andamento (arquivos, leitura e relatório guardados no servidor): toque para continuar de onde parou. */
export function ConsultasLista({ modo, limite = 30, titulo, vazio, verTodas, testID = "consultas" }: { modo: "consumidor" | "espaco"; limite?: number; titulo?: string; vazio?: string; verTodas?: () => void; testID?: string }) {
  const router = useRouter();
  const [itens, setItens] = useState<any[] | null>(null);
  const rota = modo === "espaco" ? "/office/consultas" : "/consultas";
  const load = useCallback(() => { api<any[]>(rota).then(setItens).catch(() => setItens([])); }, [rota]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const abrir = (c: any) => {
    if (modo === "consumidor") router.push(`/servico/${c.slug}` as any);
    else if (FERRAMENTA.includes(c.slug)) router.push({ pathname: "/office-tools", params: { aba: "leitura", doc: c.slug === "leitura-ppp" ? "ppp" : "cnis", ...(c.case_id ? { caso: c.case_id } : {}) } } as any);
    else router.push({ pathname: "/espaco-servico/[slug]", params: { slug: c.slug, ...(c.client_id ? { cliente: c.client_id } : {}), ...(c.case_id ? { caso: c.case_id } : {}) } } as any);
  };
  const arquivar = async (c: any) => {
    setItens((x) => (x || []).filter((y) => y.consulta_id !== c.consulta_id));
    api(`${rota}/${c.consulta_id}/concluir`, { method: "POST" }).catch(load);
  };

  if (itens === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!itens.length && !vazio) return null;
  return (
    <View style={s.box} testID={testID}>
      {titulo ? <Text style={s.h}>{titulo}</Text> : null}
      {!itens.length ? <Text style={s.small} testID={`${testID}-vazio`}>{vazio}</Text> : null}
      {itens.slice(0, limite).map((c) => (
        <View key={c.consulta_id} style={s.item} testID={`${testID}-${c.consulta_id}`}>
          <Pressable onPress={() => abrir(c)} style={s.abrir} accessibilityRole="button" testID={`${testID}-abrir-${c.consulta_id}`}>
            <View style={s.ic}><MaterialCommunityIcons name={c.etapa === "Relatório pronto" ? "file-check-outline" : "progress-clock"} size={22} color={colors.brandPrimary} /></View>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={s.t} numberOfLines={1}>{c.titulo}</Text>
              {c.cliente || c.caso ? <Text style={s.small} numberOfLines={1}>{c.cliente || c.caso}</Text> : null}
              <View style={s.linha}>
                <View style={[s.etapa, { borderColor: COR[c.etapa] || colors.muted }]}><Text style={[s.etapaT, { color: COR[c.etapa] || colors.muted }]}>{c.etapa}</Text></View>
                <Text style={s.small}>{c.n_arquivos ? `${c.n_arquivos} arquivo(s) · ` : ""}{new Date(c.atualizado_em).toLocaleDateString("pt-BR")}</Text>
              </View>
              {c.faltam?.length ? <Text style={s.falta} numberOfLines={2} testID={`${testID}-faltam-${c.consulta_id}`}>Falta enviar: {c.faltam.join(", ")}</Text> : null}
            </View>
            <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
          </Pressable>
          {limite > 5 ? <Pressable onPress={() => arquivar(c)} style={s.arq} accessibilityRole="button" accessibilityLabel="Tirar da lista" testID={`${testID}-arquivar-${c.consulta_id}`}>
            <MaterialCommunityIcons name="archive-arrow-down-outline" size={22} color={colors.muted} />
          </Pressable> : null}
        </View>
      ))}
      {verTodas && itens.length ? <Pressable onPress={verTodas} style={s.ver} accessibilityRole="button" testID={`${testID}-ver-todas`}><Text style={s.verT}>Ver todas as consultas ({itens.length})</Text></Pressable> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  item: { flexDirection: "row", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  abrir: { flex: 1, flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, minHeight: 64 },
  ic: { width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  falta: { fontSize: fontSize.sm, fontWeight: "700", color: colors.warning },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.xs, flexWrap: "wrap" },
  etapa: { borderWidth: 1, borderRadius: radius.pill, paddingHorizontal: spacing.xs, paddingVertical: 2 },
  etapaT: { fontSize: 13, fontWeight: "700" },
  ver: { minHeight: 44, justifyContent: "center", alignItems: "center" },
  verT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
  arq: { width: 48, minHeight: 64, alignItems: "center", justifyContent: "center", borderLeftWidth: 1, borderLeftColor: colors.divider },
});
