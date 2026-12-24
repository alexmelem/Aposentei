import { Dica } from "@/src/components/ui/Dica";
import { PensaoExtras } from "@/src/components/PensaoExtras";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Linking, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { AutoDocsTempo } from "@/src/components/AutoDocsTempo";
import { ResumoTempo } from "@/src/components/office/ResumoTempo";

type P = { pid: string; inicio: string; fim: string; empresa: string; tipo: string; indice: number; grau: string; deficiencia: string; def_inicio?: string; origem: string; documento: string; pagina: string; ajustado: boolean; desconsiderar?: boolean };
type Dep = { nome: string; parentesco: string; nascimento: string; uniao_anos: number };
type Pen = { ativo?: boolean; obito?: string; nome?: string; aposentado?: boolean; valor_aposentadoria?: number; acidente_trabalho?: boolean; dependentes?: Dep[] };
const PARENTESCO: [string, string][] = [["conjuge", "Cônjuge"], ["filho", "Filho(a)"], ["filho_invalido", "Filho(a) inválido"], ["pais", "Pai ou mãe"], ["irmao", "Irmão(ã)"]];
type Dados = { modo: "periodos" | "direto"; periodos: P[]; tempo_direto_dias: number; nascimento: string; sexo: string; deficiencia_alvo: string; originais_ids: string[]; resumo: any; historico?: Hist[]; incapacidade?: Inc; regra_escolhida?: string; pensao?: Pen; idx_especial: Record<string, Record<string, number>>; data_base?: string };
type Inc = { total_permanente?: boolean; temporaria?: boolean; sequela?: boolean; acidente_data?: string; categoria?: string; pericia_data?: string; pericia_hora?: string; dcb?: string; inicio?: string; acidente_trabalho?: boolean; doenca_grave?: boolean; ajuda_terceiro?: boolean; desempregado?: boolean; origem?: string };
type Hist = { hid: string; documento: string; arquivo: string; quando: string; texto: string; pids: string[]; desfeito: boolean };
type Form = { modo: "novo" | "alterar" | "ajustar" | "dividir"; empresa: string; inicio: string; fim: string; tipo: string; grau: string; def: string; temDef: boolean; defIni: string; corte: string; inicio2: string; tipo2: string; grau2: string; def2: string };
const DEF: [string, string][] = [["", "Sem deficiência"], ["leve", "Leve"], ["moderada", "Moderada"], ["grave", "Grave"]];

const dataBr = (x: string) => { const t = new Date(x); return isNaN(t.getTime()) ? "" : t.toLocaleDateString("pt-BR"); };
const br = (iso: string) => (iso ? iso.split("-").reverse().join("/") : "");
const iso = (b: string) => { const m = b.match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : ""; };
const mascara = (t: string) => t.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2})\/(\d{2})(\d)/, "$1/$2/$3");
const somaDia = (b: string, n: number) => { const i = iso(b); if (!i) return ""; const d = new Date(`${i}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return br(d.toISOString().slice(0, 10)); };
const TIPOS: Record<string, string> = { comum: "Período normal (comum)", especial: "Especial", professor: "Professor (magistério)", rural: "Rural" };
const OP_TIPOS: [string, string][] = [["comum", "Comum"], ["especial", "Especial"], ["professor", "Professor"], ["rural", "Rural"]];
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return String(e?.message || "Não foi possível salvar."); } };

/** Tempo de contribuição do caso, no modelo da tela de períodos: tabela com origem rastreável e ações ao lado. Apoio à conferência, não cálculo oficial. */
export function PeriodosContribuicao({ casoId, comResumo = false, onAbrirMedia, docsAbertos = false }: { casoId: string; comResumo?: boolean; onAbrirMedia?: () => void; docsAbertos?: boolean }) {
  const { width } = useWindowDimensions();
  const largo = width >= 960;
  const [d, setD] = useState<Dados | null>(null);
  const [sel, setSel] = useState<string>("");
  const [form, setForm] = useState<Form | null>(null);
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState(false);
  const [nasc, setNasc] = useState("");
  const [direto, setDireto] = useState("");
  const [confH, setConfH] = useState("");
  const [verHist, setVerHist] = useState(false);
  const [dii, setDii] = useState("");
  const [dac, setDac] = useState("");
  const [per2, setPer2] = useState({ data: "", hora: "", dcb: "" });  // perícia e fim do auxílio-doença (vão para o calendário)
  const [pen, setPen] = useState({ obito: "", nome: "", valor: "" });  // pensão por morte: dados do instituidor
  const [dep, setDep] = useState({ nome: "", parentesco: "conjuge", nasc: "", uniao: "" });
  const [verExtras, setVerExtras] = useState<boolean | null>(null);
  const [verRegras, setVerRegras] = useState(false);
  const [dBase, setDBase] = useState("");
  const url = `/casos/${encodeURIComponent(casoId)}/periodos`;
  useEffect(() => {
    api<Dados>(url).then((x) => { setD(x); setNasc(br(x.nascimento)); setDii(br(x.incapacidade?.inicio || "")); setDac(br(x.incapacidade?.acidente_data || ""));
      setPen({ obito: br(x.pensao?.obito || ""), nome: x.pensao?.nome || "", valor: x.pensao?.valor_aposentadoria ? String(x.pensao.valor_aposentadoria).replace(".", ",") : "" });
      setPer2({ data: br(x.incapacidade?.pericia_data || ""), hora: x.incapacidade?.pericia_hora || "", dcb: br(x.incapacidade?.dcb || "") }); setDireto(x.tempo_direto_dias ? String(x.tempo_direto_dias) : ""); setDBase(br(x.data_base || "")); }).catch((e) => setErro(erroTxt(e)));
  }, [url]);
  const selP = useMemo(() => d?.periodos.find((p) => p.pid === sel) || null, [d, sel]);
  const salvar = useCallback(async (mud: Partial<Dados>) => {
    if (!d) return;
    setBusy(true); setErro("");
    try {
      const corpo = { modo: d.modo, periodos: d.periodos, tempo_direto_dias: d.tempo_direto_dias, nascimento: d.nascimento, sexo: d.sexo, deficiencia_alvo: d.deficiencia_alvo || "", ...mud };
      setD(await api<Dados>(url, { method: "PUT", body: JSON.stringify(corpo) })); setForm(null);
    } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  }, [d, url]);
  const restaurar = async (pid = "") => {
    setBusy(true); setErro("");
    try { setD(await api<Dados>(`${url}/restaurar${pid ? `?pid=${encodeURIComponent(pid)}` : ""}`, { method: "POST" })); setSel(""); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const salvarInc = async (mud: Partial<Inc>) => {
    if (!d) return;
    setBusy(true); setErro("");
    try {
      const atual = d.incapacidade || {};
      const corpo = { total_permanente: !!atual.total_permanente, temporaria: !!atual.temporaria, sequela: !!atual.sequela, acidente_data: atual.acidente_data || "", categoria: atual.categoria || "", pericia_data: atual.pericia_data || "", pericia_hora: atual.pericia_hora || "", dcb: atual.dcb || "", inicio: atual.inicio || "", acidente_trabalho: !!atual.acidente_trabalho, doenca_grave: !!atual.doenca_grave, ajuda_terceiro: !!atual.ajuda_terceiro, desempregado: !!atual.desempregado, ...mud };
      const x = await api<Dados>(`${url}/incapacidade`, { method: "PUT", body: JSON.stringify(corpo) }); setD(x); setDii(br(x.incapacidade?.inicio || "")); setDac(br(x.incapacidade?.acidente_data || ""));
      setPer2({ data: br(x.incapacidade?.pericia_data || ""), hora: x.incapacidade?.pericia_hora || "", dcb: br(x.incapacidade?.dcb || "") });
    } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const escolherRegra = async (regra: string) => {
    setBusy(true); setErro("");
    try { setD(await api<Dados>(`${url}/regra`, { method: "PUT", body: JSON.stringify({ regra }) })); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const salvarDataBase = async (v: string) => {
    setBusy(true); setErro("");
    try { const x = await api<Dados>(`${url}/data-base`, { method: "PUT", body: JSON.stringify({ data_base: v }) }); setD(x); setDBase(br(x.data_base || "")); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const salvarPen = async (mud: Pen) => {
    if (!d) return;
    setBusy(true); setErro("");
    try {
      const a = d.pensao || {};
      const corpo = { ativo: !!a.ativo, obito: a.obito || "", nome: a.nome || "", aposentado: !!a.aposentado, valor_aposentadoria: a.valor_aposentadoria || 0, acidente_trabalho: !!a.acidente_trabalho, dependentes: a.dependentes || [], ...mud };
      setD(await api<Dados>(`${url}/pensao`, { method: "PUT", body: JSON.stringify(corpo) }));
    } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  const desfazer = async (hid: string) => {
    if (confH !== hid) { setConfH(hid); return; }
    setConfH(""); setBusy(true); setErro("");
    try { const x = await api<Dados>(`${url}/historico/${hid}/desfazer`, { method: "POST" }); setD(x); setDii(br(x.incapacidade?.inicio || "")); setSel(""); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  if (!d) return erro ? <Text style={s.erro}>{erro}</Text> : <ActivityIndicator color={colors.brandPrimary} />;

  const abrir = (modo: Form["modo"]) => {
    const p = selP;
    if (modo !== "novo" && !p) { setErro("Toque num período da tabela primeiro."); return; }
    setErro("");
    setForm({ modo, empresa: p && modo !== "novo" ? p.empresa : "", inicio: p && modo !== "novo" ? br(p.inicio) : "", fim: p && modo !== "novo" ? br(p.fim) : "",
      tipo: p && modo !== "novo" ? p.tipo : "comum", grau: (p && modo !== "novo" && p.grau) || "25", def: modo === "dividir" ? (p?.deficiencia || "") : (p && modo !== "novo" && p.deficiencia) || d.deficiencia_alvo || "moderada", temDef: !!(p && modo !== "novo" && p.deficiencia),
      defIni: br((p && modo !== "novo" && (p.def_inicio || p.inicio)) || ""), corte: "", inicio2: "",
      tipo2: p?.tipo || "comum", grau2: p?.grau || "25", def2: p?.deficiencia || "" });  // na divisão, a 2ª metade começa igual ao original
  };
  const confirmar = () => {
    if (!form) return;
    const novo = (x: Partial<P>): P => ({ pid: `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`, origem: "manual", documento: "", pagina: "", ajustado: true, empresa: "", tipo: "comum", indice: 1, grau: "", deficiencia: "", inicio: "", fim: "", ...x });
    const esp = (tipo: string, grau: string, def: string, defIni = "") => ({ tipo, grau: tipo === "especial" ? grau : "", deficiencia: def, def_inicio: def ? defIni : "" });
    const defF = form.temDef ? form.def : "";
    const defI = form.temDef ? iso(form.defIni) || iso(form.inicio) : "";
    const [ini, fim] = [iso(form.inicio), iso(form.fim)];
    if (form.modo !== "dividir" && (!ini || !fim)) { setErro("Informe as datas no formato DD/MM/AAAA."); return; }
    let ps = [...d.periodos];
    if (form.modo === "novo") ps.push(novo({ empresa: form.empresa, inicio: ini, fim, ...esp(form.tipo, form.grau, defF, defI) }));
    else if (form.modo === "alterar" || form.modo === "ajustar") ps = ps.map((p) => p.pid !== sel ? p : { ...p, inicio: ini, fim, ajustado: true, ...(form.modo === "alterar" ? { empresa: form.empresa, ...esp(form.tipo, form.grau, defF, defI) } : {}) });
    else if (selP) {
      const [c, i2] = [iso(form.corte), iso(form.inicio2)];
      if (!c || !i2 || c < selP.inicio || i2 > selP.fim) { setErro("Escolha uma data de divisão dentro do período."); return; }
      if (somaDia(form.corte, 1) !== form.inicio2) { setErro("As duas metades precisam se encontrar: a 2ª começa no dia seguinte ao fim da 1ª."); return; }
      const di = selP.def_inicio || "";  // a data da deficiência fica na metade em que ela cai
      const defA = di && di > c && form.def === selP.deficiencia ? "" : form.def;
      const a = { ...selP, fim: c, ...esp(form.tipo, form.grau, defA, di && di <= c ? di : ""), ajustado: true };
      const b = novo({ empresa: selP.empresa, inicio: i2, fim: selP.fim, ...esp(form.tipo2, form.grau2, form.def2, di && di > i2 ? di : ""), origem: selP.origem, documento: selP.documento, pagina: selP.pagina });
      ps = ps.flatMap((p) => (p.pid === sel ? [a, b] : [p]));
    }
    salvar({ periodos: ps, modo: "periodos" });
  };
  const excluir = () => { if (!selP) { setErro("Toque num período da tabela primeiro."); return; } salvar({ periodos: d.periodos.filter((p) => p.pid !== sel) }); setSel(""); };
  const relatorioInv = async (tipo = "invalidez") => {
    let u = "";
    try { u = `${API_URL}${(await api<{ url: string }>(`/casos/${encodeURIComponent(casoId)}/${tipo}/relatorio-link`, { method: "POST" })).url}`; } catch (e) { setErro(erroTxt(e)); return; }
    if (Platform.OS === "web") (globalThis as any).open(u, "_blank"); else await Linking.openURL(u);
  };
  const relatorioPen = () => relatorioInv("pensao");
  const relatorio = async () => {
    let u = "";
    try { u = `${API_URL}${(await api<{ url: string }>(`${url}/relatorio-link`, { method: "POST" })).url}`; } catch (e) { setErro(erroTxt(e)); return; }
    if (Platform.OS === "web") (globalThis as any).open(u, "_blank"); else await Linking.openURL(u);
  };
  const r = d.resumo;
  const acoes: [string, string, () => void, boolean?][] = [
    ["+ Incluir vínculo", "per-incluir", () => abrir("novo"), true], ["Alterar", "per-alterar", () => abrir("alterar")], ["Dividir vínculo", "per-dividir", () => abrir("dividir")],
    ["Excluir", "per-excluir", excluir], [selP?.desconsiderar ? "Voltar a considerar" : "Desconsiderar vínculo", "per-desconsiderar", () => { if (!selP) { setErro("Toque num período da tabela primeiro."); return; } salvar({ periodos: d.periodos.map((p) => (p.pid === sel ? { ...p, desconsiderar: !p.desconsiderar } : p)) }); }], ["Limpar", "per-limpar", () => restaurar("")], ["Ajustar período", "per-ajustar", () => abrir("ajustar")],
  ];
  const sel2 = (v: string, on: (t: string) => void, op: [string, string][], id: string) => (
    <View style={s.linhaOp}>{op.map(([k, t]) => <Pressable key={k} onPress={() => on(k)} style={[s.op, v === k && s.opOn]} testID={`${id}-${k}`} accessibilityState={{ selected: v === k }} aria-selected={v === k}><Text style={[s.opT, v === k && s.opTOn]}>{t}</Text></Pressable>)}</View>
  );
  const tab = d.idx_especial?.[d.sexo === "F" ? "F" : "M"] || {};
  const graus = (v: string, on: (t: string) => void, id: string) => sel2(v, on, ["15", "20", "25"].map((g) => [g, `${g} anos · índice ${String(tab[g] ?? "").replace(".", ",")}`] as [string, string]), id);
  const defs = (v: string, on: (t: string) => void, id: string, semNenhum = false) => sel2(v, on, semNenhum ? DEF.slice(1) : DEF, id);

  const cartoes = (
    <View style={[s.cards, !largo && s.cardsCol]} testID="per-cartoes">
      <Cartao t={r.tempo.projetado ? "Tempo de contribuição (com projeção)" : "Tempo de contribuição"} v={r.tempo.texto} extra={r.tempo.projetado ? `Sem projeção: ${r.tempo.sem_texto}` : ""} falta={r.tempo.falta ? `Faltam ${r.tempo.falta}` : ""} ok={!r.tempo.falta} nec={`Necessário: ${r.tempo.necessario}`} id="per-c-tempo" />
      <Cartao t="Carência" v={`${r.carencia.meses} contribuições`} falta={r.carencia.falta ? `Faltam ${r.carencia.falta} contribuições` : ""} ok={!r.carencia.falta} nec="Necessário: 180 contribuições" id="per-c-carencia" meio={largo} />
      <Cartao t="Idade" v={r.idade ? r.idade.texto : "Informe o nascimento"} falta={r.idade && !r.idade.atingido ? `Faltam ${r.idade.falta_texto || `${r.idade.necessario - r.idade.anos} anos`}` : ""} ok={!!r.idade?.atingido} nec={`Necessário: ${r.idade?.necessario || (d.sexo === "F" ? 62 : 65)} anos${r.idade?.data_atinge ? ` · atinge em ${r.idade.data_atinge}` : ""}`} id="per-c-idade" />
    </View>
  );
  const inc = d.incapacidade || {};
  const pn = d.pensao || {};
  const abertos = verExtras ?? !!(inc.total_permanente || inc.temporaria || inc.sequela || pn.ativo);
  const versao = `${JSON.stringify(inc)}|${JSON.stringify(pn)}|${r.tempo?.texto}|${r.melhor}|${d.periodos.length}|${d.deficiencia_alvo}|${d.nascimento}|${d.regra_escolhida}`;

  const docsBloco = <AutoDocsTempo casoId={casoId} abertoInicial={docsAbertos} onAplicado={(x) => { setD(x); setNasc(br(x.nascimento)); setDii(br(x.incapacidade?.inicio || "")); setSel(""); }} />;
  return (
    <View style={s.wrap} testID="periodos">
      {docsAbertos ? docsBloco : null}
      <Text style={s.h}>Como deseja informar o tempo de contribuição?</Text>
      {sel2(d.modo, (m) => salvar({ modo: m as Dados["modo"] }), [["periodos", "Informar os períodos trabalhados em cada empresa"], ["direto", "Informar diretamente o tempo de contribuição"]], "per-modo")}
      <View style={s.dados} testID="per-dados">
        <Text style={s.lab}>{pn.ativo ? "Dados do instituidor (quem faleceu)" : "Dados do segurado"}</Text>
        <View style={s.lin2}>
          <TextInput style={[s.in, { flex: 1, minWidth: 180 }]} placeholder="Nascimento DD/MM/AAAA" placeholderTextColor={colors.muted} value={nasc} keyboardType="number-pad" testID="per-nasc"
            onChangeText={(t) => { const m = mascara(t); setNasc(m); if (m.length === 10 && iso(m) !== d.nascimento) salvar({ nascimento: iso(m) }); }}
            onBlur={() => { const v = iso(nasc); if (v !== d.nascimento) salvar({ nascimento: v }); }} />
          {sel2(d.sexo, (x) => salvar({ sexo: x }), [["F", "Mulher"], ["M", "Homem"]], "per-sexo")}
        </View>
        <View style={s.rowDica}><Text style={s.lab}>Aposentadoria da pessoa com deficiência</Text><Dica t="Escolha o grau da aposentadoria pretendida. O grau de cada período fica no próprio vínculo (Alterar). Vínculos sem deficiência são convertidos pelos índices oficiais." /></View>
        {sel2(d.deficiencia_alvo || "", (x) => salvar({ deficiencia_alvo: x }), [["", "Não se aplica"], ["leve", "Leve"], ["moderada", "Moderada"], ["grave", "Grave"]], "per-alvo")}
        <View style={s.rowDica}><Text style={s.lab}>Data da análise</Text><Dica t="Deixe vazio para analisar até hoje. Com uma data anterior, o tempo, a carência, a idade e as regras contam só o que existia até essa data (vínculos e documentos posteriores ficam de fora)." /></View>
        <View style={s.lin2}>
          <TextInput style={[s.in, { flex: 1, minWidth: 180 }]} placeholder="Hoje (ou DD/MM/AAAA)" placeholderTextColor={colors.muted} value={dBase} keyboardType="number-pad" testID="per-data-base"
            onChangeText={(t) => { const m = mascara(t); setDBase(m); if (m.length === 10 && iso(m) && iso(m) !== (d.data_base || "")) salvarDataBase(iso(m)); if (!m && d.data_base) salvarDataBase(""); }} />
          {d.data_base ? <Pressable onPress={() => salvarDataBase("")} style={s.ac} testID="per-data-base-hoje" accessibilityRole="button"><Text style={s.acT}>Voltar para hoje</Text></Pressable> : null}
        </View>
        {d.data_base ? <Text style={[s.p, s.penAviso]} testID="per-data-base-aviso">Análise na data de {br(d.data_base)}: só entra o que existia até esse dia.</Text> : null}
      </View>
      <Pressable onPress={() => setVerExtras(!abertos)} style={s.extrasBt} testID="per-extras" accessibilityRole="button" accessibilityState={{ expanded: abertos }}>
        <Text style={s.lab}>{abertos ? "▾" : "▸"} Outros benefícios: incapacidade, auxílio-acidente e pensão por morte</Text>
        {!abertos && (inc.total_permanente || inc.temporaria || inc.sequela || pn.ativo) ? <Text style={s.p}>em uso</Text> : null}
      </Pressable>
      {abertos ? (<>
      <View style={s.dados} testID="per-pensao">
        <View style={s.rowDica}><Text style={s.lab}>Pensão por morte</Text><Dica t="Na pensão, o tempo e os salários são os de quem faleceu (o instituidor), não do cliente. Lance os vínculos e salários dele (anexe o CNIS do instituidor) e informe a data do óbito: a média e o tempo contam só até essa data." termos={["Instituidor", "Cota familiar", "Qualidade de segurado"]} /></View>
        <Text style={s.p}>Este caso é de pensão por morte?</Text>
        {sel2(pn.ativo ? "s" : "n", (t) => salvarPen({ ativo: t === "s" }), [["n", "Não"], ["s", "Sim: calcular com o instituidor"]], "per-pen-ativo")}
        {pn.ativo ? (<>
          <View style={s.lin2}>
            <TextInput style={[s.in, { flex: 2, minWidth: 180 }]} value={pen.nome} placeholder="Nome do instituidor" placeholderTextColor={colors.muted} testID="per-pen-nome"
              onChangeText={(t) => setPen({ ...pen, nome: t })} onBlur={() => { if (pen.nome !== (pn.nome || "")) salvarPen({ nome: pen.nome }); }} />
            <TextInput style={[s.in, { flex: 1, minWidth: 170 }]} value={pen.obito} keyboardType="number-pad" placeholder="Óbito DD/MM/AAAA" placeholderTextColor={colors.muted} testID="per-pen-obito"
              onChangeText={(t) => { const m = mascara(t); setPen({ ...pen, obito: m }); if ((m.length === 10 && iso(m) && iso(m) !== pn.obito) || (!m && pn.obito)) salvarPen({ obito: m ? iso(m) : "" }); }} />
          </View>
          <Text style={s.p}>O instituidor já era aposentado?</Text>
          {sel2(pn.aposentado ? "s" : "n", (t) => salvarPen({ aposentado: t === "s" }), [["n", "Não"], ["s", "Sim"]], "per-pen-aposentado")}
          {pn.aposentado ? (
            <TextInput style={s.in} value={pen.valor} keyboardType="decimal-pad" placeholder="Valor da aposentadoria dele (R$)" placeholderTextColor={colors.muted} testID="per-pen-valor"
              onChangeText={(t) => setPen({ ...pen, valor: t.replace(/[^\d,]/g, "") })} onBlur={() => salvarPen({ valor_aposentadoria: Number(pen.valor.replace(",", ".")) || 0 })} />
          ) : null}
          <Text style={s.p}>O óbito foi por acidente ou doença do trabalho?</Text>
          {sel2(pn.acidente_trabalho ? "s" : "n", (t) => salvarPen({ acidente_trabalho: t === "s" }), [["n", "Não"], ["s", "Sim: 100% da média"]], "per-pen-acidente")}
          <Text style={[s.p, s.penAviso]} testID="per-pen-aviso">Os vínculos, o nascimento e o sexo acima devem ser os do instituidor. O valor da pensão aparece em Média e rendimentos.</Text>
          <View style={s.rowDica}><Text style={s.lab}>Dependentes</Text><Dica t="Inclua cada dependente: a cota é dividida em partes iguais e cada um tem a sua duração (cônjuge pela idade e tempo de união; filhos e irmãos até 21 anos; inválidos enquanto durar a invalidez)." termos={["Cota familiar"]} /></View>
          {(pn.dependentes || []).map((x, k) => (
            <View key={`${x.nome}-${k}`} style={s.depLin} testID={`per-pen-dep-${k}`}>
              <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>{x.nome || "Sem nome"} · {PARENTESCO.find(([v]) => v === x.parentesco)?.[1]}{x.nascimento ? ` · ${br(x.nascimento)}` : ""}{x.parentesco === "conjuge" && x.uniao_anos ? ` · ${x.uniao_anos} anos de união` : ""}</Text>
              <Pressable onPress={() => salvarPen({ dependentes: (pn.dependentes || []).filter((_, j) => j !== k) })} style={s.depRm} testID={`per-pen-dep-rm-${k}`} accessibilityRole="button"><Text style={[s.p, { color: colors.error, fontWeight: "800" }]}>Remover</Text></Pressable>
            </View>
          ))}
          <View style={s.lin2}>
            <TextInput style={[s.in, { flex: 2, minWidth: 160 }]} value={dep.nome} placeholder="Nome do dependente" placeholderTextColor={colors.muted} testID="per-pen-dep-nome" onChangeText={(t) => setDep({ ...dep, nome: t })} />
            <TextInput style={[s.in, { flex: 1, minWidth: 170 }]} value={dep.nasc} keyboardType="number-pad" placeholder="Nasc. DD/MM/AAAA" placeholderTextColor={colors.muted} testID="per-pen-dep-nasc" onChangeText={(t) => setDep({ ...dep, nasc: mascara(t) })} />
          </View>
          {sel2(dep.parentesco, (t) => setDep({ ...dep, parentesco: t }), PARENTESCO, "per-pen-dep-par")}
          {dep.parentesco === "conjuge" ? <TextInput style={s.in} value={dep.uniao} keyboardType="decimal-pad" placeholder="Anos de casamento ou união" placeholderTextColor={colors.muted} testID="per-pen-dep-uniao" onChangeText={(t) => setDep({ ...dep, uniao: t.replace(/[^\d,]/g, "") })} /> : null}
          <Pressable disabled={busy || (!!dep.nasc && !iso(dep.nasc)) || (pn.dependentes || []).length >= 12} onPress={() => { salvarPen({ dependentes: [...(pn.dependentes || []), { nome: dep.nome.trim(), parentesco: dep.parentesco, nascimento: iso(dep.nasc), uniao_anos: Number(dep.uniao.replace(",", ".")) || 0 }] }); setDep({ nome: "", parentesco: "filho", nasc: "", uniao: "" }); }}
            style={[s.ac, (!!dep.nasc && !iso(dep.nasc)) && { opacity: 0.5 }]} testID="per-pen-dep-incluir" accessibilityRole="button"><Text style={s.acT}>+ Incluir dependente</Text></Pressable>
          <Pressable onPress={relatorioPen} disabled={busy} testID="per-pen-relatorio" accessibilityRole="button" style={[s.ac, s.acPrim]}>
            <Text style={[s.acT, { color: colors.onBrandPrimary }]}>📄 Relatório da pensão (PDF)</Text>
          </Pressable>
          <PensaoExtras casoId={casoId} versao={JSON.stringify(pn)} onAplicado={(x) => { setD(x); setNasc(br(x.nascimento)); setPen({ obito: br(x.pensao?.obito || ""), nome: x.pensao?.nome || "", valor: x.pensao?.valor_aposentadoria ? String(x.pensao.valor_aposentadoria).replace(".", ",") : "" }); }} />
        </>) : null}
      </View>
      <View style={s.dados} testID="per-incapacidade">
        <View style={s.rowDica}><Text style={s.lab}>Incapacidade (auxílio-doença e invalidez)</Text><Dica t="O laudo médico anexado no autopreenchimento preenche estes dados sozinho. Confira cada pergunta. Temporária: auxílio por incapacidade temporária. Total e permanente: aposentadoria por invalidez." /></View>
        {inc.origem === "laudo" ? <Text style={s.p} testID="per-inc-laudo">Preenchido pela leitura do laudo médico. Confira e corrija se preciso.</Text> : null}
        <Text style={s.p}>Há incapacidade para o trabalho?</Text>
        {sel2(inc.total_permanente ? "perm" : inc.temporaria ? "temp" : "n", (t) => salvarInc({ total_permanente: t === "perm", temporaria: t === "temp" }), [["n", "Não"], ["temp", "Temporária"], ["perm", "Total e permanente"]], "per-inc-tipo")}
        {inc.total_permanente || inc.temporaria ? (<>
          <View style={s.rowDica}><Text style={s.p}>Quando a incapacidade começou (DII)?</Text><Dica termos={["DII", "DID"]} /></View>
          <TextInput style={s.in} value={dii} keyboardType="number-pad" placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} testID="per-inc-dii"
            onChangeText={(t) => { const m = mascara(t); setDii(m); if (m.length === 10 && iso(m) && iso(m) !== inc.inicio) salvarInc({ inicio: iso(m) }); }} />
          {([["acidente_trabalho", "A causa é acidente ou doença do trabalho?", "Invalidez passa a 100% da média e a carência é dispensada."],
            ["doenca_grave", "É doença grave da lista que dispensa carência?", "Ex.: câncer, cardiopatia grave, Parkinson, esclerose múltipla, cegueira (Lei 8.213/1991, art. 151)."],
            ["desempregado", "Estava desempregado antes da incapacidade?", "Aumenta o período de graça em 12 meses (art. 15, § 2º)."]] as [keyof Inc, string, string][]).map(([k, q, dica]) => (
            <View key={k} style={{ gap: spacing.xs }} testID={`per-inc-q-${k}`}>
              <View style={s.rowDica}><Text style={s.p}>{q}</Text><Dica t={dica} /></View>
              {sel2(inc[k] ? "s" : "n", (t) => salvarInc({ [k]: t === "s" }), [["n", "Não"], ["s", "Sim"]], `per-inc-${k}`)}
            </View>
          ))}
          <View style={s.rowDica}><Text style={s.p}>Perícia do INSS marcada (vai para o calendário)</Text><Dica t="No escritório, a perícia vira compromisso no Calendário e aparece nas pendências do Início no dia e na véspera." /></View>
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <TextInput style={[s.in, { flex: 2, minWidth: 0 }]} value={per2.data} keyboardType="number-pad" placeholder="Data DD/MM/AAAA" placeholderTextColor={colors.muted} testID="per-inc-pericia-data"
              onChangeText={(t) => { const m = mascara(t); setPer2({ ...per2, data: m }); if ((m.length === 10 && iso(m)) || !m) salvarInc({ pericia_data: m ? iso(m) : "" }); }} />
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={per2.hora} keyboardType="number-pad" placeholder="Hora 08:00" placeholderTextColor={colors.muted} testID="per-inc-pericia-hora"
              onChangeText={(t) => { const d0 = t.replace(/\D/g, "").slice(0, 4); const m = d0.length > 2 ? `${d0.slice(0, 2)}:${d0.slice(2)}` : d0; setPer2({ ...per2, hora: m }); if (m.length === 5) salvarInc({ pericia_hora: m }); }} />
          </View>
          {inc.temporaria ? (<>
            <View style={s.rowDica}><Text style={s.p}>Fim do auxílio-doença (DCB)</Text><Dica t="O pedido de prorrogação é feito pelo Meu INSS nos 15 dias antes do fim do benefício. O lembrete entra sozinho no Calendário." termos={["DCB"]} /></View>
            <TextInput style={s.in} value={per2.dcb} keyboardType="number-pad" placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} testID="per-inc-dcb"
              onChangeText={(t) => { const m = mascara(t); setPer2({ ...per2, dcb: m }); if ((m.length === 10 && iso(m)) || !m) salvarInc({ dcb: m ? iso(m) : "" }); }} />
          </>) : null}
        </>) : null}
      </View>
      <View style={s.dados} testID="per-aux-acidente">
        <View style={s.rowDica}><Text style={s.lab}>Auxílio-acidente</Text><Dica t="Para quem ficou com sequela de acidente de qualquer natureza, já consolidada, que reduz a capacidade para o trabalho habitual. Não exige carência. Só empregado, doméstico, avulso e segurado especial (Lei 8.213/1991, art. 86). O laudo médico preenche sozinho." /></View>
        <Text style={s.p}>Ficou sequela de acidente que reduz a capacidade para o trabalho?</Text>
        {sel2(inc.sequela ? "s" : "n", (t) => salvarInc({ sequela: t === "s" }), [["n", "Não"], ["s", "Sim"]], "per-inc-sequela")}
        {inc.sequela ? (<>
          <Text style={s.p}>Data do acidente</Text>
          <TextInput style={s.in} value={dac} keyboardType="number-pad" placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} testID="per-inc-acidente-data"
            onChangeText={(t) => { const m = mascara(t); setDac(m); if (m.length === 10 && iso(m) && iso(m) !== inc.acidente_data) salvarInc({ acidente_data: iso(m) }); }} />
          <View style={s.rowDica}><Text style={s.p}>Categoria do segurado na data do acidente</Text><Dica t="Contribuinte individual (autônomo, MEI) e facultativo não têm direito ao auxílio-acidente." /></View>
          {sel2(inc.categoria || "", (t) => salvarInc({ categoria: t }), [["empregado", "Empregado"], ["domestico", "Doméstico"], ["avulso", "Avulso"], ["especial", "Segurado especial (rural)"], ["individual", "Contribuinte individual / MEI"], ["facultativo", "Facultativo"]], "per-inc-categoria")}
        </>) : null}
      </View>
      {inc.total_permanente ? (
        <View style={s.dados} testID="per-adicional25">
          <View style={s.rowDica}><Text style={s.lab}>Adicional de 25% (grande invalidez)</Text><Dica t="Para quem se aposenta por invalidez e precisa da ajuda permanente de outra pessoa nas atividades do dia a dia (Lei 8.213/1991, art. 45; Decreto 3.048/1999, Anexo I). Pode passar do teto." /></View>
          <Text style={s.p}>Precisa da ajuda permanente de outra pessoa?</Text>
          {sel2(inc.ajuda_terceiro ? "s" : "n", (t) => salvarInc({ ajuda_terceiro: t === "s" }), [["n", "Não"], ["s", "Sim: somar 25%"]], "per-inc-ajuda_terceiro")}
          <Pressable onPress={() => relatorioInv()} disabled={busy} testID="per-inv-relatorio" accessibilityRole="button" style={[s.ac, s.acPrim]}>
            <Text style={[s.acT, { color: colors.onBrandPrimary }]}>📄 Relatório da invalidez (PDF) para o cliente</Text>
          </Pressable>
        </View>
      ) : null}
      </>) : null}
      {d.modo === "direto" ? (<>
        <TextInput style={s.in} keyboardType="number-pad" placeholder="Tempo total em dias" placeholderTextColor={colors.muted} value={direto} onChangeText={(t) => setDireto(t.replace(/\D/g, ""))}
          onBlur={() => { const n = Number(direto) || 0; if (n !== d.tempo_direto_dias) salvar({ tempo_direto_dias: n }); }} onSubmitEditing={() => salvar({ tempo_direto_dias: Number(direto) || 0 })} testID="per-direto" />
        <View style={s.painel}>{cartoes}</View>
      </>) : (
        <View style={s.painel} testID="per-painel">
          <View style={s.painelCab}>
            <Text style={[s.h, { flex: 1 }]}>Períodos de contribuição</Text>
            <Dica t="Toque num período da tabela e depois numa ação ao lado. “Desconsiderar” tira o período do tempo e dos salários (ex.: tempo levado a outro regime por certidão)." />
          </View>
          <View style={[largo && { flexDirection: "row", alignItems: "stretch" }]}>
          <View style={{ flex: 1, minWidth: 0 }}>
            <ScrollView horizontal={!largo} contentContainerStyle={!largo ? { minWidth: 720 } : { flex: 1 }}>
              <View style={[s.tab, { flex: 1 }]}>
                <View style={[s.lin, s.cab]}>{["Nº", "Data inicial", "Data final", "Empresa / Empregador", "Tipo de período", "Origem / Rastreabilidade"].map((c, i) => <Text key={c} style={[s.cel, s.celCab, { flex: [0.5, 1, 1, 1.8, 1.5, 2][i] }]}>{c}</Text>)}</View>
                {d.periodos.length === 0 ? <Text style={[s.cel, { padding: spacing.md }, !largo && { maxWidth: 330 }]}>Nenhum período ainda. Use “+ Incluir vínculo” ou anexe o CNIS no autopreenchimento, abaixo.</Text> : null}
                {d.periodos.map((p, i) => {
                  const doc = p.origem === "documento" && !p.ajustado;
                  const h = (d.historico || []).find((x) => !x.desfeito && x.pids.includes(p.pid));
                  return (
                    <Pressable key={p.pid} onPress={() => setSel(sel === p.pid ? "" : p.pid)} style={[s.lin, sel === p.pid && s.linSel, p.desconsiderar && { opacity: 0.55 }]} testID={`per-linha-${i + 1}`} accessibilityState={{ selected: sel === p.pid }}>
                      <Text style={[s.cel, { flex: 0.5 }]}>{String(i + 1).padStart(3, "0")}</Text>
                      <Text style={[s.cel, { flex: 1 }]}>{br(p.inicio)}</Text>
                      <Text style={[s.cel, { flex: 1 }]}>{br(p.fim)}</Text>
                      <Text style={[s.cel, { flex: 1.8 }]} numberOfLines={2}>{p.empresa || "—"}</Text>
                      <Text style={[s.cel, { flex: 1.5 }]}>{TIPOS[p.tipo] || p.tipo}{p.tipo === "especial" ? ` ${p.grau || 25} anos · índice ${String(p.indice).replace(".", ",")}` : ""}{p.deficiencia ? ` · deficiência ${p.deficiencia}` : ""}{p.desconsiderar ? " · desconsiderado" : ""}</Text>
                      <View style={[s.celV, { flex: 2 }]}>
                        <Text style={[s.selo, doc ? s.seloDoc : s.seloMan]}>{doc ? `Documento: ${p.documento || "—"}${p.pagina ? ` pág. ${p.pagina}` : ""}` : "Ajuste manual"}</Text>
                        {h ? (
                          <Pressable onPress={() => desfazer(h.hid)} disabled={busy} testID={`per-hist-${i + 1}`} style={s.histLin} accessibilityRole="button" accessibilityLabel={`Desfazer mudança do ${h.documento}`}>
                            <Text style={s.histT}>Mudado pelo {h.documento} em {dataBr(h.quando)} · </Text>
                            <Text style={s.link}>{confH === h.hid ? "Toque para confirmar" : "Desfazer"}</Text>
                          </Pressable>
                        ) : null}
                        {!doc && d.originais_ids.includes(p.pid) ? <Pressable onPress={() => restaurar(p.pid)} testID={`per-restaurar-${i + 1}`} style={{ minHeight: 44, justifyContent: "center" }}><Text style={s.link}>Restaurar</Text></Pressable> : null}
                      </View>
                    </Pressable>
                  );
                })}
              </View>
            </ScrollView>
          </View>
          <View style={[s.acoes, largo ? s.acoesLado : s.acoesBaixo]} testID="per-acoes">
            <Text style={s.acCab}>{selP ? `Selecionado: ${selP.empresa || "vínculo"}` : "Ações"}</Text>
            {acoes.map(([t, id, fn, prim]) => (
              <Pressable key={id} onPress={fn} disabled={busy} testID={id} accessibilityRole="button" style={[s.ac, prim && s.acPrim, id === "per-excluir" && s.acExc, busy && { opacity: 0.6 }]}>
                <Text style={[s.acT, prim && { color: colors.onBrandPrimary }, id === "per-excluir" && { color: colors.error }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          </View>
          {cartoes}
        </View>
      )}
      {d.historico?.length ? (
        <View style={s.dados} testID="per-historico">
          <Pressable onPress={() => setVerHist(!verHist)} style={s.histCab} testID="per-historico-abrir" accessibilityRole="button" accessibilityState={{ expanded: verHist }}>
            <Text style={[s.lab, { flex: 1 }]}>Histórico das mudanças por documento ({d.historico.length})</Text>
            <Text style={s.link}>{verHist ? "Ocultar" : "Ver"}</Text>
          </Pressable>
          {verHist ? d.historico.map((h) => (
            <View key={h.hid} style={[s.histItem, h.desfeito && s.histDesf]} testID={`per-historico-${h.hid}`}>
              <Text style={s.lab}>{h.documento} · {dataBr(h.quando)}{h.arquivo && h.arquivo !== h.documento ? ` · ${h.arquivo}` : ""}</Text>
              <Text style={s.p}>{h.texto}</Text>
              {h.desfeito ? <Text style={s.tagDesf}>Desfeito</Text> : (
                <Pressable onPress={() => desfazer(h.hid)} disabled={busy} style={[s.ac, { alignSelf: "flex-start" }]} testID={`per-desfazer-${h.hid}`} accessibilityRole="button">
                  <Text style={s.acT}>{confH === h.hid ? "Confirmar: desfazer" : "Desfazer esta mudança"}</Text>
                </Pressable>
              )}
            </View>
          )) : null}
        </View>
      ) : null}
      <Modal visible={!!form} transparent animationType="fade" onRequestClose={() => setForm(null)}>
        <View style={s.veu}>
          <ScrollView contentContainerStyle={s.modalC} keyboardShouldPersistTaps="handled">
            {form ? (
              <View style={s.form} testID="per-form">
                <View style={s.painelCab}>
                  <Text style={[s.h, { flex: 1 }]}>{{ novo: "Incluir vínculo", alterar: "Alterar vínculo", ajustar: "Ajustar período", dividir: "Dividir vínculo" }[form.modo]}</Text>
                  <Pressable onPress={() => setForm(null)} style={s.fechar} testID="per-f-fechar" accessibilityRole="button" accessibilityLabel="Fechar"><Text style={s.acT}>✕</Text></Pressable>
                </View>
                {form.modo === "dividir" && selP ? (<>
                  <Text style={s.p}>{selP.empresa || "Vínculo"} · {br(selP.inicio)} a {br(selP.fim)}. Preencha uma metade: a outra se completa sozinha.</Text>
                  <Text style={s.lab}>1ª metade: {br(selP.inicio)} até</Text>
                  <TextInput style={s.in} value={form.corte} placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="per-div-corte"
                    onChangeText={(t) => { const c = mascara(t); setForm({ ...form, corte: c, inicio2: c.length === 10 ? somaDia(c, 1) : form.inicio2 }); }} />
                  {sel2(form.tipo, (t) => setForm({ ...form, tipo: t }), OP_TIPOS, "per-div-tipo1")}
                  {form.tipo === "especial" ? graus(form.grau, (g) => setForm({ ...form, grau: g }), "per-div-grau1") : null}
                  <Text style={s.lab}>Deficiência na 1ª metade</Text>
                  {defs(form.def, (t) => setForm({ ...form, def: t }), "per-div-def1")}
                  <Text style={s.lab}>2ª metade: a partir de · até {br(selP.fim)}</Text>
                  <TextInput style={s.in} value={form.inicio2} placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="per-div-inicio2"
                    onChangeText={(t) => { const c = mascara(t); setForm({ ...form, inicio2: c, corte: c.length === 10 ? somaDia(c, -1) : form.corte }); }} />
                  {sel2(form.tipo2, (t) => setForm({ ...form, tipo2: t }), OP_TIPOS, "per-div-tipo2")}
                  {form.tipo2 === "especial" ? graus(form.grau2, (g) => setForm({ ...form, grau2: g }), "per-div-grau2") : null}
                  <Text style={s.lab}>Deficiência na 2ª metade</Text>
                  {defs(form.def2, (t) => setForm({ ...form, def2: t }), "per-div-def2")}
                </>) : (<>
                  {form.modo !== "ajustar" ? <TextInput style={s.in} value={form.empresa} onChangeText={(t) => setForm({ ...form, empresa: t })} placeholder="Empresa / empregador" placeholderTextColor={colors.muted} testID="per-f-empresa" /> : null}
                  <View style={{ flexDirection: "row", gap: spacing.sm }}>
                    <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={form.inicio} onChangeText={(t) => setForm({ ...form, inicio: mascara(t) })} placeholder="Data inicial" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="per-f-inicio" />
                    <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={form.fim} onChangeText={(t) => setForm({ ...form, fim: mascara(t) })} placeholder="Data final" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="per-f-fim" />
                  </View>
                  {form.modo !== "ajustar" ? <View style={s.rowDica}><Text style={s.lab}>Tipo de período</Text><Dica t="Especial: escolha pelo tempo exigido da atividade (15, 20 ou 25 anos); o índice oficial entra sozinho. Professor e Rural contam para as regras próprias." /></View> : null}
                  {form.modo !== "ajustar" ? sel2(form.tipo, (t) => setForm({ ...form, tipo: t }), OP_TIPOS, "per-f-tipo") : null}
                  {form.modo !== "ajustar" && form.tipo === "especial" ? graus(form.grau, (g) => setForm({ ...form, grau: g }), "per-f-grau") : null}
                  {form.modo !== "ajustar" ? <Text style={s.lab}>Tem deficiência neste período?</Text> : null}
                  {form.modo !== "ajustar" ? sel2(form.temDef ? "s" : "n", (t) => setForm({ ...form, temDef: t === "s", defIni: form.defIni || form.inicio }), [["n", "Não"], ["s", "Sim"]], "per-f-temdef") : null}
                  {form.modo !== "ajustar" && form.temDef ? (<>
                    <View style={s.rowDica}><Text style={s.lab}>Desde quando e qual grau?</Text><Dica t="Antes dessa data o tempo usa o índice oficial de período sem deficiência; a partir dela, o índice do grau informado (LC 142/2013, art. 70-E)." /></View>
                    <TextInput style={s.in} value={form.defIni} onChangeText={(t) => setForm({ ...form, defIni: mascara(t) })} placeholder="Desde quando? DD/MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="per-f-defini" />
                    {defs(form.def, (t) => setForm({ ...form, def: t || "leve" }), "per-f-def", true)}
                  </>) : null}
                </>)}
                {erro ? <Text style={s.erro} testID="per-f-erro">{erro}</Text> : null}
                <View style={{ flexDirection: "row", gap: spacing.sm }}>
                  <Pressable onPress={() => setForm(null)} style={[s.ac, { flex: 1 }]} testID="per-f-cancelar"><Text style={s.acT}>Cancelar</Text></Pressable>
                  <Pressable onPress={confirmar} disabled={busy} style={[s.ac, s.acPrim, { flex: 1 }]} testID="per-f-salvar"><Text style={[s.acT, { color: colors.onBrandPrimary }]}>Salvar</Text></Pressable>
                </View>
              </View>
            ) : null}
          </ScrollView>
        </View>
      </Modal>
      {erro && !form ? <Text style={s.erro} testID="per-erro">{erro}</Text> : null}
      <View style={s.resultados} testID="per-resultados">
        <Text style={s.h}>Resultados</Text>
        {comResumo ? <ResumoTempo casoId={casoId} versao={versao} onAbrirMedia={onAbrirMedia} /> : null}
        {(r.avisos || []).map((x: string) => <Text key={x} style={[s.info, { color: colors.onSurface }]} testID="per-aviso-beneficio">⚠ {x}</Text>)}
        {r.ec103 ? <Text style={s.info} testID="per-ec103">ⓘ Tempo em 13/11/2019 (EC 103/2019): {r.ec103.texto} ({r.ec103.contribuicoes} contribuições)</Text> : null}
        <View style={s.regras} testID="per-regras">
          {(() => { const alvoR = (r.regras || []).find((x: any) => x.regra === (d.regra_escolhida || r.melhor)) || (r.regras || []).find((x: any) => !x.cumpre); const temDados = !!d.nascimento && (d.periodos.length > 0 || d.modo === "direto"); return (
            <Pressable onPress={() => setVerRegras(!verRegras)} style={s.histCab} testID="per-regras-abrir" accessibilityRole="button" accessibilityState={{ expanded: verRegras }}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={s.lab}>{verRegras ? "▾" : "▸"} Escolha a regra que quer usar</Text>
                {!temDados ? <Text style={s.p} testID="per-regras-status">Preencha o nascimento e os períodos para ver se a regra está cumprida.</Text>
                  : alvoR ? <Text style={[s.p, { fontWeight: "700", color: alvoR.cumpre ? colors.success : colors.warning }]} testID="per-regras-status">{alvoR.cumpre ? `✓ ${alvoR.regra}: cumprida` : `${alvoR.regra}: não cumprida · falta ${alvoR.falta}`}</Text> : null}
              </View>
            </Pressable>); })()}
          {verRegras ? (<>
          <View style={s.rowDica}><Text style={s.lab}>Regras</Text><Dica t="Toque na regra para usá-la no caso: a Média passa a usar a média dessa regra. A de borda verde é a mais vantajosa: a de maior RMI entre as regras já cumpridas na DER (data do pedido informada em Média e rendimentos; sem ela, hoje). Uma regra de valor maior que só se cumpre depois da DER não é indicada; ela aparece em “Melhor data do pedido”. Sem salários lançados, a indicada é a primeira regra cumprida." termos={["RMI", "DER", "Direito adquirido", "Regra de transição"]} testID="per-regras-dica" /></View>
          {r.melhor_motivo ? <Text style={s.p} testID="per-melhor-motivo">{r.melhor ? "★ Mais vantajosa: " : "ⓘ "}{r.melhor_motivo}.</Text> : null}
          {(r.regras || []).map((x: any, i: number) => { const esc = d.regra_escolhida === x.regra; return (
            <Pressable key={x.regra} onPress={() => escolherRegra(esc ? "" : x.regra)} disabled={busy} style={[s.regra, esc && s.regraEsc, x.regra === r.melhor && s.regraMelhor]} testID={`per-regra-${i}`}
              accessibilityRole="radio" accessibilityState={{ checked: esc }} aria-checked={esc}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
                <Text style={[s.regraT, { flex: 1 }]}>{esc ? "◉" : "○"} {x.regra}{x.regra === r.melhor ? " · mais vantajosa" : ""}{esc ? " · escolhida" : ""}</Text>
                {x.rmi ? <Text style={[s.regraV, !x.cumpre && { color: colors.muted, fontWeight: "600" }, x.regra === r.melhor && { color: colors.success }]} testID={`per-regra-rmi-${i}`}>{`R$ ${Number(x.rmi).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`}</Text> : null}
              </View>
              <Text style={s.p}>{x.cumpre ? "✓ Requisitos atingidos" : `Falta: ${x.falta}`} · Necessário: {x.necessario}</Text>
            </Pressable>); })}
          </>) : null}
        </View>
        <Pressable onPress={relatorio} disabled={busy} testID="per-relatorio" accessibilityRole="button" style={s.relat}>
          <Text style={s.relatT}>📄 Gerar relatório (com e sem projeção)</Text>
        </Pressable>
      </View>
      {docsAbertos ? null : docsBloco}
      <Text style={s.aviso}>Este sistema revela o direito que já existe no histórico do segurado com base nos documentos analisados. Não calcula valor definitivo de benefício, não cria direito e não garante concessão.</Text>
    </View>
  );
}

function Cartao({ t, v, falta, ok, nec, id, extra = "", meio = false }: { t: string; v: string; falta: string; ok: boolean; nec: string; id: string; extra?: string; meio?: boolean }) {
  return (
    <View style={[s.card, meio && s.cardMeio]} testID={id}>
      <Text style={s.cardT}>{t}</Text>
      <Text style={s.cardV}>{v}</Text>
      {extra ? <Text style={s.p} testID={`${id}-sem`}>{extra}</Text> : null}
      <Text style={[s.tagR, ok ? s.tagOk : null]}>{ok ? "✓ Requisito atingido" : falta || "—"}</Text>
      <Text style={s.p}>{nec}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: spacing.md },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lab: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  linhaOp: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  op: { minHeight: 44, justifyContent: "center", flexShrink: 1, maxWidth: "100%", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  opOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  opT: { fontSize: fontSize.sm, color: colors.onSurface },
  opTOn: { fontWeight: "800", color: colors.brandPrimary },
  area: { gap: spacing.md },
  dados: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  rowDica: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", columnGap: spacing.sm },
  painel: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, backgroundColor: colors.surface, overflow: "hidden" },
  painelCab: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, paddingVertical: spacing.xs },
  acoesLado: { width: 220, padding: spacing.sm, borderLeftWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  acoesBaixo: { flexDirection: "row", flexWrap: "wrap", padding: spacing.sm, borderTopWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  acCab: { width: "100%", fontSize: 12, fontWeight: "800", color: colors.muted, textTransform: "uppercase" },
  cardMeio: { borderLeftWidth: 1, borderRightWidth: 1, borderColor: colors.border },
  resultados: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  veu: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)" },
  modalC: { flexGrow: 1, justifyContent: "center", padding: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  histLin: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", minHeight: 44, flexShrink: 1, maxWidth: "100%" },
  histT: { fontSize: 12, color: colors.muted, flexShrink: 1 },
  histCab: { flexDirection: "row", alignItems: "center", minHeight: 44, gap: spacing.sm },
  histDesf: { borderWidth: 1, borderStyle: "dashed", borderColor: colors.border, backgroundColor: colors.surface },
  tagDesf: { alignSelf: "flex-start", fontSize: 12, fontWeight: "800", color: colors.onSurface, paddingHorizontal: spacing.sm, paddingVertical: 2, borderRadius: radius.sm, backgroundColor: colors.warningContainer, overflow: "hidden" },
  histItem: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  fechar: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  tab: { backgroundColor: colors.surface, overflow: "hidden" },
  lin: { flexDirection: "row", alignItems: "center", borderTopWidth: 1, borderColor: colors.border, minHeight: 52 },
  linSel: { backgroundColor: colors.warningContainer, borderLeftWidth: 3, borderLeftColor: colors.brandPrimary },
  cab: { borderTopWidth: 0, backgroundColor: colors.surfaceSecondary },
  cel: { paddingHorizontal: spacing.sm, paddingVertical: spacing.sm, fontSize: fontSize.sm, color: colors.onSurface },
  celCab: { fontWeight: "800" },
  celV: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: spacing.xs, paddingHorizontal: spacing.sm, minWidth: 0 },
  selo: { fontSize: 12, fontWeight: "700", paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: 999, overflow: "hidden" },
  seloDoc: { backgroundColor: colors.brandTertiary, color: colors.brandPrimary },
  seloMan: { backgroundColor: colors.warningContainer, color: colors.warning },
  link: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  acoes: { gap: spacing.sm },
  ac: { minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  acPrim: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  acExc: { backgroundColor: colors.surface, borderColor: colors.error },
  acT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  form: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  lin2: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, alignItems: "center" },
  info: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, fontSize: fontSize.sm, color: colors.onSurface },
  cards: { flexDirection: "row", borderTopWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  cardsCol: { flexDirection: "column", alignItems: "stretch" },
  card: { flex: 1, gap: spacing.xs, padding: spacing.md },
  cardT: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  cardV: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  tagR: { alignSelf: "stretch", flexShrink: 0, fontSize: 12, fontWeight: "700", color: colors.onSurface, backgroundColor: colors.surfaceSecondary, padding: spacing.xs, borderRadius: radius.sm, overflow: "hidden" },
  tagOk: { color: colors.onSuccess, backgroundColor: colors.success },
  dica: { fontSize: fontSize.sm, color: colors.onSurface, backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" },
  regras: { gap: spacing.sm },
  regra: { gap: 2, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  regraMelhor: { borderColor: colors.success, borderWidth: 2 },
  regraEsc: { backgroundColor: colors.brandTertiary, borderColor: colors.brandPrimary, borderWidth: 2 },
  regraT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  regraV: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, fontVariant: ["tabular-nums"] },
  extrasBt: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: spacing.sm, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  penAviso: { padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.warningContainer, color: colors.onSurface },
  depLin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  depRm: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm },
  relat: { minHeight: 56, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.success, paddingHorizontal: spacing.lg },
  relatT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSuccess },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  aviso: { fontSize: 12, color: colors.muted },
});
