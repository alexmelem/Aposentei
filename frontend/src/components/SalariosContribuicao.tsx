import { useCallback, useEffect, useMemo, useState } from "react";
import { Recolhivel } from "@/src/components/servico/Recolhivel";
import { CalculoAtrasados } from "@/src/components/servico/CalculoAtrasados";
import { ActivityIndicator, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { AutoDocsTempo } from "@/src/components/AutoDocsTempo";
import { Dica } from "@/src/components/ui/Dica";
import { EtapasCalculo } from "@/src/components/office/EtapasCalculo";

type It = { sid: string; competencia: string; valor: number; empresa: string; vinculo: string; origem: string; documento: string; pagina: string; lote: string; ajustado: boolean; desconsiderar: boolean };
type Lin = { competencia: string; vinculos: number; soma: number; teto: number | null; minimo: number | null; acima: boolean; abaixo: boolean; considerado: number; restituivel: number };
type Vin = { pid: string; empresa: string; inicio: string; fim: string; desconsiderar: boolean };
type Ben = { regra: string; cumpre: boolean; valor: number | null; coeficiente: number | null; media: number | null; fundamento: string; falta: string; melhor: boolean; transicao?: boolean; adquirido?: boolean; acrescimo_25?: number; valor_sem_acrescimo?: number };
type Outro = { beneficio: string; valor: number; cumpre: boolean; fundamento: string; requisitos: string; duracao?: string; instituidor?: boolean; por_dependente?: { nome: string; parentesco: string; cota: number; duracao: string }[] };
type MelhorData = { serie: { mes: string; valor: number | null; regra: string | null }[]; melhor: { mes: string; valor: number; regra: string; espera_meses: number; ganho_mensal?: number; compensa_em_meses?: number } | null; recomendacao?: string | null; hoje: number | null; primeira: { mes: string; valor: number | null } | null; nota: string } | null;
type Dados = {
  beneficios: { itens: Ben[]; melhor: string | null; referencia: string; corrigida: boolean; piso: number; teto: number; outros: Outro[]; melhor_data: MelhorData };
  dependentes: number; conjuge_nascimento: string; uniao_anos: number | null;
  tempo_ok?: boolean; regra_escolhida?: string; pensao?: { ativo?: boolean; obito?: string; nome?: string; aposentado?: boolean; dependentes?: unknown[] };
  importados?: number;
  dib: string; correcao: { media: number; media_100: number; media_80: number; completa: boolean; meses_sem_indice: string[]; fonte: string; linhas: { competencia: string; fator: number; corrigido: number }[] } | null;
  elegibilidade: Record<string, { cumpre: boolean; texto: string }>;
  itens: It[]; regra: string; regra_indicada?: string | null; regra_auto?: boolean; regra_indicada_motivo?: string; regras: Record<string, string>; originais_ids: string[]; vinculos: Vin[];
  resumo: { linhas: Lin[]; media: number; media_100: number; media_80: number; regra_texto: string; competencias: number; com_contribuicao: number; na_media: number; acima_teto: number; abaixo_minimo: number; restituivel: number; alertas: string[] };
  lacunas: { total: number; amostra: { competencia: string; empresa: string; minimo: number | null }[]; sem_tabela: number };
  lote?: { competencias: number; anos: { ano: number; valor: number; minimo: number | null }[] }; colado?: { linhas: number; erros: number[] }; preenchidos?: number;
};
type Painel = "" | "incluir" | "alterar" | "lote" | "colar" | "limpar";

export const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`;
const num = (t: string) => {  // aceita 1.500,50 · 1500,50 · 1500.50
  const x = t.replace(/[^\d,.]/g, "");
  if (x.includes(",")) return Number(x.replace(/\./g, "").replace(",", ".")) || 0;
  return Number(/\.\d{1,2}$/.test(x) ? x.replace(/\.(?=.*\.)/g, "") : x.replace(/\./g, "")) || 0;
};
const mesk = (t: string) => t.replace(/\D/g, "").slice(0, 6).replace(/^(\d{2})(\d)/, "$1/$2");
const chave = (c: string) => `${c.slice(3)}${c.slice(0, 2)}`;
const erroTxt = (e: any) => {
  try {
    const j = JSON.parse(String(e?.message));
    if (j?.texto) return String(j.texto);
    if (Array.isArray(j) || Array.isArray(j?.detail)) return "Confira o que foi digitado: algum campo está curto ou inválido.";
  } catch { /* mensagem simples */ }
  return String(e?.message || "Não foi possível salvar.");
};
const ENTRADA: Record<string, string> = { documento: "Base CNIS / documento", manual: "Ajuste manual", lote: "Lote / intervalo", colado: "Planilha colada", minimo: "Salário mínimo autorizado" };
const REGRA_CURTA: [string, string][] = [["ec103", "Após a Reforma (100%)"], ["direito_adquirido", "Direito adquirido (80% maiores)"], ["pcd", "Pessoa com deficiência"], ["rural", "Rural"]];
const COLS: [string, number, boolean][] = [["Nº", 0.45, false], ["Competência", 0.9, false], ["Salário", 1.3, true], ["Corrigido", 1.1, true], ["Na média", 1.1, true], ["Empresa", 1.6, false], ["Origem", 1.5, false]];

/** Salários de contribuição do caso, mês a mês ou em lote, no modelo da tela de períodos. Apoio à conferência, não cálculo oficial. */
export function SalariosContribuicao({ casoId, onAbrirTempo }: { casoId: string; onAbrirTempo?: () => void }) {
  const { width } = useWindowDimensions();
  const largo = width >= 960;
  const [d, setD] = useState<Dados | null>(null);
  const [fechados, setFechados] = useState<string[]>([]);
  const [sel, setSel] = useState("");
  const [painel, setPainel] = useState<Painel>("");
  const [aba, setAba] = useState<"mes" | "lote">("mes");
  const [filtro, setFiltro] = useState<"todas" | "limites">("todas");
  const [f, setF] = useState({ comp: "", valor: "", vinc: "", empresa: "", de: "", ate: "", reaj: "", usaReaj: false, minimo: false, teto: false, texto: "" });
  const [ver, setVer] = useState(60);
  const [antigos, setAntigos] = useState(false);  // antes de 07/1994: o INSS não usa na média (Lei 9.876/1999, art. 3º; EC 103/2019, art. 26)
  const [erro, setErro] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);
  const [autoriza, setAutoriza] = useState(false);
  const [confRest, setConfRest] = useState(false);
  const [dibTxt, setDibTxt] = useState<string | null>(null);
  const [erroDib, setErroDib] = useState("");
  const [conj, setConj] = useState<{ nasc: string; uniao: string } | null>(null);
  const [erroConj, setErroConj] = useState("");
  const [envio, setEnvio] = useState<{ canal: "whatsapp" | "email"; destino: string } | null>(null);
  const [envioMsg, setEnvioMsg] = useState("");
  const [enviando, setEnviando] = useState(false);
  const url = `/casos/${encodeURIComponent(casoId)}/salarios`;
  useEffect(() => { api<Dados>(url).then(setD).catch((e) => setErro(erroTxt(e))); }, [url]);
  const rodar = useCallback(async (p: Promise<Dados>, msg: (x: Dados) => string = () => "") => {
    setBusy(true); setErro(""); setOk("");
    try { const x = await p; setD(x); setPainel(""); setOk(msg(x)); } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  }, []);
  const corr = useMemo(() => Object.fromEntries((d?.correcao?.linhas || []).map((x) => [x.competencia, x])), [d]);
  const lin = useMemo(() => Object.fromEntries((d?.resumo.linhas || []).map((x) => [x.competencia, x])), [d]);
  const selI = d?.itens.find((x) => x.sid === sel) || null;
  if (!d) return erro ? <Text style={s.erro}>{erro}</Text> : <ActivityIndicator color={colors.brandPrimary} />;

  const vin = d.vinculos.find((v) => v.pid === f.vinc);
  const salvar = (itens: It[], regra = d.regra) => rodar(api<Dados>(url, { method: "PUT", body: JSON.stringify({ itens, regra }) }));
  const post = (p: string, body?: object) => api<Dados>(`${url}${p}`, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) });
  const abrir = (p: Painel) => {
    setErro(""); setOk("");
    if (p === "alterar" && !selI) { setErro("Toque numa competência da tabela primeiro."); return; }
    if (p === "alterar" && selI) setF({ ...f, comp: selI.competencia, valor: selI.valor.toFixed(2).replace(".", ","), vinc: selI.vinculo, empresa: selI.empresa });
    if (p === "incluir") setF({ ...f, comp: "", valor: "" });
    setPainel(painel === p ? "" : p);
  };
  const empresa = () => vin?.empresa || f.empresa;
  const confirmarMes = () => {
    if (!/^(0[1-9]|1[0-2])\/\d{4}$/.test(f.comp)) { setErro("Informe a competência no formato MM/AAAA."); return; }
    const base = { competencia: f.comp, valor: num(f.valor), empresa: empresa(), vinculo: f.vinc, ajustado: true };
    if (painel === "alterar" && selI) salvar(d.itens.map((x) => (x.sid === sel ? { ...x, ...base, origem: x.origem === "documento" ? "manual" : x.origem } : x)));
    else salvar([...d.itens, { sid: `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`, origem: "manual", documento: "", pagina: "", lote: "", desconsiderar: false, ...base }]);
  };
  const lote = () => rodar(post("/lote", { de: f.de, ate: f.ate, valor: num(f.valor), empresa: empresa(), vinculo: f.vinc, reajuste_pct: f.usaReaj ? num(f.reaj) : 0, limitar_minimo: f.minimo, aplicar_teto: f.teto }),
    (x) => `${x.lote?.competencias || 0} competências lançadas.`);
  const colar = () => rodar(post("/colar", { texto: f.texto, empresa: empresa(), vinculo: f.vinc }), (x) => `${x.colado?.linhas || 0} linhas lançadas${x.colado?.erros.length ? `; linhas não reconhecidas: ${x.colado.erros.join(", ")}` : ""}.`);
  const limpar = () => {
    if (!/^\d{2}\/\d{4}$/.test(f.de) || !/^\d{2}\/\d{4}$/.test(f.ate)) { setErro("Informe De e Até no formato MM/AAAA."); return; }
    const [a, b] = [chave(f.de), chave(f.ate)];
    salvar(d.itens.filter((x) => !(chave(x.competencia) >= a && chave(x.competencia) <= b && (!f.vinc || x.vinculo === f.vinc))));
  };
  const relatorio = async (tipo = "relatorio-link") => {
    const w = Platform.OS === "web" ? (globalThis as any).open("", "_blank") : null;  // abre a aba antes de esperar: o Safari bloqueia janela aberta depois
    let u = "";
    try { u = `${API_URL}${(await api<{ url: string }>(`${url}/${tipo}`, { method: "POST" })).url}`; } catch (e) { w?.close(); setErro(erroTxt(e)); return; }
    if (Platform.OS === "web") { if (w) w.location.href = u; else (globalThis as any).open(u, "_blank"); } else await Linking.openURL(u);
  };
  const r = d.resumo;
  const nAntigos = d.itens.filter((x) => chave(x.competencia) < "199407").length;
  const itens = (filtro === "limites" ? d.itens.filter((x) => lin[x.competencia]?.acima || lin[x.competencia]?.abaixo) : d.itens).filter((x) => antigos || chave(x.competencia) >= "199407");
  const anos: { ano: string; its: { x: It; i: number }[] }[] = [];
  itens.slice(0, ver).forEach((x, i) => { const a = x.competencia.slice(3); const g = anos[anos.length - 1]; if (g && g.ano === a) g.its.push({ x, i }); else anos.push({ ano: a, its: [{ x, i }] }); });
  const pen = d.pensao?.ativo ? d.pensao : null;
  const pensaoItem = pen ? d.beneficios.outros.find((o) => o.instituidor) : undefined;
  const mediaFinal = d.correcao ? d.correcao.media : r.media;
  const op = (v: string, on: (t: string) => void, ops: [string, string][], id: string) => (
    <View style={s.linhaOp}>{ops.map(([k, t]) => <Pressable key={k} onPress={() => on(k)} style={[s.op, v === k && s.opOn]} testID={`${id}-${k}`} accessibilityState={{ selected: v === k }}><Text style={[s.opT, v === k && s.opTOn]}>{t}</Text></Pressable>)}</View>
  );
  const marca = (v: boolean, on: () => void, t: string, id: string) => (
    <Pressable onPress={on} style={s.marca} testID={id} accessibilityRole="checkbox" accessibilityState={{ checked: v }}>
      <View style={[s.caixa, v && s.caixaOn]}>{v ? <Text style={s.caixaT}>✓</Text> : null}</View><Text style={s.opT}>{t}</Text>
    </Pressable>
  );
  const escolhaVinc = d.vinculos.length ? op(f.vinc, (t) => setF({ ...f, vinc: t }), [["", "Outro / informar empresa"], ...d.vinculos.map((v) => [v.pid, v.empresa || v.pid] as [string, string])], "sal-vinc") : null;
  const campoEmp = !f.vinc ? <TextInput style={s.in} value={f.empresa} onChangeText={(t) => setF({ ...f, empresa: t })} placeholder="Empresa / empregador" placeholderTextColor={colors.muted} testID="sal-empresa" /> : null;
  const outrosBloco = (
      <View style={{ gap: spacing.sm }} testID="sal-outros">
        <Text style={s.lab}>Auxílio por incapacidade, auxílio-acidente e pensão</Text>
        <Text style={s.dica}>💡 Valores estimados com a mesma média. A pensão usa a cota familiar: 50% + 10% por dependente{pen?.dependentes?.length ? "." : ". Informe quantos dependentes o segurado tem."}</Text>
        {d.beneficios.outros.filter((o) => !o.instituidor).map((o, i) => (
          <View key={o.beneficio} style={[s.ben, !o.cumpre && { borderStyle: "dashed" }]} testID={`sal-outro-${i}`}>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={s.lab}>{o.cumpre ? "✓ " : "○ "}{o.beneficio}</Text>
              <Text style={s.p}>{o.fundamento}</Text>
              <Text style={s.p}>{o.requisitos}</Text>
              {o.duracao ? <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]} testID={`sal-pensao-duracao`}>Duração: {o.duracao}</Text> : null}
      </View>
            <Text style={s.benV}>{brl(o.valor)}</Text>
          </View>
        ))}
        {d.beneficios.outros.some((o) => /pens/i.test(o.beneficio) && !o.instituidor) ? (
              <View style={[s.lacuna, { borderColor: colors.border }]} testID="sal-pensao-extras">
          <Text style={s.lab}>Para a pensão: dependentes e cônjuge</Text>
        {pen?.dependentes?.length ? <Text style={s.p} testID="sal-dep-lista">{pen.dependentes.length} dependente(s) informado(s) no Tempo de contribuição; a cota conta só quem tem direito.</Text> : <View style={s.linhaOp}>{[1, 2, 3, 4, 5].map((n) => (
          <Pressable key={n} onPress={() => rodar(api<Dados>(`${url}/dib`, { method: "PUT", body: JSON.stringify({ dib: d.dib || "", dependentes: n }) }))} style={[s.op, d.dependentes === n && s.opOn]} testID={`sal-dep-${n}`} accessibilityRole="button" accessibilityState={{ selected: d.dependentes === n }} aria-selected={d.dependentes === n}>
            <Text style={[s.opT, d.dependentes === n && s.opTOn]}>{n === 5 ? "5 ou mais" : `${n} dependente${n > 1 ? "s" : ""}`}</Text>
          </Pressable>
        ))}</View>}
        {pen?.dependentes?.length ? null : <><View style={{ flexDirection: "row", gap: spacing.sm }}>
          <Text style={[s.lab, { flex: 1 }]}>Nascimento do cônjuge</Text><Text style={[s.lab, { flex: 1 }]}>Anos de união</Text>
        </View>
        <View style={{ flexDirection: "row", gap: spacing.sm }}>
          <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} keyboardType="number-pad" placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} testID="sal-conj-nasc"
            value={conj?.nasc ?? (d.conjuge_nascimento ? d.conjuge_nascimento.split("-").reverse().join("/") : "")}
            onChangeText={(t) => setConj({ nasc: t.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2})\/(\d{2})(\d)/, "$1/$2/$3"), uniao: conj?.uniao ?? String(d.uniao_anos ?? "") })} />
          <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} keyboardType="decimal-pad" placeholder="Ex.: 5" placeholderTextColor={colors.muted} testID="sal-conj-uniao"
            value={conj?.uniao ?? (d.uniao_anos != null ? String(d.uniao_anos) : "")} onChangeText={(t) => setConj({ nasc: conj?.nasc ?? (d.conjuge_nascimento ? d.conjuge_nascimento.split("-").reverse().join("/") : ""), uniao: t.replace(/[^\d,]/g, "") })} />
        </View>
        {conj ? (
          <Pressable style={[s.ac, s.acPrim]} testID="sal-conj-salvar" onPress={() => {
            const m = conj.nasc.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
            if (conj.nasc && !m) { setErroConj("Informe o nascimento do cônjuge como DD/MM/AAAA."); return; }
            api<Dados>(`${url}/dib`, { method: "PUT", body: JSON.stringify({ dib: d.dib || "", conjuge_nascimento: m ? `${m[3]}-${m[2]}-${m[1]}` : "", uniao_anos: Number(conj.uniao.replace(",", ".")) || 0 }) })
              .then((x) => { setD(x); setConj(null); setErroConj(""); }).catch((e) => setErroConj(erroTxt(e)));
          }}><Text style={[s.acT, { color: colors.onBrandPrimary }]}>Calcular duração da pensão</Text></Pressable>
        ) : null}
        {erroConj ? <Text style={s.erro} testID="sal-conj-erro">{erroConj}</Text> : null}</>}
        </View>
        ) : null}
      </View>
  );
  const acoes: [string, string, () => void][] = [
    ["+ Incluir salário", "sal-incluir", () => abrir("incluir")], ["Lançar em lote", "sal-lote", () => { setAba("lote"); abrir("lote"); }], ["Colar planilha / CSV", "sal-colar", () => { setAba("lote"); abrir("colar"); }],
    ["Alterar competência", "sal-alterar", () => abrir("alterar")], ["Excluir selecionado", "sal-excluir", () => { if (!selI) { setErro("Toque numa competência da tabela primeiro."); return; } salvar(d.itens.filter((x) => x.sid !== sel)); setSel(""); }],
    ["Importar do CNIS", "sal-importar", () => rodar(post("/importar-cnis"), (x) => `${x.importados || 0} salários trazidos do CNIS; os lançados à mão foram mantidos.`)],
    ["Limpar intervalo", "sal-limpar", () => abrir("limpar")], [confRest ? "Confirmar: voltar ao documento" : "Restaurar origem", "sal-restaurar", () => { if (!d.originais_ids.length) { setErro("Não há leitura de documento para restaurar: os salários lançados à mão foram mantidos."); return; } if (!confRest) { setConfRest(true); setOk("Toque de novo para confirmar: os ajustes manuais, lotes e linhas coladas serão apagados."); return; } setConfRest(false); rodar(post("/restaurar")); }],
    [selI?.desconsiderar ? "Voltar a considerar vínculo" : "Desconsiderar vínculo", "sal-desconsiderar", () => { if (!selI) { setErro("Toque numa competência do vínculo primeiro."); return; } rodar(post("/desconsiderar-vinculo", { sid: selI.sid, desconsiderar: !selI.desconsiderar })); }],
  ];

  return (
    <View style={s.wrap} testID="salarios">
      <EtapasCalculo tempoOk={!!d.tempo_ok} mediaOk={d.itens.length > 0} atual="media" onIr={onAbrirTempo} />
      {pen ? (
        <View style={[s.banner, s.bannerPen]} testID="sal-pensao-banner">
          <Text style={s.lab}>Pensão por morte: salários do instituidor{pen.nome ? ` (${pen.nome})` : ""}</Text>
          <Text style={s.p}>{pen.obito ? `Média e tempo contados só até o óbito (${pen.obito.split("-").reverse().join("/")}).` : "Informe a data do óbito em Tempo de contribuição."} O cálculo usa os dados de quem faleceu, não do cliente.</Text>
        </View>
      ) : d.regra_escolhida ? (
        <View style={s.banner} testID="sal-regra-tempo">
          <Text style={s.lab}>Regra escolhida no Tempo: {d.regra_escolhida}</Text>
          <Text style={s.p}>A média abaixo segue essa regra ({REGRA_CURTA.find(([k]) => k === d.regra)?.[1] || d.regra}). Para trocar, abra “Regra da aposentadoria ou do pedido” abaixo.</Text>
        </View>
      ) : null}
      <View style={[s.totais, !largo && { flexDirection: "column" }]} testID="sal-totais">
        <View style={[s.totMain, largo && { flex: 1.2 }]} testID="sal-c-media">
          <View style={s.rowDica}><Text style={s.totT}>{d.correcao ? "Média corrigida até a DIB" : "Média apurada"}</Text><Dica t="A média é calculada pelo motor do app: não gasta crédito. Só a leitura de documento por IA (foto ou escaneado) usa o saldo de leituras (1 crédito cobre várias leituras)." termos={["Média", "DIB", "Teto"]} testID="sal-media-gl" /></View>
          <Text style={s.totV}>{r.regra_texto.startsWith("Rural") ? "1 salário mínimo" : brl(mediaFinal)}</Text>
          <Text style={s.p}>{`100%: ${brl(d.correcao ? d.correcao.media_100 : r.media_100)} · 80% maiores: ${brl(d.correcao ? d.correcao.media_80 : r.media_80)}`}</Text>
          {d.correcao ? <Text style={s.p}>Sem correção: {brl(r.media)}{d.correcao.completa ? "" : ` · faltam índices de ${d.correcao.meses_sem_indice.slice(0, 3).join(", ")}`}</Text> : <Text style={s.p}>Informe a DIB para corrigir</Text>}
        </View>
        <View style={[s.totGrade, largo && { flex: 1.8 }]}>
          <Mini t="Competências" v={String(r.competencias)} n={`${r.com_contribuicao} com contribuição`} id="sal-c-total" />
          <Mini t="Na média" v={String(r.na_media)} n={`${d.lacunas.total} sem recolhimento`} />
          <Mini t="Acima do teto" v={String(r.acima_teto)} n={r.restituivel ? `restituição ${brl(r.restituivel)}` : "sem restituição"} tom={r.acima_teto ? "warn" : ""} id="sal-c-teto" />
          <Mini t="Abaixo do mínimo" v={String(r.abaixo_minimo)} n="após a Reforma" tom={r.abaixo_minimo ? "err" : ""} />
        </View>
      </View>
      <Text style={s.h}>Como deseja informar os salários de contribuição?</Text>
      {op(aba, (t) => { setAba(t as "mes" | "lote"); setPainel(t === "lote" ? "lote" : ""); }, [["mes", "Por competência (mês a mês)"], ["lote", "Lançar em lote / colar planilha ou CNIS"]], "sal-aba")}
      {pen ? null : <Recolhivel titulo="Regra da aposentadoria ou do pedido" resumo={`Em uso: ${REGRA_CURTA.find(([k]) => k === d.regra)?.[1] || d.regra}${d.elegibilidade?.[d.regra] ? (d.elegibilidade[d.regra].cumpre ? " · cumprida" : " · ainda não cumprida") : ""}`} testID="sal-regras-bloco"><View style={{ gap: spacing.sm }}>
      {d.regra_indicada && !d.regra_escolhida ? (
        <View style={[s.banner, { gap: 6 }]} testID="sal-regra-indicada">
          <Text style={s.lab}>★ Regra da média indicada pelo sistema: {REGRA_CURTA.find(([k]) => k === d.regra_indicada)?.[1] || d.regra_indicada}</Text>
          <Text style={s.p}>{d.regra_indicada_motivo}{d.regra_auto ? " Ela já está aplicada abaixo." : " Você escolheu outra regra."}</Text>
          {!d.regra_auto && d.regra !== d.regra_indicada ? <Pressable onPress={() => rodar(api<Dados>(`${url}/regra-auto`, { method: "POST" }))} disabled={busy} testID="sal-regra-voltar" accessibilityRole="button" style={[s.ac, { alignSelf: "flex-start" }]}><Text style={s.acT}>Usar a regra indicada</Text></Pressable> : null}
        </View>
      ) : null}
      {op(d.regra, (t) => { if (t !== d.regra) rodar(api<Dados>(`${url}/regra`, { method: "PUT", body: JSON.stringify({ regra: t }) })); }, REGRA_CURTA.map(([k, t]) => [k, `${k === d.regra_indicada ? "★" : d.elegibilidade?.[k]?.cumpre ? "✓" : "○"} ${t}`] as [string, string]), "sal-regra")}
      {d.elegibilidade?.[d.regra] ? (
        <Text style={[s.info, d.elegibilidade[d.regra].cumpre ? s.eleOk : s.eleNao]} testID="sal-elegibilidade">
          {d.elegibilidade[d.regra].cumpre ? "✓ " : "⚠ "}{d.elegibilidade[d.regra].texto}{d.elegibilidade[d.regra].cumpre ? "" : ". A média é mostrada, mas esta regra ainda não pode ser usada."}
        </Text>
      ) : null}
      <Dica t="A média muda conforme a regra: após a Reforma usa 100% dos salários desde 07/1994; no direito adquirido até 13/11/2019 e na pessoa com deficiência, os 80% maiores; no rural, o benefício é de um salário mínimo." termos={["Direito adquirido", "Salário de benefício"]} testID="sal-dica-regra" /></View></Recolhivel>}
      <Recolhivel titulo={pen ? "Data do óbito ou do pedido (DIB)" : "Data do pedido (DIB) para corrigir os salários"} resumo={d.dib ? `DIB: ${d.dib.split("-").reverse().join("/")}` : "Sem DIB: salários sem correção"} testID="sal-dib-bloco"><View style={{ gap: spacing.sm }}>
      <View style={s.rowDica}><Text style={s.lab}>{pen ? "Data do óbito ou do pedido (DIB) para corrigir os salários" : "Data do pedido (DIB) para corrigir os salários"}</Text><Dica t="Cada salário é corrigido até o mês anterior à DIB pelo índice oficial da Previdência (INPC; IGP-DI de 05/1996 a 01/2004), como o INSS faz na média. A DIB também é a DER usada para conferir as regras no Tempo." termos={["DIB", "DER", "DIP"]} testID="sal-dib-gl" /></View>
      <TextInput style={s.in} value={dibTxt ?? (d.dib ? d.dib.split("-").reverse().join("/") : "")} keyboardType="number-pad" placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} testID="sal-dib"
        onChangeText={(t) => {
          const m = t.replace(/\D/g, "").slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2})\/(\d{2})(\d)/, "$1/$2/$3");
          setDibTxt(m);
          const iso = m.length === 10 ? `${m.slice(6)}-${m.slice(3, 5)}-${m.slice(0, 2)}` : m === "" ? "" : null;
          setErroDib("");
          if (iso !== null && iso !== d.dib) api<Dados>(`${url}/dib`, { method: "PUT", body: JSON.stringify({ dib: iso }) }).then(setD).catch((e) => setErroDib(erroTxt(e)));
        }} />
      {erroDib ? <Text style={s.erro} testID="sal-dib-erro">{erroDib}</Text> : null}
      </View></Recolhivel>
      {d.lacunas.total ? (
        <Recolhivel titulo={`${d.lacunas.total} mês(es) de vínculo sem salário lançado`} resumo="Toque para ver e preencher" testID="sal-lacunas-bloco">
        <View style={s.lacuna} testID="sal-lacunas">
          <Text style={s.lab}>{d.lacunas.total} mês(es) de vínculo registrado sem salário lançado</Text>
          <Text style={s.p}>Ex.: {d.lacunas.amostra.slice(0, 4).map((x) => `${x.competencia} (${x.empresa || "vínculo"})`).join(", ")}{d.lacunas.sem_tabela ? ` · ${d.lacunas.sem_tabela} sem tabela de mínimo` : ""}</Text>
          <Text style={s.dica}>💡 Com carteira assinada, o mês sem salário pode entrar pelo salário mínimo (Lei 8.213/1991, art. 35). Após 13/11/2019, mês abaixo do mínimo só conta se for complementado (EC 103/2019, art. 29). Pergunte ao cliente antes de preencher.</Text>
          {marca(autoriza, () => setAutoriza(!autoriza), "O cliente autorizou preencher esses meses com o salário mínimo", "sal-autoriza")}
          <Pressable onPress={() => rodar(post("/preencher-minimo"), (x) => `${x.preenchidos || 0} meses preenchidos com o salário mínimo.`)} disabled={!autoriza || busy} style={[s.ac, s.acPrim, (!autoriza || busy) && { opacity: 0.5 }]} testID="sal-preencher-minimo">
            <Text style={[s.acT, { color: colors.onBrandPrimary }]}>Preencher com o salário mínimo</Text>
          </Pressable>
        </View>
        </Recolhivel>
      ) : null}
      <Recolhivel titulo="Atrasados para ação judicial (DER)" resumo="Quanto deveria ter recebido desde o pedido negado" testID="sal-atrasados">
        <CalculoAtrasados casoId={casoId} />
      </Recolhivel>
      <View style={[s.area, largo && { flexDirection: "row", alignItems: "flex-start" }]}>
        <View style={{ flex: 1, gap: spacing.sm, minWidth: 0 }}>
          <View style={s.tabCab}>
            <Text style={[s.h, { flex: 1 }]}>{d.pensao?.ativo ? "Salários do instituidor, mês a mês" : "Salários de contribuição, mês a mês"}</Text>
            <Text style={s.p}>{r.competencias} competências{d.itens.length ? ` · ${d.itens[0].competencia} a ${d.itens[d.itens.length - 1].competencia}` : ""}</Text>
          </View>
          {nAntigos ? (
            <Pressable onPress={() => setAntigos(!antigos)} style={[s.op, { alignSelf: "flex-start" }, antigos && s.opOn]} testID="sal-antigos" accessibilityRole="button" accessibilityState={{ selected: antigos }}>
              <Text style={[s.opT, antigos && s.opTOn]}>{antigos ? `Ocultar os ${nAntigos} salários antes de 07/1994` : `Mostrar ${nAntigos} salários antes de 07/1994 (fora da média do INSS)`}</Text>
            </Pressable>
          ) : null}
          {op(filtro, (t) => setFiltro(t as "todas" | "limites"), [["todas", `Todas (${d.itens.length - (antigos ? 0 : nAntigos)})`], ["limites", `Acima do teto / abaixo do mínimo (${r.acima_teto + r.abaixo_minimo})`]], "sal-filtro")}
          <ScrollView horizontal={false} contentContainerStyle={{ flex: 1 }}>
            <View style={[s.tab, { flex: 1 }]}>
              {largo ? <View style={[s.lin, s.cab]}>{COLS.map(([c, fx, dir]) => <Text key={c} style={[s.cel, s.celCab, { flex: fx }, dir && s.num]}>{c}</Text>)}</View> : null}
              {itens.length === 0 ? <Text style={[s.cel, { padding: spacing.md }]}>Nenhum salário ainda. Use “Incluir salário”, “Lançar em lote” ou cole as linhas da planilha / CNIS.</Text> : null}
              {anos.map((g) => {
                const fech = fechados.includes(g.ano);
                const soma = g.its.reduce((a, { x }) => a + x.valor, 0);
                const usado = Array.from(new Set(g.its.map(({ x }) => x.competencia))).reduce((a, c) => a + (corr[c]?.corrigido ?? lin[c]?.considerado ?? 0), 0);
                return (
                  <View key={g.ano}>
                    <Pressable onPress={() => setFechados(fech ? fechados.filter((a) => a !== g.ano) : [...fechados, g.ano])} style={s.ano} testID={`sal-ano-${g.ano}`} accessibilityRole="button" accessibilityState={{ expanded: !fech }}>
                      <Text style={s.anoT}>{fech ? "▸" : "▾"} {g.ano}</Text>
                      <Text style={s.anoP}>{g.its.length} {g.its.length === 1 ? "mês" : "meses"}</Text>
                      <Text style={[s.anoP, { marginLeft: "auto" }]}>Soma {brl(soma)}</Text>
                      <Text style={[s.anoT, s.num]}>Na média {brl(usado)}</Text>
                    </Pressable>
                    {fech ? null : g.its.map(({ x, i }) => {
                      const l = lin[x.competencia];
                      const c = corr[x.competencia];
                      const doc = x.origem === "documento" && !x.ajustado;
                      const fora = x.desconsiderar || (!!pen?.obito && chave(x.competencia) >= `${pen.obito.slice(0, 4)}${pen.obito.slice(5, 7)}`);
                      if (!largo) return (  // celular: linha compacta, sem rolagem lateral
                        <Pressable key={x.sid} onPress={() => setSel(sel === x.sid ? "" : x.sid)} style={[s.linM, i % 2 === 1 && s.zebra, sel === x.sid && s.linSel, x.desconsiderar && { opacity: 0.55 }]} testID={`sal-linha-${i + 1}`} accessibilityState={{ selected: sel === x.sid }}>
                          <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                            <Text style={s.anoP}>{x.competencia}{l?.acima ? "  · acima do teto" : ""}{l?.abaixo ? "  · abaixo do mínimo" : ""}</Text>
                            <Text style={[s.miniN, { fontSize: 12 }]} numberOfLines={1}>{x.empresa || "—"} · {x.desconsiderar ? "Desconsiderado" : doc ? x.documento || "Documento" : x.lote || ENTRADA[x.origem] || "Ajuste manual"}</Text>
                          </View>
                          <View style={{ alignItems: "flex-end", gap: 2 }}>
                            <Text style={[s.num, s.valor, { color: colors.onSurface }]}>{brl(x.valor)}</Text>
                            <Text style={[s.num, { fontSize: 12, fontWeight: "800", color: fora ? colors.muted : colors.brandPrimary }]}>{fora ? (x.desconsiderar ? "fora da média" : "após o óbito: fora") : `média ${brl(c?.corrigido ?? l?.considerado ?? x.valor)}`}</Text>
                          </View>
                        </Pressable>
                      );
                      return (
                        <Pressable key={x.sid} onPress={() => setSel(sel === x.sid ? "" : x.sid)} style={[s.lin, i % 2 === 1 && s.zebra, sel === x.sid && s.linSel, x.desconsiderar && { opacity: 0.55 }]} testID={`sal-linha-${i + 1}`} accessibilityState={{ selected: sel === x.sid }}>
                          <Text style={[s.cel, s.muted, { flex: COLS[0][1] }]}>{String(i + 1).padStart(3, "0")}</Text>
                          <Text style={[s.cel, { flex: COLS[1][1], fontWeight: "700" }]}>{x.competencia}</Text>
                          <View style={[s.celV, { flex: COLS[2][1], justifyContent: "flex-end" }]}>
                            <Text style={[s.cel, s.num, s.valor, { paddingHorizontal: 0 }]}>{brl(x.valor)}</Text>
                            {l?.acima ? <Text style={[s.chip, s.chipTeto]}>acima do teto</Text> : null}
                            {l?.abaixo ? <Text style={[s.chip, s.chipMin]}>abaixo do mínimo</Text> : null}
                          </View>
                          <Text style={[s.cel, s.num, { flex: COLS[3][1] }, !c && s.muted]}>{c ? `${brl(c.corrigido)}\n×${c.fator.toFixed(4).replace(".", ",")}` : "—"}</Text>
                          <Text style={[s.cel, s.num, { flex: COLS[4][1], fontWeight: "800", color: fora ? colors.muted : colors.brandPrimary }]}>{fora ? "fora" : brl(c?.corrigido ?? l?.considerado ?? x.valor)}</Text>
                          <Text style={[s.cel, { flex: COLS[5][1] }]} numberOfLines={2}>{x.empresa || "—"}{l && l.vinculos > 1 ? ` · ${l.vinculos} vínculos somam ${brl(l.soma)}` : ""}</Text>
                          <View style={[s.celV, { flex: COLS[6][1] }]}>
                            <Text style={[s.selo, doc ? s.seloDoc : s.seloMan]} numberOfLines={1}>{x.desconsiderar ? "Desconsiderado" : doc ? `${x.documento || "Documento"}${x.pagina ? ` p. ${x.pagina}` : ""}` : x.lote || ENTRADA[x.origem] || "Ajuste manual"}</Text>
                            {!doc && d.originais_ids.includes(x.sid) ? <Pressable onPress={() => rodar(post(`/restaurar?sid=${encodeURIComponent(x.sid)}`))} testID={`sal-restaurar-${i + 1}`} style={{ minHeight: 44, justifyContent: "center" }}><Text style={s.link}>Restaurar</Text></Pressable> : null}
                          </View>
                        </Pressable>
                      );
                    })}
                  </View>
                );
              })}
              {itens.length > 0 && !largo ? (
                <View style={[s.linM, s.total]} testID="sal-total-linha">
                  <Text style={[s.anoT, { flex: 1 }]}>Média usada · {r.na_media} competências</Text>
                  <Text style={[s.anoT, s.num]}>{brl(d.correcao ? d.correcao.media : r.media)}</Text>
                </View>
              ) : null}
              {itens.length > 0 && largo ? (
                <View style={[s.lin, s.total]} testID="sal-total-linha">
                  <Text style={[s.cel, s.celCab, { flex: COLS[0][1] + COLS[1][1] }]}>Média usada</Text>
                  <Text style={[s.cel, s.num, { flex: COLS[2][1] }]}>{brl(r.media)}</Text>
                  <Text style={[s.cel, s.num, { flex: COLS[3][1] }]}>{d.correcao ? brl(d.correcao.media) : "—"}</Text>
                  <Text style={[s.cel, s.num, s.celCab, { flex: COLS[4][1], color: colors.brandPrimary }]}>{brl(d.correcao ? d.correcao.media : r.media)}</Text>
                  <Text style={[s.cel, s.muted, { flex: COLS[5][1] + COLS[6][1] }]}>{r.na_media} competências na média · {r.regra_texto}</Text>
                </View>
              ) : null}
              {itens.length > ver ? <Pressable onPress={() => setVer(ver + 120)} style={[s.ac, { margin: spacing.sm }]} testID="sal-mais"><Text style={s.acT}>Mostrar mais ({itens.length - ver})</Text></Pressable> : null}
            </View>
          </ScrollView>
        </View>
        <View style={[s.acoes, largo && { width: 250 }]}>
          {acoes.map(([t, id, fn], i) => (
            <Pressable key={id} onPress={fn} disabled={busy} testID={id} accessibilityRole="button" style={[s.ac, i === 0 && s.acPrim, id === "sal-excluir" && s.acExc, busy && { opacity: 0.6 }]}>
              <Text style={[s.acT, i === 0 && { color: colors.onBrandPrimary }, id === "sal-excluir" && { color: colors.error }]}>{t}</Text>
            </Pressable>
          ))}
        </View>
      </View>
      {painel === "incluir" || painel === "alterar" ? (
        <View style={s.form} testID="sal-form">
          <Text style={s.h}>{painel === "incluir" ? "Incluir salário" : "Alterar competência"}</Text>
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={f.comp} onChangeText={(t) => setF({ ...f, comp: mesk(t) })} placeholder="Competência MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="sal-f-comp" />
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={f.valor} onChangeText={(t) => setF({ ...f, valor: t.replace(/[^\d,.]/g, "") })} placeholder="Valor R$" placeholderTextColor={colors.muted} keyboardType="decimal-pad" testID="sal-f-valor" />
          </View>
          {escolhaVinc}{campoEmp}
          <Text style={s.dica}>💡 Dois vínculos no mesmo mês aparecem separados, mas somam na competência. Valor acima do teto fica guardado como digitado: entra na média só até o teto e indica possível restituição.</Text>
          <Botoes onCancel={() => setPainel("")} onOk={confirmarMes} busy={busy} />
        </View>
      ) : null}
      {painel === "lote" ? (
        <View style={s.form} testID="sal-painel-lote">
          <Text style={s.h}>Lançamento rápido em lote / intervalo</Text>
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={f.de} onChangeText={(t) => setF({ ...f, de: mesk(t) })} placeholder="De MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="sal-l-de" />
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={f.ate} onChangeText={(t) => setF({ ...f, ate: mesk(t) })} placeholder="Até MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="sal-l-ate" />
          </View>
          <TextInput style={s.in} value={f.valor} onChangeText={(t) => setF({ ...f, valor: t.replace(/[^\d,.]/g, "") })} placeholder="Valor mensal R$" placeholderTextColor={colors.muted} keyboardType="decimal-pad" testID="sal-l-valor" />
          {escolhaVinc}{campoEmp}
          {marca(f.usaReaj, () => setF({ ...f, usaReaj: !f.usaReaj }), "Aplicar reajuste anual (%) a cada janeiro", "sal-l-usareaj")}
          {f.usaReaj ? <TextInput style={s.in} value={f.reaj} onChangeText={(t) => setF({ ...f, reaj: t.replace(/[^\d,]/g, "") })} placeholder="Reajuste anual % (ex.: 5,5)" placeholderTextColor={colors.muted} keyboardType="decimal-pad" testID="sal-l-reaj" /> : null}
          {marca(f.minimo, () => setF({ ...f, minimo: !f.minimo }), "Não deixar abaixo do salário mínimo de cada ano", "sal-l-minimo")}
          {marca(f.teto, () => setF({ ...f, teto: !f.teto }), "Limitar ao teto do INSS de cada mês", "sal-l-teto")}
          <Text style={s.dica}>💡 O lote substitui o que já havia no intervalo para o mesmo vínculo. Depois de aplicar, você vê o valor usado em cada ano.</Text>
          <Botoes onCancel={() => setPainel("")} onOk={lote} busy={busy} ok="Aplicar em lote" />
        </View>
      ) : null}
      {painel === "colar" ? (
        <View style={s.form} testID="sal-painel-colar">
          <Text style={s.h}>Colar dados de planilha / CNIS</Text>
          <TextInput style={[s.in, { minHeight: 140, textAlignVertical: "top", paddingTop: spacing.sm }]} multiline value={f.texto} onChangeText={(t) => setF({ ...f, texto: t })} placeholder={"01/2024; 7.786,02\n02/2024; 7.786,02"} placeholderTextColor={colors.muted} testID="sal-c-texto" />
          {escolhaVinc}{campoEmp}
          <Text style={s.dica}>💡 Uma linha por mês: MM/AAAA e o valor, separados por ponto e vírgula, tabulação ou espaço. Uma 3ª coluna opcional informa a empresa.</Text>
          <Botoes onCancel={() => setPainel("")} onOk={colar} busy={busy} ok="Lançar linhas" />
        </View>
      ) : null}
      {painel === "limpar" ? (
        <View style={s.form} testID="sal-painel-limpar">
          <Text style={s.h}>Limpar intervalo</Text>
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={f.de} onChangeText={(t) => setF({ ...f, de: mesk(t) })} placeholder="De MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="sal-x-de" />
            <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={f.ate} onChangeText={(t) => setF({ ...f, ate: mesk(t) })} placeholder="Até MM/AAAA" placeholderTextColor={colors.muted} keyboardType="number-pad" testID="sal-x-ate" />
          </View>
          {escolhaVinc}
          <Text style={s.dica}>💡 Sem vínculo escolhido, apaga todas as competências do intervalo. “Restaurar origem” volta tudo à leitura do documento.</Text>
          <Botoes onCancel={() => setPainel("")} onOk={limpar} busy={busy} ok="Limpar" />
        </View>
      ) : null}
      {erro ? <Text style={s.erro} testID="sal-erro">{erro}</Text> : null}
      {ok ? <Text style={s.ok} testID="sal-ok">{ok}</Text> : null}
      {d.lote?.anos.length ? <Text style={s.info} testID="sal-anos">Reajuste por ano: {d.lote.anos.map((a) => `${a.ano}: ${brl(a.valor)}${a.minimo ? ` (mínimo ${brl(a.minimo)})` : ""}`).join(" · ")}</Text> : null}
      <Pressable onPress={() => relatorio()} disabled={busy} testID="sal-relatorio" accessibilityRole="button" style={s.relat}><Text style={s.relatT}>📄 Gerar relatório de salários</Text></Pressable>
      <Pressable onPress={() => relatorio("carta-link")} disabled={busy} testID="sal-carta" accessibilityRole="button" style={[s.ac, { borderColor: colors.success, minHeight: 52 }]}><Text style={[s.acT, { color: colors.success }]}>✉️ Carta ao cliente: melhor regra, valor e data</Text></Pressable>
      <View style={s.linhaOp}>
        {(["whatsapp", "email"] as const).map((c) => (
          <Pressable key={c} onPress={() => { setEnvio({ canal: c, destino: envio?.canal === c ? envio.destino : "" }); setEnvioMsg(""); }} style={[s.op, envio?.canal === c && s.opOn]} testID={`sal-enviar-${c}`} accessibilityRole="button">
            <Text style={[s.opT, envio?.canal === c && s.opTOn]}>{c === "whatsapp" ? "Enviar carta pelo WhatsApp" : "Enviar carta por e-mail"}</Text>
          </Pressable>
        ))}
      </View>
      {envio ? (
        <View style={{ flexDirection: "row", gap: spacing.sm }}>
          <TextInput style={[s.in, { flex: 1, minWidth: 0 }]} value={envio.destino} onChangeText={(t) => setEnvio({ ...envio, destino: t })} autoCapitalize="none"
            keyboardType={envio.canal === "email" ? "email-address" : "phone-pad"} placeholder={envio.canal === "email" ? "E-mail do cliente" : "WhatsApp com DDD"} placeholderTextColor={colors.muted} testID="sal-enviar-destino" />
          <Pressable style={[s.ac, s.acPrim, enviando && { opacity: 0.6 }]} disabled={busy || enviando} testID="sal-enviar-ok" onPress={async () => {
            setEnviando(true);
            const w = Platform.OS === "web" && envio.canal === "whatsapp" ? (globalThis as any).open("", "_blank") : null;
            try {
              const x = await api<{ url?: string; canal: string; enviado?: boolean }>(`${url}/carta-enviar`, { method: "POST", body: JSON.stringify(envio) });
              if (x.enviado) { w?.close(); setEnvioMsg("Enviado pelo WhatsApp do escritório, com o link da carta (vale 7 dias)."); }
              else if (x.url) { if (w) w.location.href = x.url; else await Linking.openURL(x.url); setEnvioMsg("WhatsApp aberto com a mensagem e o link da carta (vale 7 dias)."); }
              else setEnvioMsg("E-mail enviado com o link da carta (vale 7 dias).");
            } catch (e) { w?.close(); setEnvioMsg(erroTxt(e)); } finally { setEnviando(false); }
          }}>{enviando ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={[s.acT, { color: colors.onBrandPrimary }]}>Enviar</Text>}</Pressable>
        </View>
      ) : null}
      {envioMsg ? <Text style={s.info} testID="sal-enviar-msg">{envioMsg}</Text> : null}
      {pensaoItem ? (
        <View style={[s.ben, pensaoItem.cumpre ? s.benMelhor : { borderStyle: "dashed" }, !largo && { flexDirection: "column", alignItems: "stretch" }]} testID="sal-pensao-instituidor">
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.lab}>{pensaoItem.cumpre ? "✓ " : "○ "}{pensaoItem.beneficio}</Text>
            <Text style={s.p}>{pensaoItem.fundamento}</Text>
            <Text style={s.p}>{pensaoItem.requisitos}</Text>
            {pensaoItem.duracao && !pensaoItem.por_dependente?.length ? <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>Duração: {pensaoItem.duracao}</Text> : null}
            {(pensaoItem.por_dependente || []).map((x, k) => <Text key={k} style={[s.p, { color: colors.onSurface }]} testID={`sal-pensao-dep-${k}`}>• {x.nome} ({x.parentesco}): {brl(x.cota)} · {x.duracao}</Text>)}
          </View>
          <Text style={[s.benV, pensaoItem.cumpre && { color: colors.success }]}>{brl(pensaoItem.valor)}</Text>
        </View>
      ) : null}
      {pen ? null : <>
      <View style={s.form} testID="sal-quadro">
        <Text style={s.h}>Todos os benefícios: valor estimado</Text>
        <Text style={s.p}>Aposentadorias, auxílios e pensão num só quadro, com a mesma média. O que precisar de informação extra pede aqui mesmo.</Text>
      <View style={{ gap: spacing.sm }} testID="sal-comparativo">
        <Text style={s.lab}>Aposentadorias (RMI por regra)</Text>
        <Dica t={`Valor estimado em cada regra, com a média ${d.beneficios.corrigida ? "corrigida até a DIB" : "sem correção (informe a DIB acima)"}, piso de ${brl(d.beneficios.piso)} e teto de ${brl(d.beneficios.teto)}. A melhor é a de maior RMI entre as regras já cumpridas na DER; ela é a mesma indicada no Tempo de contribuição.`} termos={["RMI", "Coeficiente", "Fator previdenciário"]} testID="sal-comp-gl" />
        {[...d.beneficios.itens].sort((a, b) => Number(b.cumpre) - Number(a.cumpre) || (b.valor || 0) - (a.valor || 0)).map((b, i) => (
          <View key={b.regra} style={[s.ben, b.melhor && s.benMelhor, !b.cumpre && { borderStyle: "dashed" }]} testID={`sal-ben-${i}`}>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={s.lab}>{b.melhor ? "★ Melhor opção · " : b.cumpre ? "✓ " : "○ "}{b.regra}{b.transicao ? " · transição" : b.adquirido ? " · direito adquirido" : ""}</Text>
              <Text style={s.p}>{b.fundamento}{b.coeficiente ? ` · ${String(b.coeficiente).replace(".", ",")}% de ${brl(b.media || 0)}` : ""}</Text>
              {!b.cumpre && b.falta ? <Text style={s.p}>Ainda não cumpre: falta {b.falta}</Text> : null}
              {b.acrescimo_25 ? <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]} testID={`sal-ben-25-${i}`}>Inclui +25% por ajuda permanente: {brl(b.acrescimo_25)} (sem o acréscimo: {brl(b.valor_sem_acrescimo || 0)})</Text> : null}
            </View>
            <Text style={[s.benV, b.melhor && { color: colors.success }]}>{b.valor == null ? "—" : brl(b.valor)}</Text>
          </View>
        ))}
        {!d.beneficios.itens.some((b) => b.cumpre) ? <Text style={s.p}>Nenhuma regra cumprida ainda: os valores mostram quanto seria ao cumprir.</Text> : null}
      </View>
      {outrosBloco}
      </View>
      {d.beneficios.melhor_data ? (
        <View style={s.form} testID="sal-melhor-data">
          <Text style={s.h}>Melhor data do pedido</Text>
          <Text style={s.dica}>💡 {d.beneficios.melhor_data.nota}</Text>
          {d.beneficios.melhor_data.recomendacao ? <Text style={[s.lab, { color: colors.success }]} testID="sal-recomendacao">Recomendação: {d.beneficios.melhor_data.recomendacao === "agora" ? "pedir agora" : (d.beneficios.melhor_data.hoje ? `esperar até ${d.beneficios.melhor_data.recomendacao}` : `pedir a partir de ${d.beneficios.melhor_data.recomendacao}, quando cumprir a primeira regra`)}</Text> : null}
          {d.beneficios.melhor_data.melhor ? (
            <Text style={[s.info, d.beneficios.melhor_data.recomendacao !== "agora" && s.eleOk]} testID="sal-melhor-data-txt">
              {d.beneficios.melhor_data.melhor.espera_meses === 0 ? `Pedir já: ${brl(d.beneficios.melhor_data.melhor.valor)} (${d.beneficios.melhor_data.melhor.regra}).`
                : `Maior valor em ${d.beneficios.melhor_data.melhor.mes}: ${brl(d.beneficios.melhor_data.melhor.valor)} (${d.beneficios.melhor_data.melhor.regra}), após ${d.beneficios.melhor_data.melhor.espera_meses} meses${d.beneficios.melhor_data.hoje ? `; hoje seria ${brl(d.beneficios.melhor_data.hoje)} (+${brl(d.beneficios.melhor_data.melhor.ganho_mensal || 0)} por mês${d.beneficios.melhor_data.melhor.compensa_em_meses ? `; os meses de espera se pagam em ${d.beneficios.melhor_data.melhor.compensa_em_meses} meses de benefício` : ""})` : `; hoje ainda não cumpre nenhuma regra${d.beneficios.melhor_data.primeira ? ` (a primeira é em ${d.beneficios.melhor_data.primeira.mes}: ${brl(d.beneficios.melhor_data.primeira.valor || 0)})` : ""}`}.`}
            </Text>
          ) : <Text style={s.p}>Nenhuma regra cumprida nos próximos 5 anos com os dados de hoje.</Text>}
          {d.beneficios.melhor_data.serie.some((x) => x.valor != null) ? (
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm }} testID="sal-melhor-serie">{d.beneficios.melhor_data.serie.filter((_, i) => i % 4 === 0 || i === d.beneficios.melhor_data!.serie.length - 1).map((x) => (
              <View key={x.mes} style={[s.op, x.mes === d.beneficios.melhor_data?.melhor?.mes && s.opOn]}><Text style={s.opT}>{x.mes}: {x.valor == null ? "—" : brl(x.valor)}</Text></View>
            ))}</ScrollView>
          ) : null}
        </View>
      ) : null}
      </>}
      {pen ? outrosBloco : null}
      <View style={{ gap: spacing.xs }} testID="sal-alertas">{r.alertas.map((a) => <Text key={a} style={s.info}>ⓘ {a}</Text>)}</View>
      <AutoDocsTempo casoId={casoId} origem="media" so={["ctps", "ctc", "dtc", "dts"]} texto="Só os documentos que mudam a média: CNIS (salários mês a mês), carteira e certidões. O que já foi apresentado para o cliente vale aqui também." onAplicado={() => rodar(api<Dados>(url), () => "Documento aplicado: salários e vínculos atualizados.")} />
      <Text style={s.aviso}>Este sistema apura e organiza os salários de contribuição com base nos documentos analisados. Não calcula valor definitivo de benefício, não cria direito e não substitui a apuração oficial do INSS.</Text>
    </View>
  );
}

function Botoes({ onCancel, onOk, busy, ok = "Salvar" }: { onCancel: () => void; onOk: () => void; busy: boolean; ok?: string }) {
  return (
    <View style={{ flexDirection: "row", gap: spacing.sm }}>
      <Pressable onPress={onCancel} style={[s.ac, { flex: 1 }]} testID="sal-f-cancelar"><Text style={s.acT}>Cancelar</Text></Pressable>
      <Pressable onPress={onOk} disabled={busy} style={[s.ac, s.acPrim, { flex: 1 }, busy && { opacity: 0.6 }]} testID="sal-f-salvar"><Text style={[s.acT, { color: colors.onBrandPrimary }]}>{ok}</Text></Pressable>
    </View>
  );
}

function Mini({ t, v, n, id, tom = "" }: { t: string; v: string; n: string; id?: string; tom?: string }) {
  return (
    <View style={[s.mini, tom === "warn" && { borderColor: colors.warning }, tom === "err" && { borderColor: colors.error }]} testID={id}>
      <Text style={s.miniT}>{t}</Text>
      <Text style={[s.miniV, tom === "warn" && { color: colors.warning }, tom === "err" && { color: colors.error }]}>{v}</Text>
      <Text style={s.miniN} numberOfLines={1}>{n}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  rowDica: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", columnGap: spacing.sm },
  banner: { gap: 2, padding: spacing.sm, borderRadius: radius.md, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  bannerPen: { borderLeftColor: colors.warning, backgroundColor: colors.warningContainer },
  totais: { flexDirection: "row", gap: spacing.sm, alignItems: "stretch" },
  totMain: { gap: 2, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  totT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.muted },
  totV: { fontSize: 30, fontWeight: "900", color: colors.brandPrimary, fontVariant: ["tabular-nums"] },
  totGrade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  mini: { flexGrow: 1, flexBasis: 130, gap: 2, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  miniT: { fontSize: 12, fontWeight: "800", color: colors.muted, textTransform: "uppercase" },
  miniV: { fontSize: fontSize.xl, fontWeight: "900", color: colors.onSurface, fontVariant: ["tabular-nums"] },
  miniN: { fontSize: 12, color: colors.muted },
  tabCab: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: spacing.sm },
  ano: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: spacing.sm, minHeight: 44, paddingHorizontal: spacing.sm, backgroundColor: colors.brandTertiary, borderTopWidth: 1, borderColor: colors.border },
  anoT: { fontSize: fontSize.sm, fontWeight: "900", color: colors.brandPrimary },
  anoP: { fontSize: 13, fontWeight: "700", color: colors.onSurface },
  zebra: { backgroundColor: colors.surfaceSecondary },
  linM: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, borderTopWidth: 1, borderColor: colors.border },
  num: { textAlign: "right", fontVariant: ["tabular-nums"] },
  valor: { fontWeight: "800", fontSize: fontSize.base },
  muted: { color: colors.muted },
  chip: { fontSize: 11, fontWeight: "800", paddingHorizontal: 6, paddingVertical: 2, borderRadius: 999, overflow: "hidden" },
  chipTeto: { backgroundColor: colors.warningContainer, color: colors.warning },
  chipMin: { backgroundColor: colors.surfaceSecondary, color: colors.error },
  total: { backgroundColor: colors.surfaceSecondary, borderTopWidth: 2, borderTopColor: colors.brandPrimary },
  wrap: { gap: spacing.md },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lab: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  linhaOp: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  op: { minHeight: 44, justifyContent: "center", flexShrink: 1, maxWidth: "100%", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  opOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  opT: { fontSize: fontSize.sm, color: colors.onSurface, flexShrink: 1 },
  opTOn: { fontWeight: "800", color: colors.brandPrimary },
  marca: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  caixa: { width: 24, height: 24, borderRadius: 6, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  caixaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  caixaT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: 14 },
  lacuna: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.surface },
  area: { gap: spacing.md },
  tab: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, backgroundColor: colors.surface, overflow: "hidden", boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  lin: { flexDirection: "row", alignItems: "center", borderTopWidth: 1, borderColor: colors.border, minHeight: 52 },
  linSel: { backgroundColor: colors.warningContainer, borderLeftWidth: 3, borderLeftColor: colors.brandPrimary },
  cab: { borderTopWidth: 0, backgroundColor: colors.surfaceSecondary },
  cel: { paddingHorizontal: spacing.sm, paddingVertical: spacing.sm, fontSize: fontSize.sm, color: colors.onSurface },
  celCab: { fontWeight: "800" },
  celV: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: spacing.xs, paddingHorizontal: spacing.sm },
  selo: { fontSize: 12, fontWeight: "700", paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: 999, overflow: "hidden" },
  seloDoc: { backgroundColor: colors.brandTertiary, color: colors.brandPrimary },
  seloMan: { backgroundColor: colors.warningContainer, color: colors.warning },
  link: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  acoes: { gap: spacing.sm },
  ac: { minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  acPrim: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  acExc: { backgroundColor: colors.surface, borderColor: colors.error },
  acT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  form: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  info: { padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, fontSize: fontSize.sm, color: colors.onSurface, overflow: "hidden" },
  cards: { flexDirection: "row", gap: spacing.md },
  cardsCol: { flexDirection: "column", alignItems: "stretch" },
  card: { flex: 1, gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  cardT: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  cardV: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  ben: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  benMelhor: { borderColor: colors.success, borderWidth: 2 },
  benV: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  eleOk: { borderColor: colors.success, color: colors.onSurface },
  eleNao: { borderColor: colors.warning, color: colors.onSurface, backgroundColor: colors.warningContainer },
  tag: { alignSelf: "stretch", flexShrink: 0, fontSize: 12, fontWeight: "700", color: colors.onSurface, backgroundColor: colors.surfaceSecondary, padding: spacing.xs, borderRadius: radius.sm, overflow: "hidden" },
  dica: { fontSize: fontSize.sm, color: colors.onSurface, backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" },
  relat: { minHeight: 56, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.success, paddingHorizontal: spacing.lg },
  relatT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSuccess },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  ok: { fontSize: fontSize.sm, fontWeight: "700", color: colors.success },
  aviso: { fontSize: 12, color: colors.muted },
});
