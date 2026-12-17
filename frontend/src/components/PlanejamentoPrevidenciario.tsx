import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";
import { brl } from "@/src/components/SalariosContribuicao";

type Cen = { id: string; nome: string; categoria: string; salario: number };
type Regra = { regra: string; data: string; idade: string; valor: number | null; custo_ate: number; meses_ate: number; percentual: number | null };
type Res = { id: string; nome: string; categoria_texto: string; mensal: number; base: number; regras: Regra[]; primeira: Regra | null; maior: Regra | null };
type Plano = { cenarios_cfg: Cen[]; categorias: { id: string; nome: string }[]; resultados: Res[]; falta: string[]; avisos: string[]; piso: number; teto: number;
  media_hoje?: number; tempo_hoje?: string; sem_salarios?: boolean; media_corrigida?: boolean };
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return "Não foi possível calcular agora."; } };
// "1.250,90" e "1250,90" (vírgula decimal); sem vírgula, "1300.50" (ponto com 1 ou 2 casas) é decimal
const num = (t: string) => Number(!t.includes(",") && /\.\d{1,2}$/.test(t) ? t.replace(/\.(?=\d{3}(\D|$))/g, "") : t.replace(/\./g, "").replace(",", ".")) || 0;

/** Valor em reais: guarda o texto digitado (a vírgula não some) e entrega o número. */
function CampoValor({ valor, onValor, placeholder, testID, style }: { valor: number; onValor: (v: number) => void; placeholder: string; testID: string; style: any }) {
  const [t, setT] = useState(valor ? valor.toFixed(2).replace(".", ",") : "");
  return <TextInput value={t} onChangeText={(x) => { setT(x); onValor(num(x)); }} keyboardType="decimal-pad" style={style} placeholder={placeholder} placeholderTextColor={colors.muted} testID={testID} />;
}

/** Planejamento previdenciário: foco em quando vai se aposentar, quanto vai receber e quanto contribuir até lá, comparando cenários. */
export function PlanejamentoPrevidenciario({ casoId }: { casoId: string }) {
  const router = useRouter();
  const url = `/casos/${encodeURIComponent(casoId)}/planejamento`;
  const [d, setD] = useState<Plano | null>(null);
  const [cens, setCens] = useState<Cen[]>([]);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [aberto, setAberto] = useState<string>("");
  const aplicar = (x: Plano) => { setD(x); setCens(x.cenarios_cfg); };
  const carregar = useCallback(() => { api<Plano>(url).then(aplicar).catch((e) => setErro(erroTxt(e))); }, [url]);
  useEffect(carregar, [carregar]);
  const salvar = async (lista: Cen[]) => {
    setBusy(true); setErro("");
    try { aplicar(await api<Plano>(url, { method: "PUT", body: JSON.stringify({ cenarios: lista }) })); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const mudar = (i: number, p: Partial<Cen>) => setCens((l) => l.map((c, k) => (k === i ? { ...c, ...p } : c)));
  if (!d) return erro ? <Text style={s.erro}>{erro}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const res = d.resultados;
  const melhor = res.reduce<Res | null>((a, r) => (r.maior && (!a?.maior || r.maior.valor! > a.maior.valor!) ? r : a), null);

  return (
    <View style={{ gap: spacing.md }} testID="planejamento">
      <View style={s.card}>
        <Text style={s.h}>Quando você vai se aposentar</Text>
        <Text style={s.p}>O foco é o futuro: em cada cenário de contribuição, a data em que cumpre cada regra, o valor estimado e quanto vai pagar até lá.</Text>
        {d.tempo_hoje ? <Text style={s.p}>Hoje: {d.tempo_hoje} de contribuição · média {d.media_hoje ? brl(d.media_hoje) : "sem salários lançados"}{d.media_corrigida ? " (corrigida)" : ""}.</Text> : null}
      </View>
      {d.falta.length ? (
        <View style={s.card} testID="plan-falta">
          <Text style={s.erro}>Para planejar, informe em Tempo de contribuição: {d.falta.join(", ")}.</Text>
          <Pressable onPress={() => router.push({ pathname: "/periodos", params: { caso: casoId } } as never)} style={s.bt} testID="plan-ir-periodos" accessibilityRole="button">
            <Text style={s.btT}>Abrir Tempo de contribuição</Text>
          </Pressable>
        </View>
      ) : null}
      {d.sem_salarios && !d.falta.length ? <Text style={s.aviso} testID="plan-sem-salarios">Sem salários lançados: os valores usam só a base de cada cenário. Traga os salários do CNIS em Salários de contribuição para um valor mais fiel.</Text> : null}

      <View style={s.card} testID="plan-cenarios">
        <Text style={s.h2}>Cenários</Text>
        {cens.map((c, i) => (
          <View key={c.id} style={s.cen} testID={`plan-cen-${i + 1}`}>
            <TextInput value={c.nome} onChangeText={(t) => mudar(i, { nome: t })} style={s.in} placeholder="Nome do cenário" placeholderTextColor={colors.muted} testID={`plan-cen-${i + 1}-nome`} />
            <View style={s.chips}>
              {d.categorias.map((k) => (
                <Pressable key={k.id} onPress={() => mudar(i, { categoria: k.id })} style={[s.chip, c.categoria === k.id && s.chipOn]} testID={`plan-cen-${i + 1}-cat-${k.id}`}
                  accessibilityRole="button" accessibilityState={{ selected: c.categoria === k.id }}>
                  <Text style={[s.chipT, c.categoria === k.id && s.chipTOn]}>{k.nome}</Text>
                </Pressable>
              ))}
            </View>
            {["individual", "empregado"].includes(c.categoria) ? (
              <View style={s.linha}>
                <Text style={s.p}>Salário de contribuição (R$)</Text>
                <CampoValor key={`${c.id}-${c.categoria}`} valor={c.salario} onValor={(v) => mudar(i, { salario: v })} style={[s.in, { flex: 1 }]}
                  placeholder={`entre ${brl(d.piso)} e ${brl(d.teto)}`} testID={`plan-cen-${i + 1}-salario`} />
              </View>
            ) : null}
            {cens.length > 1 ? (
              <Pressable onPress={() => setCens((l) => l.filter((_, k) => k !== i))} style={s.lnk} testID={`plan-cen-${i + 1}-remover`} accessibilityRole="button">
                <Text style={s.lnkT}>Remover cenário</Text>
              </Pressable>
            ) : null}
          </View>
        ))}
        <View style={s.linha}>
          {cens.length < 6 ? (
            <Pressable onPress={() => setCens((l) => [...l, { id: `c${Date.now() % 100000}`, nome: "Novo cenário", categoria: "individual", salario: d.piso }])} style={s.bt2} testID="plan-add" accessibilityRole="button">
              <Text style={s.bt2T}>+ Cenário</Text>
            </Pressable>
          ) : null}
          <Pressable onPress={() => salvar(cens)} disabled={busy} style={[s.bt, { flex: 1 }]} testID="plan-calcular" accessibilityRole="button">
            <Text style={s.btT}>{busy ? "Calculando…" : "Salvar e calcular"}</Text>
          </Pressable>
        </View>
        {erro ? <Text style={s.erro}>{erro}</Text> : null}
      </View>

      {res.length ? (
        <View style={s.card} testID="plan-comparativo">
          <Text style={s.h2}>Comparativo</Text>
          {res.map((r, i) => (
            <View key={r.id} style={[s.res, melhor?.id === r.id && s.resOn]} testID={`plan-res-${i + 1}`}>
              <Text style={s.lab}>{r.nome}{melhor?.id === r.id ? " · maior valor" : ""}</Text>
              <Text style={s.p}>{r.categoria_texto}{r.mensal ? ` · paga ${brl(r.mensal)} por mês` : ""}</Text>
              <Text style={s.item}>1ª aposentadoria: {r.primeira ? `${r.primeira.data} · ${r.primeira.regra} · ${r.primeira.valor ? brl(r.primeira.valor) : "—"}` : "nenhuma regra cumprida neste cenário"}</Text>
              {r.maior ? <Text style={s.item}>Maior valor: {brl(r.maior.valor || 0)} em {r.maior.data} ({r.maior.regra}){r.maior.custo_ate ? ` · contribui ${brl(r.maior.custo_ate)} até lá` : ""}</Text> : null}
              <Pressable onPress={() => setAberto(aberto === r.id ? "" : r.id)} style={s.lnk} testID={`plan-res-${i + 1}-detalhe`} accessibilityRole="button">
                <Text style={s.lnkT}>{aberto === r.id ? "Ocultar regras" : `Ver as ${r.regras.length} regras`}</Text>
              </Pressable>
              {aberto === r.id ? r.regras.map((g) => (
                <Text key={g.regra} style={s.p}>• {g.regra}: {g.data}{g.idade ? ` (idade ${g.idade})` : ""} · {g.valor ? brl(g.valor) : "—"}{g.custo_ate ? ` · contribui ${brl(g.custo_ate)}` : ""}</Text>
              )) : null}
            </View>
          ))}
          <Pressable onPress={async () => setErro(await abrirRelatorio(`${url}/relatorio-link`))} style={s.bt} testID="plan-pdf" accessibilityRole="button">
            <Text style={s.btT}>Relatório em PDF para o cliente</Text>
          </Pressable>
        </View>
      ) : null}
      {d.avisos.map((a) => <Text key={a} style={s.p}>{a}</Text>)}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  item: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  lab: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  aviso: { fontSize: fontSize.sm, color: colors.warning, fontWeight: "700" },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  cen: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, maxWidth: "100%" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" },
  res: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  resOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  bt2: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  bt2T: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  lnk: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  lnkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
