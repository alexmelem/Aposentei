import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useRouter } from "expo-router";
import { api } from "@/src/utils/api";
import { Recolhivel } from "@/src/components/servico/Recolhivel";

type Tipo = { valor: string; rotulo: string };
const GRAUS: Record<string, string[]> = { especial: ["25", "20", "15"], deficiente: ["leve", "moderada", "grave"] };
const amd = (t: number[]) => `${t[0]}a ${t[1]}m ${t[2]}d`;

/** Quadro do tempo de contribuição na tela: o cliente escolhe o tipo de cada vínculo (com a sugestão do sistema) e o cálculo segue essa escolha. */
export function QuadroTempo({ onMudou, testID = "quadro-tempo" }: { onMudou?: () => void; testID?: string }) {
  const [q, setQ] = useState<any>(null);
  const [tipos, setTipos] = useState<Tipo[]>([]);
  const [aberto, setAberto] = useState<string | null>(null);
  const [salvando, setSalvando] = useState<string | null>(null);
  const [erro, setErro] = useState("");
  const [cen, setCen] = useState<any[]>([]);
  const [provas, setProvas] = useState<any[]>([]);
  const router = useRouter();
  const aplicar = (r: any) => { setQ(r?.quadro || null); setCen(r?.cenarios || []); setProvas(r?.provas || []); };

  useEffect(() => {
    api<any>("/tempo/quadro").then((r) => { aplicar(r); setTipos(r?.tipos || []); }).catch(() => setQ(null));
  }, []);

  const escolher = async (chave: string, tipo: string, grau?: string) => {
    setSalvando(chave); setErro("");
    try {
      const r = await api<any>("/tempo/tipo", { method: "PUT", body: JSON.stringify({ chave, tipo, grau }) });
      aplicar(r);
      if (!GRAUS[tipo] || grau) setAberto(null);
      onMudou?.();
    } catch {
      setErro("Não foi possível salvar o tipo. Tente de novo.");
    } finally {
      setSalvando(null);
    }
  };

  const ps: any[] = q?.periodos || [];
  if (!ps.length) return null;
  const tot: any[] = q?.totais || [];
  const rot = (v: string) => tipos.find((t) => t.valor === v)?.rotulo || v;
  const base = (q?.parametros || []).find((p: any[]) => p[0] === "Base do cálculo")?.[1];

  return (
    <Recolhivel titulo="Tempo de contribuição: períodos" resumo={`${ps.length} períodos · ${tot[0] ? amd(tot[0].convertido) : ""}`} testID={testID}>
      <Text style={s.ajuda}>Escolha o tipo de cada vínculo. O que o sistema já reconheceu vem preenchido (sugestão). O cálculo usa essa classificação e o relatório mostra também os outros cenários.</Text>
      {base ? <Text style={s.base} testID={`${testID}-base`}>Base do cálculo: {base}</Text> : null}
      {ps.map((p) => (
        <View key={p.chave} style={s.card} testID={`${testID}-periodo-${p.n}`}>
          <View style={s.top}>
            <Text style={s.nome} numberOfLines={2}>{p.n}. {p.descricao}</Text>
            <Pressable onPress={() => setAberto(aberto === p.chave ? null : p.chave)} style={[s.tipo, p.origem === "cliente" ? s.tipoOk : s.tipoSug]}
              hitSlop={8} testID={`${testID}-tipo-${p.n}`} accessibilityRole="button">
              <Text style={s.tipoTxt}>{p.contagem}{p.origem === "cliente" ? "" : " · sugerido"} ▾</Text>
            </Pressable>
          </View>
          <Text style={s.small}>{p.inicio} a {p.fim} · simples {amd(p.simples)} · fator {p.fator} · convertido {amd(p.convertido)} · carência {p.carencia}{p.idade !== "" ? ` · ${p.idade} anos` : ""}</Text>
          {p.motivo ? <Text style={s.motivo}>{p.motivo}</Text> : null}
          {p.prova ? <Text style={[s.small, { color: p.prova.tem ? colors.success : colors.warning }]} testID={`${testID}-prova-${p.n}`}>{p.prova.tem ? "✓ Prova enviada: " : "Falta a prova: "}{p.prova.pede}</Text> : null}
          {aberto === p.chave ? (
            <View style={s.opcoes}>
              {salvando === p.chave ? <ActivityIndicator color={colors.brandPrimary} /> : null}
              <View style={s.linha}>
                {tipos.map((t) => (
                  <Pressable key={t.valor} onPress={() => escolher(p.chave, t.valor)} style={[s.chip, p.tipo === t.valor && s.chipOn]} testID={`${testID}-op-${p.n}-${t.valor}`}>
                    <Text style={[s.chipTxt, p.tipo === t.valor && s.chipTxtOn]}>{t.rotulo}</Text>
                  </Pressable>
                ))}
              </View>
              {GRAUS[p.tipo] ? (
                <View style={s.linha}>
                  <Text style={s.small}>{p.tipo === "especial" ? "Anos exigidos:" : "Grau:"}</Text>
                  {GRAUS[p.tipo].map((g) => (
                    <Pressable key={g} onPress={() => escolher(p.chave, p.tipo, g)} style={[s.chip, String(p.grau) === g && s.chipOn]} testID={`${testID}-grau-${p.n}-${g}`}>
                      <Text style={[s.chipTxt, String(p.grau) === g && s.chipTxtOn]}>{g}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
            </View>
          ) : null}
        </View>
      ))}
      {erro ? <Text style={s.erro}>{erro}</Text> : null}
      {provas.some((p) => !p.tem) ? (
        <View style={s.provas} testID={`${testID}-provas`}>
          <Text style={s.nome}>Documentos para comprovar os tipos</Text>
          {provas.filter((p) => !p.tem).map((p) => (
            <View key={p.tipo} style={s.provaLinha}>
              <Text style={[s.small, { flex: 1, color: colors.onSurface }]}>{p.rotulo}: {p.pede}</Text>
              <Pressable onPress={() => router.push({ pathname: "/documents", params: { kind: p.kind } })} style={s.enviar} testID={`${testID}-enviar-${p.tipo}`} accessibilityRole="button">
                <Text style={s.chipTxtOn}>Enviar</Text>
              </Pressable>
            </View>
          ))}
        </View>
      ) : null}
      {cen.length ? (
        <View style={{ gap: spacing.xs }} testID={`${testID}-cenarios`}>
          <Text style={s.nome}>Com e sem cada tipo</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
            {cen.map((c, i) => (
              <View key={i} style={[s.cen, i === 0 && s.cenOn]} testID={`${testID}-cenario-${i}`}>
                <Text style={s.cenTit}>{c.rotulo}</Text>
                <Text style={[s.cenSit, { color: c.situacao.startsWith("Já") ? colors.success : colors.onSurface }]}>{c.situacao}</Text>
                {c.regra ? <Text style={s.small}>{c.regra}</Text> : null}
                {c.valor_centavos ? <Text style={s.cenVal}>R$ {(c.valor_centavos / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</Text> : null}
                {c.tempo ? <Text style={s.small}>Tempo: {amd(c.tempo)}</Text> : null}
                <Text style={s.small}>Base: {c.base}</Text>
              </View>
            ))}
          </ScrollView>
        </View>
      ) : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false}>
        <View style={s.tabela} testID={`${testID}-totais`}>
          <View style={[s.tr, s.th]}>
            {["Totais", "Simples", "Convertido", "Carência", "Idade"].map((h, i) => <Text key={h} style={[s.td, s.thTxt, i === 0 && s.td0]}>{h}</Text>)}
          </View>
          {tot.map((t, i) => (
            <View key={i} style={s.tr}>
              <Text style={[s.td, s.td0, { fontWeight: "700" }]}>{t.rotulo}</Text>
              <Text style={s.td}>{amd(t.simples)}</Text>
              <Text style={s.td}>{amd(t.convertido)}</Text>
              <Text style={s.td}>{t.carencia}</Text>
              <Text style={s.td}>{t.idade}</Text>
            </View>
          ))}
        </View>
      </ScrollView>
      <Text style={s.small}>Os tipos {tipos.map((t) => rot(t.valor)).join(", ")} mudam as regras analisadas. Na dúvida, mantenha a sugestão e fale com a equipe.</Text>
    </Recolhivel>
  );
}

const s = StyleSheet.create({
  ajuda: { fontSize: fontSize.sm, color: colors.muted },
  base: { fontSize: fontSize.sm, color: colors.brandPrimary, fontWeight: "700" },
  card: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, gap: 4, backgroundColor: colors.surface },
  top: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.sm },
  nome: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  tipo: { borderRadius: radius.pill, paddingHorizontal: 10, minHeight: 32, justifyContent: "center", borderWidth: 1 },
  tipoOk: { borderColor: colors.success },
  tipoSug: { borderColor: colors.warning, borderStyle: "dashed" },
  tipoTxt: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  motivo: { fontSize: fontSize.sm, color: colors.onSurface, fontStyle: "italic" },
  opcoes: { gap: spacing.xs, paddingTop: spacing.xs },
  linha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, alignItems: "center" },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: 12, minHeight: 36, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipTxt: { fontSize: fontSize.sm, color: colors.onSurface },
  chipTxtOn: { color: colors.onBrandPrimary, fontWeight: "700" },
  provas: { gap: spacing.xs, borderWidth: 1, borderColor: colors.warning, borderRadius: radius.md, padding: spacing.sm },
  provaLinha: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  enviar: { backgroundColor: colors.brandPrimary, borderRadius: radius.pill, paddingHorizontal: 16, minHeight: 40, justifyContent: "center" },
  cen: { width: 200, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, gap: 2, backgroundColor: colors.surface },
  cenOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  cenTit: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  cenSit: { fontSize: fontSize.base, fontWeight: "800" },
  cenVal: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  erro: { fontSize: fontSize.sm, color: colors.error },
  tabela: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, overflow: "hidden" },
  tr: { flexDirection: "row", borderBottomWidth: 1, borderColor: colors.border },
  th: { backgroundColor: colors.brandPrimary },
  thTxt: { color: colors.onBrandPrimary, fontWeight: "700" },
  td: { width: 96, paddingVertical: 6, paddingHorizontal: 6, fontSize: fontSize.sm, color: colors.onSurface },
  td0: { width: 170 },
});
