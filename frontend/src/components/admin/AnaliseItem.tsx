import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const OBRIG: Record<string, [string, string][]> = {
  ato: [["numero", "número do ato"], ["data", "data do ato"], ["vigencia_inicio", "início da vigência"], ["fonte", "fonte oficial"]],
  tese: [["enunciado", "texto da tese"], ["requisitos", "requisitos"], ["ato_fundamento", "norma de fundamento"]],
  ficha: [], ponto: [["responsavel", "responsável"]],
};
const vazio = (v?: string) => !v || !v.trim() || v.toUpperCase().includes("PREENCHER") || v.toUpperCase() === "A DEFINIR";
const dataOk = (v?: string) => /^\d{4}-\d{2}-\d{2}$/.test(String(v || ""));

/** O que a curadoria precisa ver: o texto, a aplicação jurídica e a lógica que leva à aprovação ou à recusa. */
export function AnaliseItem({ x, f, atos, aut }: { x: any; f: Record<string, string>; atos: Record<string, string>; aut: { curador: string; parecer: string } }) {
  const texto = x.tipo === "tese" ? f.enunciado : x.tipo === "ato" ? [x.titulo, f.numero && `nº ${f.numero}`, f.data && `de ${f.data}`].filter(Boolean).join(" ") : f.observacao || x.titulo;
  const fund = f.ato_fundamento ? `${f.ato_fundamento}${atos[f.ato_fundamento] ? ` — ${atos[f.ato_fundamento]}` : " (não encontrado na base)"}` : "";
  const orig = x.origem || {};
  const aplica = x.tipo === "tese"
    ? [orig.orgao && `Órgão: ${orig.orgao}${orig.processo ? ` · ${orig.processo}` : ""}${orig.data_decisao ? ` · ${orig.data_decisao}` : ""}`, f.requisitos && `Aplica-se quando: ${f.requisitos}`, fund && `Fundamento: ${fund}`, f.nao_afirma && `Limites (não afirma): ${f.nao_afirma}`].filter(Boolean)
    : x.tipo === "ato" ? [f.observacao && `Regula: ${f.observacao}`, f.vigencia_inicio && `Vale desde ${f.vigencia_inicio}`, f.fonte && `Fonte: ${f.fonte}`].filter(Boolean)
    : [f.responsavel ? `Responsável: ${f.responsavel}` : ""].filter(Boolean);
  const regras: { ok: boolean; t: string }[] = (OBRIG[x.tipo] || []).map(([k, rot]) => ({ ok: !vazio(f[k]), t: `Preencher ${rot}` }));
  if (x.tipo === "ato") regras.push({ ok: dataOk(f.data) && dataOk(f.vigencia_inicio), t: "Datas no formato AAAA-MM-DD" });
  if (x.tipo === "tese") regras.push({ ok: !!atos[f.ato_fundamento], t: "Norma de fundamento existente e aprovada na base" });
  regras.push({ ok: aut.curador.trim().length >= 3 && aut.parecer.trim().length >= 10, t: "Curador responsável e parecer (mín. 10 letras) para aprovar ou recusar" });
  const pode = regras.every((r) => r.ok);
  return (
    <View style={s.box} testID={`curadoria-${x.codigo}-analise`}>
      <Text style={s.h}>Texto</Text>
      <Text style={s.p}>{texto || "Sem texto ainda: preencha abaixo."}</Text>
      <Text style={s.h}>Aplicação jurídica</Text>
      {aplica.length ? aplica.map((a) => <Text key={a} style={s.p}>• {a}</Text>) : <Text style={s.p}>Sem requisitos ou fundamento informados.</Text>}
      <Text style={s.h}>Lógica de aprovação ou recusa</Text>
      {regras.map((r) => <Text key={r.t} style={[s.p, { color: r.ok ? colors.success : colors.error }]}>{r.ok ? "✓" : "✗"} {r.t}</Text>)}
      <Text style={[s.res, { color: pode ? colors.success : colors.warning }]} testID={`curadoria-${x.codigo}-veredito`}>
        {pode ? "Pode ser aprovado: depois de aprovado entra na base e passa a ser citado nos relatórios e peças."
          : "Ainda não pode ser aprovado: complete o que está em vermelho. Recuse se o texto não tiver fonte oficial ou não servir aos serviços."}
      </Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: 4, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary },
  h: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, marginTop: 4 },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.onSurface },
  res: { fontSize: fontSize.sm, fontWeight: "800", marginTop: 6, lineHeight: 20 },
});
