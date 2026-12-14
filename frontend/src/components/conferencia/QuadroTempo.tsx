import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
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

  useEffect(() => {
    api<any>("/tempo/quadro").then((r) => { setQ(r?.quadro || null); setTipos(r?.tipos || []); }).catch(() => setQ(null));
  }, []);

  const escolher = async (chave: string, tipo: string, grau?: string) => {
    setSalvando(chave); setErro("");
    try {
      const r = await api<any>("/tempo/tipo", { method: "PUT", body: JSON.stringify({ chave, tipo, grau }) });
      setQ(r?.quadro || null);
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
  erro: { fontSize: fontSize.sm, color: colors.error },
  tabela: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, overflow: "hidden" },
  tr: { flexDirection: "row", borderBottomWidth: 1, borderColor: colors.border },
  th: { backgroundColor: colors.brandPrimary },
  thTxt: { color: colors.onBrandPrimary, fontWeight: "700" },
  td: { width: 96, paddingVertical: 6, paddingHorizontal: 6, fontSize: fontSize.sm, color: colors.onSurface },
  td0: { width: 170 },
});
