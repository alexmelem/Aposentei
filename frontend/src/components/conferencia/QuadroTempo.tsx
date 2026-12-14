import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Recolhivel } from "@/src/components/servico/Recolhivel";

type Tipo = { valor: string; rotulo: string };
const GRAUS: Record<string, string[]> = { especial: ["25", "20", "15"], deficiente: ["leve", "moderada", "grave"] };
const amd = (t?: number[]) => (t ? `${t[0]}a ${t[1]}m` : "");
const brl = (c: number) => `R$ ${(c / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Tempo de contribuição na conferência: só o essencial (tipo de cada vínculo, total, cenários e provas que faltam). O detalhe completo fica no relatório. */
export function QuadroTempo({ onMudou, testID = "quadro-tempo" }: { onMudou?: () => void; testID?: string }) {
  const [q, setQ] = useState<any>(null);
  const [tipos, setTipos] = useState<Tipo[]>([]);
  const [cen, setCen] = useState<any[]>([]);
  const [provas, setProvas] = useState<any[]>([]);
  const [aberto, setAberto] = useState<string | null>(null);
  const [salvando, setSalvando] = useState<string | null>(null);
  const [erro, setErro] = useState("");
  const router = useRouter();
  const aplicar = (r: any) => { setQ(r?.quadro || null); setCen(r?.cenarios || []); setProvas(r?.provas || []); };

  useFocusEffect(useCallback(() => {  // ao voltar de Meus documentos, a prova enviada já aparece (e é lida em segundo plano)
    api<any>("/tempo/quadro").then((r) => { aplicar(r); setTipos(r?.tipos || []); }).catch(() => setQ(null));
  }, []));

  const escolher = async (chave: string, body: any) => {
    setSalvando(chave); setErro("");
    try {
      aplicar(await api<any>("/tempo/tipo", { method: "PUT", body: JSON.stringify({ chave, ...body }) }));
      if (!GRAUS[body.tipo] || body.grau || body.sugestao) setAberto(null);
      onMudou?.();
    } catch {
      setErro("Não foi possível salvar. Tente de novo.");
    } finally {
      setSalvando(null);
    }
  };

  const ps: any[] = q?.periodos || [];
  if (!ps.length) return null;
  const total = (q?.totais || [])[0];
  const rot = (v: string) => tipos.find((t) => t.valor === v)?.rotulo || v;
  const falta = provas.filter((p) => !p.tem);

  return (
    <Recolhivel titulo="Tipo de cada vínculo" resumo={`${ps.length} períodos · ${amd(total?.convertido)}${falta.length ? ` · ${falta.length} prova(s) a enviar` : ""}`} testID={testID}>
      <Text style={s.ajuda}>Confira o tipo de cada vínculo. O cálculo usa essa escolha.</Text>
      {ps.map((p) => (
        <View key={`${p.chave}-${p.n}`} style={s.card} testID={`${testID}-periodo-${p.n}`}>
          <View style={s.top}>
            <View style={s.info}>
              <Text style={s.nome} numberOfLines={2}>{p.descricao}</Text>
              <Text style={s.small}>{p.inicio} a {p.fim} · {amd(p.convertido)}</Text>
            </View>
            <Pressable onPress={() => setAberto(aberto === p.chave ? null : p.chave)} style={[s.tipo, p.origem === "sugerido" ? s.tipoSug : s.tipoOk]}
              hitSlop={6} testID={`${testID}-tipo-${p.n}`} accessibilityRole="button" accessibilityLabel={`Tipo: ${rot(p.tipo)}. Toque para mudar`}>
              <Text style={s.tipoTxt} numberOfLines={1}>{rot(p.tipo)}{p.tipo === "especial" && p.grau && String(p.grau) !== "25" ? ` ${p.grau}` : ""} ▾</Text>
            </Pressable>
          </View>
          {p.confirmado ? <Text style={s.conf} numberOfLines={2} testID={`${testID}-confirmado-${p.n}`}>✓ {p.motivo.replace("Escolhido por você · ", "")}</Text>
            : p.origem !== "cliente" && p.motivo ? <Text style={s.motivo} numberOfLines={2}>Sugerido: {p.motivo}</Text> : null}
          {p.prova && !p.prova.tem ? <Text style={s.falta} testID={`${testID}-prova-${p.n}`}>Falta: {p.prova.pede}</Text> : null}
          {aberto === p.chave ? (
            <View style={s.opcoes}>
              <View style={s.linha}>
                {tipos.map((t) => (
                  <Pressable key={t.valor} onPress={() => escolher(p.chave, { tipo: t.valor })} style={[s.chip, p.tipo === t.valor && s.chipOn]} testID={`${testID}-op-${p.n}-${t.valor}`}>
                    <Text style={[s.chipTxt, p.tipo === t.valor && s.chipTxtOn]}>{t.rotulo}</Text>
                  </Pressable>
                ))}
              </View>
              {GRAUS[p.tipo] ? (
                <View style={s.linha}>
                  <Text style={s.small}>{p.tipo === "especial" ? "Anos exigidos:" : "Grau:"}</Text>
                  {GRAUS[p.tipo].map((g) => (
                    <Pressable key={g} onPress={() => escolher(p.chave, { tipo: p.tipo, grau: g })} style={[s.chip, String(p.grau) === g && s.chipOn]} testID={`${testID}-grau-${p.n}-${g}`}>
                      <Text style={[s.chipTxt, String(p.grau) === g && s.chipTxtOn]}>{g}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
              {p.origem === "cliente" ? (
                <Pressable onPress={() => escolher(p.chave, { tipo: p.tipo, sugestao: true })} testID={`${testID}-sugestao-${p.n}`} style={s.voltar}>
                  <Text style={s.link}>Voltar à sugestão do sistema</Text>
                </Pressable>
              ) : null}
              {salvando === p.chave ? <ActivityIndicator color={colors.brandPrimary} /> : null}
            </View>
          ) : null}
        </View>
      ))}
      {erro ? <Text style={s.erro}>{erro}</Text> : null}
      {falta.length ? (
        <View style={s.provas} testID={`${testID}-provas`}>
          {falta.map((p) => (
            <View key={p.tipo} style={s.provaLinha}>
              <Text style={s.provaTxt}>{p.rotulo}: {p.pede}</Text>
              <Pressable onPress={() => router.push({ pathname: "/documents", params: { kind: p.kind } })} style={s.enviar} testID={`${testID}-enviar-${p.tipo}`} accessibilityRole="button">
                <Text style={s.chipTxtOn}>Enviar</Text>
              </Pressable>
            </View>
          ))}
        </View>
      ) : null}
      {cen.length ? (
        <View style={s.cens} testID={`${testID}-cenarios`}>
          <Text style={s.nome}>Com e sem cada tipo</Text>
          <View style={s.grade}>
            {cen.map((c, i) => (
              <View key={i} style={[s.cen, i === 0 && s.cenOn]} testID={`${testID}-cenario-${i}`}>
                <Text style={s.cenTit} numberOfLines={2}>{c.rotulo}</Text>
                <Text style={[s.cenSit, { color: c.situacao.startsWith("Já") ? colors.success : colors.onSurface }]} numberOfLines={1}>{c.situacao}</Text>
                <Text style={s.small} numberOfLines={1}>{c.valor_centavos ? brl(c.valor_centavos) : c.regra}</Text>
              </View>
            ))}
          </View>
        </View>
      ) : null}
    </Recolhivel>
  );
}

const s = StyleSheet.create({
  ajuda: { fontSize: fontSize.sm, color: colors.muted },
  card: { borderTopWidth: 1, borderColor: colors.border, paddingTop: spacing.xs, gap: 2 },
  top: { flexDirection: "row", alignItems: "center", gap: spacing.xs, flexWrap: "wrap" },
  info: { flexGrow: 1, flexShrink: 1, flexBasis: 160, minWidth: 0 },
  nome: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  tipo: { borderRadius: radius.pill, paddingHorizontal: 12, minHeight: 44, justifyContent: "center", borderWidth: 1.5, maxWidth: "100%" },
  tipoOk: { borderColor: colors.success },
  tipoSug: { borderColor: colors.warning, borderStyle: "dashed" },
  tipoTxt: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  conf: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  motivo: { fontSize: fontSize.sm, color: colors.muted, fontStyle: "italic" },
  falta: { fontSize: fontSize.sm, color: colors.warning, fontWeight: "700" },
  opcoes: { gap: spacing.xs, paddingVertical: spacing.xs },
  linha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, alignItems: "center" },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: 14, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipTxt: { fontSize: fontSize.sm, color: colors.onSurface },
  chipTxtOn: { fontSize: fontSize.sm, color: colors.onBrandPrimary, fontWeight: "700" },
  voltar: { minHeight: 44, justifyContent: "center" },
  link: { fontSize: fontSize.sm, color: colors.brandPrimary, fontWeight: "700" },
  erro: { fontSize: fontSize.sm, color: colors.error },
  provas: { gap: spacing.xs, borderRadius: radius.md, padding: spacing.sm, backgroundColor: colors.surfaceSecondary },
  provaLinha: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  provaTxt: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface },
  enviar: { backgroundColor: colors.brandPrimary, borderRadius: radius.pill, paddingHorizontal: 18, minHeight: 44, justifyContent: "center" },
  cens: { gap: spacing.xs },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  cen: { flexGrow: 1, flexBasis: 150, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, gap: 2 },
  cenOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  cenTit: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  cenSit: { fontSize: fontSize.base, fontWeight: "800" },
});
