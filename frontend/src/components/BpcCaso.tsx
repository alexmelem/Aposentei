import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";
import { brl } from "@/src/components/SalariosContribuicao";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { Dica } from "@/src/components/ui/Dica";

type Membro = { name: string; relation: string; civil: string; income: number; min_benefit: boolean };
type Gasto = { categoria: string; descricao: string; valor: number; sus: boolean };
type Dados = { nascimento: string; condicao: "idoso" | "deficiencia"; deficiencia: { longo_prazo: boolean; laudos: boolean; descricao: string; cid: string };
  cadunico: { inscrito: boolean; atualizado_em: string }; gastos: Gasto[]; moradia: { tipo: string; comodos: number; sem_saneamento: boolean; risco: boolean; obs: string } };
type Req = { id: string; titulo: string; status: "ok" | "atencao" | "falta" | "informar"; texto: string; fundamento: string };
type Resp = { dados: Partial<Dados>; familia_in: { own_income?: number; own_civil?: string; members?: Membro[] }; familia: any;
  avaliacao: { requisitos: Req[]; situacao: string; documentos: { kind: string; titulo: string; enviado: boolean }[]; relatorio_social: string; renda: any };
  categorias_gasto: { id: string; nome: string }[]; relations: { key: string; label: string }[]; civil: { key: string; label: string }[]; aviso: string };
const VAZIO: Dados = { nascimento: "", condicao: "idoso", deficiencia: { longo_prazo: false, laudos: false, descricao: "", cid: "" }, cadunico: { inscrito: false, atualizado_em: "" },
  gastos: [], moradia: { tipo: "", comodos: 0, sem_saneamento: false, risco: false, obs: "" } };
const br = (iso: string) => (iso ? iso.split("-").reverse().join("/") : "");
const iso = (t: string) => { const m = t.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
// "1.250,90" e "1250,90" (vírgula decimal); sem vírgula, "1300.50" (ponto com 1 ou 2 casas) é decimal
const num = (t: string) => Number(!t.includes(",") && /\.\d{1,2}$/.test(t) ? t.replace(/\.(?=\d{3}(\D|$))/g, "") : t.replace(/\./g, "").replace(",", ".")) || 0;
const COR = { ok: colors.success, atencao: colors.warning, falta: colors.error, informar: colors.muted };
const TXT = { ok: "Cumpre", atencao: "Reforçar", falta: "Falta", informar: "Informar" };
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return "Não foi possível salvar agora."; } };

/** Valor em reais: guarda o texto digitado (a vírgula não some) e entrega o número. */
function CampoValor({ valor, onValor, placeholder, testID, style }: { valor: number; onValor: (v: number) => void; placeholder: string; testID: string; style: any }) {
  const [t, setT] = useState(valor ? valor.toFixed(2).replace(".", ",") : "");
  return <TextInput value={t} onChangeText={(x) => { setT(x); onValor(num(x)); }} keyboardType="decimal-pad" style={style} placeholder={placeholder} placeholderTextColor={colors.muted} testID={testID} />;
}

/** BPC/LOAS do caso: o foco são as condições sociais (família, renda, deficiência ou idade, CadÚnico e gastos), não o CNIS. */
export function BpcCaso({ casoId }: { casoId: string }) {
  const url = `/casos/${encodeURIComponent(casoId)}/bpc`;
  const [r, setR] = useState<Resp | null>(null);
  const [d, setD] = useState<Dados>(VAZIO);
  const [nascTxt, setNascTxt] = useState("");
  const [cadTxt, setCadTxt] = useState("");
  const [renda, setRenda] = useState("");
  const [mem, setMem] = useState<Membro[]>([]);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const aplicar = (x: Resp) => {
    const dd = { ...VAZIO, ...x.dados, deficiencia: { ...VAZIO.deficiencia, ...(x.dados.deficiencia || {}) }, cadunico: { ...VAZIO.cadunico, ...(x.dados.cadunico || {}) },
      moradia: { ...VAZIO.moradia, ...(x.dados.moradia || {}) }, gastos: x.dados.gastos || [] } as Dados;
    setR(x); setD(dd); setNascTxt(br(dd.nascimento)); setCadTxt(br(dd.cadunico.atualizado_em));
    setRenda(x.familia_in.own_income ? x.familia_in.own_income.toFixed(2).replace(".", ",") : ""); setMem(x.familia_in.members || []);
  };
  const carregar = useCallback(() => { api<Resp>(url).then(aplicar).catch((e) => setErro(erroTxt(e))); }, [url]);
  useEffect(carregar, [carregar]);
  const salvar = async () => {
    if ((nascTxt && !iso(nascTxt)) || (cadTxt && !iso(cadTxt))) { setErro("Datas no formato DD/MM/AAAA."); return; }
    if (mem.some((m) => !m.name.trim())) { setErro("Informe o nome de cada pessoa da família."); return; }
    setBusy(true); setErro("");
    try {
      aplicar(await api<Resp>(url, { method: "PUT", body: JSON.stringify({ ...d, nascimento: iso(nascTxt), cadunico: { ...d.cadunico, atualizado_em: iso(cadTxt) },
        familia: { own_income: num(renda), own_civil: r?.familia_in.own_civil || "", members: mem } }) }));
    } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  if (!r) return erro ? <Text style={s.erro}>{erro}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const av = r.avaliacao;
  const chk = (on: boolean, rot: string, f: () => void, id: string) => (
    <Pressable onPress={f} style={s.chk} testID={id} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
      <Text style={[s.box, on && s.boxOn]}>{on ? "✓" : ""}</Text><Text style={[s.item, { flex: 1 }]}>{rot}</Text>
    </Pressable>
  );
  const chip = (on: boolean, rot: string, f: () => void, id: string) => (
    <Pressable key={id} onPress={f} style={[s.chip, on && s.chipOn]} testID={id} accessibilityRole="button" accessibilityState={{ selected: on }}>
      <Text style={[s.chipT, on && s.chipTOn]}>{rot}</Text>
    </Pressable>
  );
  const setM = (i: number, p: Partial<Membro>) => setMem((l) => l.map((m, k) => (k === i ? { ...m, ...p } : m)));
  const setG = (i: number, p: Partial<Gasto>) => setD((x) => ({ ...x, gastos: x.gastos.map((g, k) => (k === i ? { ...g, ...p } : g)) }));

  return (
    <View style={{ gap: spacing.md }} testID="bpc-caso">
      <View style={[s.card, { borderColor: av.requisitos.some((q) => q.status === "falta") ? colors.error : colors.success }]} testID="bpc-resultado">
        <Text style={s.h}>{av.situacao}</Text>
        <Dica termos={["BPC", "DER", "DIB", "Crédito"]} testID="bpc-gl" />
        {av.requisitos.map((q) => (
          <View key={q.id} style={s.req} testID={`bpc-req-${q.id}`}>
            <Text style={[s.pill, { color: COR[q.status], borderColor: COR[q.status] }]}>{TXT[q.status]}</Text>
            <View style={{ flex: 1 }}><Text style={s.lab}>{q.titulo}</Text><Text style={s.p}>{q.texto}</Text><Text style={s.fund}>{q.fundamento}</Text></View>
          </View>
        ))}
      </View>

      <View style={s.card}>
        <Text style={s.h2}>Quem pede</Text>
        <View style={s.chips}>
          {chip(d.condicao === "idoso", "Idoso (65 anos ou mais)", () => setD({ ...d, condicao: "idoso" }), "bpc-cond-idoso")}
          {chip(d.condicao === "deficiencia", "Pessoa com deficiência", () => setD({ ...d, condicao: "deficiencia" }), "bpc-cond-deficiencia")}
        </View>
        <TextInput value={nascTxt} onChangeText={setNascTxt} placeholder="Nascimento DD/MM/AAAA" placeholderTextColor={colors.muted} style={s.in} keyboardType="numbers-and-punctuation" testID="bpc-nascimento" />
        {d.condicao === "deficiencia" ? (<>
          {chk(d.deficiencia.longo_prazo, "O impedimento dura ou deve durar 2 anos ou mais", () => setD({ ...d, deficiencia: { ...d.deficiencia, longo_prazo: !d.deficiencia.longo_prazo } }), "bpc-def-longo")}
          {chk(d.deficiencia.laudos, "Tem laudos médicos com CID e limitações", () => setD({ ...d, deficiencia: { ...d.deficiencia, laudos: !d.deficiencia.laudos } }), "bpc-def-laudos")}
          <TextInput value={d.deficiencia.descricao} onChangeText={(t) => setD({ ...d, deficiencia: { ...d.deficiencia, descricao: t } })} placeholder="Qual a deficiência e o que dificulta no dia a dia"
            placeholderTextColor={colors.muted} style={[s.in, { minHeight: 72 }]} multiline testID="bpc-def-descricao" />
          <TextInput value={d.deficiencia.cid} onChangeText={(t) => setD({ ...d, deficiencia: { ...d.deficiencia, cid: t } })} placeholder="CID (se souber)" placeholderTextColor={colors.muted} style={s.in} testID="bpc-def-cid" />
        </>) : null}
      </View>

      <View style={s.card}>
        <Text style={s.h2}>Família que mora junto</Text>
        <Text style={s.p}>Entram na conta: cônjuge ou companheiro, pais, madrasta ou padrasto, irmãos, filhos e enteados solteiros e menores tutelados que moram na mesma casa.</Text>
        <TextInput value={renda} onChangeText={setRenda} placeholder="Renda mensal de quem pede (R$)" placeholderTextColor={colors.muted} style={s.in} keyboardType="decimal-pad" testID="bpc-renda-propria" />
        {mem.map((m, i) => (
          <View key={`${i}-${mem.length}`} style={s.sub} testID={`bpc-membro-${i + 1}`}>
            <TextInput value={m.name} onChangeText={(t) => setM(i, { name: t })} placeholder="Nome" placeholderTextColor={colors.muted} style={s.in} testID={`bpc-membro-${i + 1}-nome`} />
            <View style={s.chips}>{r.relations.map((x) => chip(m.relation === x.key, x.label, () => setM(i, { relation: x.key }), `bpc-membro-${i + 1}-rel-${x.key}`))}</View>
            <View style={s.chips}>{r.civil.map((x) => chip(m.civil === x.key, x.label, () => setM(i, { civil: x.key }), `bpc-membro-${i + 1}-civ-${x.key}`))}</View>
            <CampoValor valor={m.income} onValor={(v) => setM(i, { income: v })} placeholder="Renda mensal (R$)" style={s.in} testID={`bpc-membro-${i + 1}-renda`} />
            {chk(m.min_benefit, "Recebe BPC ou benefício de 1 salário mínimo sendo idoso ou PcD (fica fora da conta)", () => setM(i, { min_benefit: !m.min_benefit }), `bpc-membro-${i + 1}-minimo`)}
            <Pressable onPress={() => setMem((l) => l.filter((_, k) => k !== i))} style={s.lnk} testID={`bpc-membro-${i + 1}-remover`} accessibilityRole="button"><Text style={s.lnkT}>Remover pessoa</Text></Pressable>
          </View>
        ))}
        <Pressable onPress={() => setMem((l) => [...l, { name: "", relation: r.relations[0]?.key || "outro", civil: "solteiro", income: 0, min_benefit: false }])} style={s.bt2} testID="bpc-membro-add" accessibilityRole="button">
          <Text style={s.bt2T}>+ Pessoa da família</Text>
        </Pressable>
        <Text style={s.item} testID="bpc-renda-resumo">Renda por pessoa: {brl(av.renda.por_pessoa)} (limite {brl(av.renda.limite_quarto)}){av.renda.gastos_dedutiveis ? ` · com gastos: ${brl(av.renda.por_pessoa_com_gastos)}` : ""}</Text>
      </View>

      <View style={s.card}>
        <Text style={s.h2}>CadÚnico</Text>
        {chk(d.cadunico.inscrito, "A família está inscrita no CadÚnico", () => setD({ ...d, cadunico: { ...d.cadunico, inscrito: !d.cadunico.inscrito } }), "bpc-cad-inscrito")}
        {d.cadunico.inscrito ? <TextInput value={cadTxt} onChangeText={setCadTxt} placeholder="Última atualização DD/MM/AAAA" placeholderTextColor={colors.muted} style={s.in} testID="bpc-cad-data" /> : null}
      </View>

      <View style={s.card}>
        <Text style={s.h2}>Gastos que mostram a necessidade</Text>
        {d.gastos.map((g, i) => (
          <View key={`${i}-${d.gastos.length}`} style={s.sub} testID={`bpc-gasto-${i + 1}`}>
            <View style={s.chips}>{r.categorias_gasto.map((x) => chip(g.categoria === x.id, x.nome, () => setG(i, { categoria: x.id }), `bpc-gasto-${i + 1}-cat-${x.id}`))}</View>
            <TextInput value={g.descricao} onChangeText={(t) => setG(i, { descricao: t })} placeholder="O quê (ex.: insulina, fralda geriátrica)" placeholderTextColor={colors.muted} style={s.in} testID={`bpc-gasto-${i + 1}-desc`} />
            <CampoValor valor={g.valor} onValor={(v) => setG(i, { valor: v })} placeholder="Valor por mês (R$)" style={s.in} testID={`bpc-gasto-${i + 1}-valor`} />
            {chk(g.sus, "O SUS fornece este item (não desconta da renda)", () => setG(i, { sus: !g.sus }), `bpc-gasto-${i + 1}-sus`)}
            <Pressable onPress={() => setD((x) => ({ ...x, gastos: x.gastos.filter((_, k) => k !== i) }))} style={s.lnk} testID={`bpc-gasto-${i + 1}-remover`} accessibilityRole="button"><Text style={s.lnkT}>Remover gasto</Text></Pressable>
          </View>
        ))}
        <Pressable onPress={() => setD((x) => ({ ...x, gastos: [...x.gastos, { categoria: "remedio", descricao: "", valor: 0, sus: false }] }))} style={s.bt2} testID="bpc-gasto-add" accessibilityRole="button">
          <Text style={s.bt2T}>+ Gasto</Text>
        </Pressable>
      </View>

      <View style={s.card}>
        <Text style={s.h2}>Moradia (para o relatório social)</Text>
        <TextInput value={d.moradia.tipo} onChangeText={(t) => setD({ ...d, moradia: { ...d.moradia, tipo: t } })} placeholder="Tipo (própria, alugada, cedida, ocupação)" placeholderTextColor={colors.muted} style={s.in} testID="bpc-mor-tipo" />
        <TextInput value={d.moradia.comodos ? String(d.moradia.comodos) : ""} onChangeText={(t) => setD({ ...d, moradia: { ...d.moradia, comodos: Number(t.replace(/\D/g, "")) || 0 } })} placeholder="Número de cômodos"
          placeholderTextColor={colors.muted} style={s.in} keyboardType="number-pad" testID="bpc-mor-comodos" />
        {chk(d.moradia.sem_saneamento, "Sem saneamento básico", () => setD({ ...d, moradia: { ...d.moradia, sem_saneamento: !d.moradia.sem_saneamento } }), "bpc-mor-saneamento")}
        {chk(d.moradia.risco, "Área de risco", () => setD({ ...d, moradia: { ...d.moradia, risco: !d.moradia.risco } }), "bpc-mor-risco")}
        <TextInput value={d.moradia.obs} onChangeText={(t) => setD({ ...d, moradia: { ...d.moradia, obs: t } })} placeholder="Outras condições (acessibilidade, cuidados de terceiros…)" placeholderTextColor={colors.muted}
          style={[s.in, { minHeight: 72 }]} multiline testID="bpc-mor-obs" />
      </View>

      <Pressable onPress={salvar} disabled={busy} style={s.bt} testID="bpc-salvar" accessibilityRole="button"><Text style={s.btT}>{busy ? "Analisando…" : "Salvar e analisar"}</Text></Pressable>
      {erro ? <Text style={s.erro} testID="bpc-erro">{erro}</Text> : null}

      <View style={s.card} testID="bpc-relatorio">
        <Text style={s.h2}>Relatório social</Text>
        <Text style={s.item}>{av.relatorio_social}</Text>
        <Text style={s.h2}>Documentos para o pedido · {av.documentos.filter((x) => x.enviado).length} de {av.documentos.length} enviados</Text>
        {av.documentos.map((x) => (
          <View key={x.kind} style={{ gap: spacing.xs }} testID={`bpc-doc-${x.kind}`}>
            <View style={s.chk}>
              <Text style={[s.lab, { color: x.enviado ? colors.success : colors.warning, width: 24 }]}>{x.enviado ? "✓" : "○"}</Text>
              <Text style={[s.item, { flex: 1 }]}>{x.titulo}{x.enviado ? "" : " · falta enviar"}</Text>
            </View>
            {!x.enviado ? <EnviarDoc kind={x.kind} caso={casoId} onSent={carregar} testID={`bpc-anexar-${x.kind}`} /> : null}
          </View>
        ))}
        <Pressable onPress={async () => setErro(await abrirRelatorio(`${url}/relatorio-link`))} style={s.bt} testID="bpc-pdf" accessibilityRole="button"><Text style={s.btT}>Relatório em PDF</Text></Pressable>
      </View>
      <Text style={s.p}>{r.aviso}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  sub: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  fund: { fontSize: 12, color: colors.muted, fontStyle: "italic" },
  item: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  req: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  pill: { fontSize: 12, fontWeight: "800", borderWidth: 1.5, borderRadius: 12, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden", minWidth: 72, textAlign: "center" },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  chk: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  box: { width: 24, height: 24, borderRadius: 4, borderWidth: 2, borderColor: colors.brandPrimary, textAlign: "center", fontWeight: "800", color: colors.onBrandPrimary, overflow: "hidden" },
  boxOn: { backgroundColor: colors.brandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  bt2: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary },
  bt2T: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  lnk: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  lnkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
