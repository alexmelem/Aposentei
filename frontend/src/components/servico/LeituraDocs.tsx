import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { msgErro } from "@/src/utils/erro";
import { anosMeses } from "@/src/utils/tempo";
import { API_URL, api, getToken } from "@/src/utils/api";
import { ComoObter, COMO_CNIS, COMO_CTPS } from "@/src/components/servico/ComoObter";
import { FichaRemuneracoes } from "@/src/components/office/FichaRemuneracoes";
import { ListaVinculos } from "@/src/components/servico/ListaVinculos";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { Recolhivel } from "./Recolhivel";
import { GuiasManual } from "./GuiasManual";

const SEM_VINCULOS: any[] = [];  // referência fixa: a lista digitada não se perde a cada render
type Base = "melhor" | "cnis" | "ctps";
const BASES: [Base, string, string][] = [["melhor", "Melhor tempo", "o app escolhe, em cada vínculo, o que dá mais tempo"], ["cnis", "Confiar no CNIS", "conta só o que está no INSS"], ["ctps", "Confiar na carteira", "vale a data da carteira quando os dois divergem"]];
const SLOTS = [["cnis", "CNIS com remunerações", "PDF do Meu INSS"], ["ctps", "Carteira de Trabalho", "Fotos das páginas de contrato ou PDF da Carteira Digital"], ["guia_inss", "Guias pagas por conta própria (se tiver)", "Carnê, GPS ou DAS do MEI: o mês que não estiver no CNIS entra sozinho"]];

const ROT: Record<string, string> = { guia_ausente_cnis: "Guia paga fora do CNIS", ausente_cnis: "Falta no CNIS", sem_fim: "Sem data de saída no CNIS", inicio: "Início diferente", fim: "Saída diferente", ausente_ctps: "Só no CNIS" };
const br = (iso?: string | null) => (iso ? iso.split("-").reverse().join("/") : "em aberto");
export type Prefill = { sexo?: string; nascimento?: string; tc: number; tc_ec: number; media_centavos?: number | null };

/** Simulador alimentado pelo CNIS (com remunerações) e pela carteira: lê, mostra divergências e gera o requerimento de acerto. */

export function LeituraDocs({ onLido, testID }: { onLido: (p: Prefill) => void; testID: string }) {
  const [r, setR] = useState<any>(null);
  const [base, setBase] = useState<Base>("melhor");
  const [modo, setModo] = useState<"docs" | "manual">("docs");
  const [docs, setDocs] = useState<Record<string, number>>({});
  const carregarDocs = () => api<any[]>("/documents").then((ds) => { const n: Record<string, number> = {}; for (const d of ds || []) n[d.kind] = (n[d.kind] || 0) + 1; setDocs(n); }).catch(() => {});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const tempoDe = (x: any, b: Base) => (b === "melhor" ? x.tempo.com_carteira : b === "ctps" ? x.tempo.so_carteira || x.tempo.com_carteira : x.tempo.cnis);
  const aplicar = (x: any, b: Base) => {
    const t = tempoDe(x, b);
    onLido({ sexo: x.sexo || undefined, nascimento: x.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: x.tempo.media_centavos });
  };
  const espera = useRef<any>(null);
  useEffect(() => () => clearTimeout(espera.current), []);
  // leitura longa (CNIS grande): a conexão pode cair antes da resposta, mas o servidor termina e guarda.
  // A tela confere a última leitura até ela aparecer, sem o cliente precisar tocar de novo.
  const aguardar = (desde: number, voltas = 0) => {
    clearTimeout(espera.current);
    api<any>("/simulacao/consumidor/ultima").then((u) => {
      const l = u?.leitura;
      if (l?.tempo && l.lido_em && Date.parse(l.lido_em) >= desde - 5000) { setR(l); aplicar(l, base); setErr(""); setBusy(false); return; }
      if (voltas < 60) { espera.current = setTimeout(() => aguardar(desde, voltas + 1), 5000); return; }  // até 5 minutos
      setBusy(false); setErr("A leitura está demorando. Toque em “Analisar de novo” em alguns minutos.");
    }).catch(() => { if (voltas < 60) espera.current = setTimeout(() => aguardar(desde, voltas + 1), 8000); else setBusy(false); });
  };
  const ler = async () => {
    setBusy(true); setErr("");
    const desde = Date.now();
    try { const x = await api<any>("/simulacao/consumidor/documentos", { method: "POST" }); setR(x); aplicar(x, base); setBusy(false); }
    catch (e: any) {
      const m = String(e?.message || "");
      if (m.startsWith("{") || /^HTTP 4\d\d/.test(m) || /^[a-z_]+$/.test(m)) { setErr(msgErro(e, "Não foi possível ler agora.")); setBusy(false); }  // erro de verdade (documento, pagamento)
      else espera.current = setTimeout(() => aguardar(desde), 3000);  // conexão caiu ou demorou: o servidor segue lendo
    }
  };
  // primeiro anexa, depois analisa: só reaproveita a última leitura; a nova leitura sai quando o cliente pedir
  const auto = useRef(false);
  useEffect(() => {
    if (auto.current) return;
    auto.current = true;
    carregarDocs();
    api<any>("/simulacao/consumidor/ultima").then((u) => {
      if (u?.leitura?.tempo) { setR(u.leitura); if (u.leitura.manual) setModo("manual"); if (!u.entrada) aplicar(u.leitura, "melhor"); }
    }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const guiaSalva = (x: any) => {  // contribuições por guia lançadas à mão: novo tempo, vínculos e médias
    const t = { tc: x.tc, tc_ec: x.tc_ec };
    const nr = { ...(r || {}), vinculos: x.vinculos, remuneracoes: x.remuneracoes, tempo: { ...(r?.tempo || {}), cnis: t, com_carteira: t, so_na_carteira_meses: 0, ...(x.media_centavos ? { media_centavos: x.media_centavos, media_80_centavos: x.media_80_centavos } : {}) } };
    setR(nr); onLido({ sexo: nr.sexo || undefined, nascimento: nr.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: nr.tempo.media_centavos });
  };
  const requerimento = async () => Linking.openURL(`${API_URL}/api/simulacao/consumidor/requerimento?token=${encodeURIComponent((await getToken()) || "")}`);
  // o requerimento ao INSS só pede o que melhora o resultado (a carteira dá mais tempo, ou a guia falta no CNIS)
  const pedir = r?.divergencias?.filter((d: any) => d.tipo === "guia_ausente_cnis" || (d.tipo !== "ausente_ctps" && d.melhor !== "cnis")) || [];
  return (
    <View style={s.box} testID={testID}>
      <Text style={s.t}>1. Como informar o seu tempo?</Text>
      <View style={s.row} accessibilityRole="radiogroup">
        {([["docs", "Anexar documentos", "O app lê e preenche sozinho · 1 crédito de IA"], ["manual", "Preencher os vínculos", "Você digita cada trabalho · sem custo"]] as const).map(([m, t, d]) => (
          <Pressable key={m} testID={`${testID}-modo-${m}`} onPress={() => setModo(m)} style={[s.item, { flex: 1 }, modo === m && { borderColor: colors.brandPrimary, borderWidth: 2 }]} accessibilityRole="radio" accessibilityState={{ selected: modo === m }}>
            <Text style={s.b}>{modo === m ? "● " : "○ "}{t}</Text>
            <Text style={s.small}>{d}</Text>
          </Pressable>
        ))}
      </View>
      {modo === "manual" ? (
        <>
          <ListaVinculos inicial={r?.vinculos || SEM_VINCULOS} onTempo={(t) => { setR({ ...(r || {}), manual: true, tempo: { ...(r?.tempo || {}), cnis: t, com_carteira: t } }); onLido({ sexo: r?.sexo || undefined, nascimento: r?.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: r?.tempo?.media_centavos }); }} testID={`${testID}-manual`} />
          {r?.tempo ? (
            <View style={{ gap: 4 }} testID={`${testID}-manual-remuneracoes`}>
              <Text style={s.t}>Remunerações mês a mês (opcional)</Text>
              <Text style={s.small}>{r.remuneracoes?.length ? `${r.remuneracoes.length} ${r.remuneracoes.length === 1 ? "mês informado" : "meses informados"}.` : "Nenhuma remuneração informada."} Digite o salário de cada mês para o app calcular a sua média (todos os salários desde 07/1994 e os 80% maiores). Sem elas, a simulação usa a média que você escrever.</Text>
              {r.tempo.media_centavos ? <Text style={s.p} testID={`${testID}-manual-media`}>Média: <Text style={s.b}>{(r.tempo.media_centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}</Text>{r.tempo.corrigido_ate ? ` (corrigida pelo INPC até ${r.tempo.corrigido_ate})` : ""}</Text> : null}
              <FichaRemuneracoes vid="cliente-manual" url="/simulacao/consumidor/remuneracoes" metodo="POST" rotulo="Incluir ou corrigir remunerações mês a mês"
                onSalvo={(x) => { const t = r.tempo.cnis || r.tempo.com_carteira; setR({ ...r, remuneracoes: x.remuneracoes, tempo: { ...r.tempo, media_centavos: x.media_centavos, media_80_centavos: x.media_80_centavos } });
                  if (t) onLido({ sexo: r.sexo || undefined, nascimento: r.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: x.media_centavos }); }} />
            </View>
          ) : <Text style={s.small}>Depois de usar os vínculos, você também pode incluir as remunerações e as guias (GPS) mês a mês, se quiser.</Text>}
          {r?.tempo ? <GuiasManual onSalvo={guiaSalva} testID={`${testID}-guias-manual`} /> : null}
        </>
      ) : (<>
      <Text style={s.t}>Anexe o CNIS e a carteira</Text>
      <Text style={s.small}>Anexe cada documento no seu espaço. Depois toque em analisar: o app lê tudo junto e aponta as divergências entre o CNIS e a carteira.</Text>
      <ComoObter titulo="Como conseguir o CNIS e a carteira" itens={[COMO_CNIS, COMO_CTPS]} testID={`${testID}-como`} />
      {SLOTS.map(([k, t, d]) => (
        <View key={k} style={s.guia} testID={`${testID}-slot-${k}`}>
          <Text style={s.b}>{docs[k] ? "✓ " : ""}{t}</Text>
          <Text style={s.small}>{docs[k] ? `${docs[k]} arquivo(s) anexado(s)` : d}</Text>
          <EnviarDoc kind={k} onSent={carregarDocs} testID={`${testID}-enviar-${k}`} />
        </View>
      ))}
      <Pressable testID={`${testID}-ler`} onPress={ler} disabled={busy || (!docs.cnis && !r)} style={[s.btn, (busy || (!docs.cnis && !r)) && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{!docs.cnis && !r ? "Anexe o CNIS para analisar" : r ? "Analisar de novo" : "Analisar todos os documentos"}</Text>}
      </Pressable>
      {busy ? <Text style={s.small}>Lendo os documentos. Pode levar até um minuto.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          <Text style={s.p}>Pelo CNIS: <Text style={s.b}>{anosMeses(r.tempo.cnis.tc)}</Text> de contribuição.{r.tempo.media_centavos ? ` Média dos salários desde 07/1994: ${(r.tempo.media_centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} ${r.tempo.corrigido_ate ? `(corrigida mês a mês pelo INPC até ${r.tempo.corrigido_ate})` : "(sem correção monetária)"}${r.tempo.limitados_ao_teto ? `, com ${r.tempo.limitados_ao_teto} salário(s) limitado(s) ao teto do INSS da época` : ""}.` : ""}</Text>
          {r.guias?.lidas ? <Text style={[s.small, { color: colors.success }]} testID={`${testID}-guias-res`}>{r.guias.lidas} guia(s) lida(s): {r.guias.fora_do_cnis.length ? `${r.guias.fora_do_cnis.length} mês(es) fora do CNIS incluído(s) automaticamente` : "todas já constam no CNIS"}.{r.guias.sem_pagamento ? ` ${r.guias.sem_pagamento} guia(s) sem comprovante de pagamento não foram contadas.` : ""}</Text> : null}
          {r.guias?.duplicadas?.length ? (
            <View style={s.item} testID={`${testID}-guias-dup`}>
              <Text style={[s.tag, { color: colors.error }]}>Guia paga em dobro</Text>
              {r.guias.duplicadas.map((d: any) => <Text key={d.competencia} style={s.small}>{d.competencia}: paga {d.vezes} vezes{d.a_devolver ? ` · ${d.a_devolver.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })} pagos a mais` : ""}</Text>)}
              <Text style={s.small}>Você pode pedir a devolução do que pagou a mais. A restituição de contribuição é pedida à Receita Federal, no e-CAC (PER/DCOMP Web), com as duas guias e os comprovantes. Dúvidas: Receita Federal 146 (restituição) ou INSS 135.</Text>
            </View>
          ) : null}
          {!r.tem_ctps ? <Text style={[s.small, { color: colors.warning }]}>A carteira não foi enviada: não deu para conferir se falta algum vínculo no CNIS.</Text> : null}
          {r.tem_ctps ? (
            <View style={{ gap: spacing.xs }} testID={`${testID}-base`}>
              <Text style={s.b}>Qual tempo usar na simulação?</Text>
              {BASES.map(([b, t, d]) => {
                const tt = tempoDe(r, b);
                return (
                  <Pressable key={b} testID={`${testID}-base-${b}`} onPress={() => { setBase(b); aplicar(r, b); }} style={[s.item, base === b && { borderColor: colors.brandPrimary, borderWidth: 2 }]} accessibilityRole="radio" accessibilityState={{ selected: base === b }}>
                    <Text style={s.b}>{base === b ? "● " : "○ "}{t}{b === "melhor" ? " (recomendado)" : ""}: {anosMeses(tt.tc)}</Text>
                    <Text style={s.small}>{d}</Text>
                  </Pressable>
                );
              })}
            </View>
          ) : null}
          {r.avisos_fim?.length ? (
            <Recolhivel titulo={`Vínculo sem data de saída no CNIS (${r.avisos_fim.length})`} resumo="O app usou o dia 1º do mês da última remuneração" cor={colors.warning} testID={`${testID}-avisos-fim`}>
              {r.avisos_fim.map((a: any, i: number) => (
                <Text key={i} style={s.small}><Text style={s.b}>{a.empregador}</Text>: {a.texto}</Text>
              ))}
            </Recolhivel>
          ) : null}
          {r.tempo?.pendencia?.meses ? (
            <Recolhivel titulo={`Meses com pendência tirados do tempo (${r.tempo.pendencia.meses})`} cor={colors.warning} testID={`${testID}-tempo-pendencia`}
              resumo={`Tempo no CNIS: ${anosMeses(r.tempo.pendencia.tc_antes)} → ${anosMeses(r.tempo.pendencia.tc_depois)}`}>
              <Text style={s.small}>Contribuições abaixo do mínimo ou bloqueadas no CNIS não contam enquanto não forem acertadas (complementar, agrupar ou provar). Sem elas o tempo cai {r.tempo.pendencia.meses < 12 ? `${r.tempo.pendencia.meses} mês(es)` : anosMeses(r.tempo.pendencia.tc_antes - r.tempo.pendencia.tc_depois)}{r.tempo.pendencia.tc_ec_antes !== r.tempo.pendencia.tc_ec_depois ? `; em 13/11/2019: ${anosMeses(r.tempo.pendencia.tc_ec_antes)} → ${anosMeses(r.tempo.pendencia.tc_ec_depois)}` : ""}.</Text>
              <Text style={s.small}>Competências: {r.tempo.pendencia.competencias.join(", ")}</Text>
            </Recolhivel>
          ) : null}
          {r.abaixo_minimo?.itens?.length ? (
            <Recolhivel titulo={`Contribuições abaixo do mínimo (${r.abaixo_minimo.meses_abaixo})`} cor={colors.warning} testID={`${testID}-abaixo-minimo`}
              resumo={r.abaixo_minimo.meses_agrupando ? `Agrupando, recupera ${r.abaixo_minimo.meses_agrupando} mês(es) sem pagar` : "Complementar faz esses meses contarem"}>
              {r.abaixo_minimo.grupos.map((g: any, i: number) => <Text key={`g${i}`} style={s.small}>• <Text style={s.b}>Agrupar em {g.ano}</Text>: {g.competencias.join(", ")} somam R$ {g.soma.toFixed(2).replace(".", ",")} e formam {g.meses_formados} mês(es) completo(s){g.falta_para_mais_um > 0 ? `; faltam R$ ${g.falta_para_mais_um.toFixed(2).replace(".", ",")} de salário para mais 1 mês` : ""}.</Text>)}
              {r.abaixo_minimo.itens.map((x: any, i: number) => <Text key={i} style={s.small}>• {x.competencia}: R$ {x.valor.toFixed(2).replace(".", ",")} (mínimo R$ {x.minimo.toFixed(2).replace(".", ",")}). Complementar custa ~R$ {x.custo_empregado.toFixed(2).replace(".", ",")} (empregado) ou ~R$ {x.custo_individual.toFixed(2).replace(".", ",")} (individual).</Text>)}
              <Text style={s.small}>{r.abaixo_minimo.base_legal}. O ajuste é feito no Meu INSS (Ajustes de contribuição).</Text>
              <Pressable testID={`${testID}-guia-complementacao`} accessibilityRole="button" style={s.btnGuia}
                onPress={async () => baixarPdf(`${API_URL}/api/simulacao/consumidor/complementacao/pdf?token=${encodeURIComponent((await getToken()) || "")}`, "Guia de complementação")}>
                <Text style={s.btnGuiaT}>Gerar a guia de complementação (PDF)</Text>
              </Pressable>
            </Recolhivel>
          ) : null}
          {r.tempo?.ctc ? (
            <Recolhivel titulo="CTC do regime próprio somada" resumo={`+${anosMeses(r.tempo.ctc.meses_somados)} no tempo (a certidão traz ${anosMeses(r.tempo.ctc.meses_certidao)})`} cor={colors.success} testID={`${testID}-ctc-somada`}>
              <Text style={s.small}>Só entra o tempo que não coincide com o INSS (Lei 8.213/1991, art. 96, II).</Text>
              {r.tempo.ctc.periodos.map((p: any, i: number) => <Text key={i} style={s.small}>• {p.empregador}: {p.inicio.split("-").reverse().join("/")} a {p.fim.split("-").reverse().join("/")}</Text>)}
            </Recolhivel>
          ) : null}
          {r.fora_do_inss?.length ? (
            <Recolhivel titulo={`Fora do INSS (${r.fora_do_inss.length})`} resumo="Regime próprio: não entra no tempo nem na média" cor={colors.warning} testID={`${testID}-fora-inss`}>
              {r.fora_do_inss.map((a: any, i: number) => (
                <View key={i} style={{ gap: 4 }}>
                  <Text style={s.small}><Text style={s.b}>{a.vinculo}</Text>: {a.motivo}{a.aproveitaveis != null ? ` A CTC pode somar ${anosMeses(a.aproveitaveis)} (de ${anosMeses(a.meses)}, sem os meses que coincidem com o INSS).` : ""}</Text>
                  {a.efeito_ctc ? <Text style={[s.small, { color: colors.warning, fontWeight: "700" }]} testID={`${testID}-efeito-ctc-${i}`}>{a.efeito_ctc}</Text> : null}
                </View>
              ))}
              <Text style={s.small}>Servidor: envie a ficha financeira do órgão (ou os contracheques) para a comparação usar o seu salário real:</Text>
              <EnviarDoc kind="ficha_financeira" onSent={() => ler()} testID={`${testID}-enviar-ficha`} />
              <Text style={s.small}>Já tem a CTC? Envie aqui e o tempo dela entra na hora:</Text>
              <EnviarDoc kind="ctc" onSent={() => ler()} testID={`${testID}-enviar-ctc`} />
            </Recolhivel>
          ) : null}
          {r.pendencias_cnis?.length ? (
            <Recolhivel titulo={`Siglas do CNIS que pedem atenção (${r.pendencias_cnis.length})`} resumo="Pendências que o INSS pode exigir prova ou acerto" cor={colors.warning} testID={`${testID}-pendencias-cnis`}>
              {r.pendencias_cnis.map((a: any, i: number) => <Text key={i} style={s.small}><Text style={s.b}>{a.sigla}</Text> · {a.vinculo}: {a.texto}</Text>)}
            </Recolhivel>
          ) : null}

          {r.divergencias?.length ? <Recolhivel titulo={`Divergências encontradas (${r.divergencias.length})`} resumo="Diferenças entre o CNIS, a carteira e as guias" testID={`${testID}-divergencias`}>
          {(r.divergencias || []).map((d: any, i: number) => (
            <View key={i} style={s.item} testID={`${testID}-div-${i}`}>
              <Text style={s.tag}>{ROT[d.tipo]}</Text>
              <Text style={s.b}>{d.empregador}</Text>
              {d.tipo !== "guia_ausente_cnis" ? <Text style={s.small}>CNIS: {d.cnis ? `${br(d.cnis.inicio)} a ${br(d.cnis.fim)}` : "não consta"} · Carteira: {d.ctps ? `${br(d.ctps.inicio)} a ${br(d.ctps.fim)}` : "não consta"}</Text> : null}
              <Text style={s.small}>{d.problema}</Text>
              {d.melhor && d.tipo !== "guia_ausente_cnis" ? <Text style={[s.small, { color: colors.success, fontWeight: "700" }]}>No melhor tempo vale {d.melhor === "ctps" ? "a carteira" : "o CNIS"} ({d.melhor === "ctps" ? d.meses_ctps : d.meses_cnis} meses).</Text> : null}
            </View>
          ))}
          </Recolhivel> : null}
          <View style={{ gap: 4 }} testID={`${testID}-remuneracoes`}>
            <Text style={s.small}>{r.remuneracoes?.length ? `${r.remuneracoes.length} ${r.remuneracoes.length === 1 ? "mês de remuneração lido" : "meses de remuneração lidos"}${r.remuneracoes.some((x: any) => x.manual) ? " (com ajustes seus)" : ""}.` : "Nenhuma remuneração lida."} Se algum valor estiver errado ou faltar um mês, você pode corrigir — só se quiser.</Text>
            <FichaRemuneracoes vid="cliente" url="/simulacao/consumidor/remuneracoes" metodo="POST" rotulo="Corrigir ou incluir remunerações mês a mês"
              onSalvo={(x) => { const nr = { ...r, remuneracoes: x.remuneracoes, tempo: { ...r.tempo, media_centavos: x.media_centavos, media_80_centavos: x.media_80_centavos } }; setR(nr); aplicar(nr, base); }} />
          </View>
          <GuiasManual onSalvo={guiaSalva} testID={`${testID}-guias-docs`} />
          {r.vinculos?.length ? <ListaVinculos inicial={r.vinculos} onTempo={(t) => { setR({ ...r, tempo: { ...r.tempo, cnis: t, com_carteira: t, so_na_carteira_meses: 0 } }); onLido({ sexo: r.sexo || undefined, nascimento: r.nascimento || undefined, tc: t.tc, tc_ec: t.tc_ec, media_centavos: r.tempo.media_centavos }); }} testID={`${testID}-vinculos`} /> : null}
          {pedir.length ? (
            <Pressable testID={`${testID}-requerimento`} onPress={requerimento} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar o requerimento de acerto dos vínculos (PDF)</Text></Pressable>
          ) : r.tem_ctps ? <Text style={[s.small, { color: colors.success }]}>O CNIS confere com a carteira.</Text> : null}
        </View>
      ) : null}
      </>)}
      <Text style={s.t}>2. Confira os dados e simule</Text>
    </View>
  );
}

const s = StyleSheet.create({
  btnGuia: { minHeight: 48, borderRadius: 12, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: 12, marginTop: 6 },
  btnGuiaT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: 15 },
  box: { gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  b: { fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
  guia: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.xs },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  tag: { fontSize: 13, fontWeight: "800", color: colors.warning },
});
