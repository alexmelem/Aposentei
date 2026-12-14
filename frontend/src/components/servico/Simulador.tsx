import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { LeituraDocs, Prefill } from "@/src/components/servico/LeituraDocs";
import { AjudaEscolha, DicaCampo } from "@/src/components/servico/AjudaEscolha";
import { EmitirRelatorio } from "@/src/components/servico/EmitirRelatorio";
import { EscolherEnte } from "./EscolherEnte";
import { Recolhivel } from "./Recolhivel";
import { RelatorioTopo } from "./RelatorioTopo";

const DICA_EX: Record<string, string> = {
  esp: "Some só os períodos com risco à saúde (ruído, calor, químicos, hospital, eletricidade), comprovados por PPP ou pela função anotada na carteira até 28/04/1995.",
  mag: "Some só o tempo como professor(a) de educação infantil, fundamental ou médio, em sala de aula ou direção/coordenação na escola. Faculdade não conta.",
  pcd: "Some só o tempo trabalhado depois que a deficiência começou (data do laudo).",
  sp: "Some o tempo como servidor efetivo (concursado) em qualquer órgão público: União, estado ou município. Está na certidão de tempo de contribuição (CTC).",
  cargo: "Tempo no cargo em que vai se aposentar (precisa de pelo menos 5 anos). Está no histórico funcional do órgão.",
  rur: "Tempo na roça, pesca ou extrativismo com a família, sem empregados. Comprova com autodeclaração e documentos do período (bloco de produtor, ITR, sindicato).",
};

const brl = (c: number) => (c / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const dt = (iso: string) => { const [a, m] = iso.split("-"); return `${MESES[+m - 1]}/${a}`; };  // mês e ano: a projeção é mensal
const num = (v: string) => v.replace(/\D/g, "").slice(0, 2);
const CATS = [["geral", "Comum"], ["especial", "Especial"], ["professor", "Professor"], ["pcd", "Com deficiência"], ["rural", "Rural"], ["servidor", "Servidor público"]] as const;
// tempo específico de cada categoria (anos), enviado em meses
const EXTRA: Record<string, [string, string][]> = {
  especial: [["esp", "Anos de atividade especial"]], professor: [["mag", "Anos de magistério"]], pcd: [["pcd", "Anos contribuindo com a deficiência"]],
  rural: [["rur", "Anos de atividade rural"]], servidor: [["sp", "Anos de serviço público"], ["cargo", "Anos no cargo atual"]],
};

/** Simulação de aposentadoria (EC 103/2019): quando cada regra é cumprida e o percentual da média. Serve ao consumidor e ao escritório. */
export function Simulador({ url, headers, caseId, ultima, documentos, testID, prefill }: { url: string; headers?: Record<string, string>; caseId?: string; ultima?: string; documentos?: boolean; testID: string; prefill?: Prefill | null }) {
  const [f, setF] = useState({ sexo: "F", nascimento: "", tc_anos: "", tc_meses: "", tc_ec_anos: "", tc_ec_meses: "", media: "", continua: true });
  const [cat, setCat] = useState<string>("geral");
  const [ex, setEx] = useState<Record<string, string>>({ grau_especial: "25", grau_deficiencia: "leve" });
  const lido = (p: Prefill) => setF((o) => ({ ...o, sexo: p.sexo || o.sexo, nascimento: p.nascimento ? p.nascimento.split("-").reverse().join("/") : o.nascimento,
    tc_anos: String(Math.floor(p.tc / 12)), tc_meses: String(p.tc % 12), tc_ec_anos: String(Math.floor(p.tc_ec / 12)), tc_ec_meses: String(p.tc_ec % 12),
    media: p.media_centavos ? (p.media_centavos / 100).toFixed(2).replace(".", ",") : o.media }));
  const [r, setR] = useState<any>(null);
  const [entrada, setEntrada] = useState<any>(null);
  const [ente, setEnte] = useState<{ tipo: "uniao" | "estado" | "municipio"; nome: string; reforma: "sim" | "nao" | "nao_sei" }>({ tipo: "uniao", nome: "", reforma: "nao_sei" });  // o que foi simulado: vai junto para o relatório visual (regras e requisitos)
  useEffect(() => { if (prefill) lido(prefill); }, [prefill]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => {
    if (!ultima) return;
    api<any>(ultima).then((u) => {
      if (!u?.entrada) return;
      const e = u.entrada;
      setF({ sexo: e.sexo, nascimento: e.nascimento.split("-").reverse().join("/"), tc_anos: String(e.tc_anos), tc_meses: String(e.tc_meses || ""), tc_ec_anos: String(e.tc_ec_anos),
        tc_ec_meses: String(e.tc_ec_meses || ""), media: e.media_centavos ? (e.media_centavos / 100).toFixed(2).replace(".", ",") : "", continua: e.continua });
      if (e.categoria) setCat(e.categoria);
      setEx({ grau_especial: String(e.grau_especial || 25), grau_deficiencia: e.grau_deficiencia || "leve",
        ...Object.fromEntries(Object.values(EXTRA).flat().map(([k]) => [k, e[`${k}_meses`] ? String(+(e[`${k}_meses`] / 12).toFixed(1)).replace(".", ",") : ""])) });
      setR(u.resultado);
    }).catch(() => {});
  }, [ultima]);
  const simular = async () => {
    setErr("");
    const [d, m, a] = f.nascimento.split("/");
    if (!(d && m && a?.length === 4)) { setErr("Digite a data de nascimento como dd/mm/aaaa."); return; }
    if (!f.tc_anos || !f.tc_ec_anos) { setErr("Informe o tempo de contribuição de hoje e o de 13/11/2019."); return; }
    const vazio = (EXTRA[cat] || []).find(([k]) => !parseFloat((ex[k] || "").replace(",", ".")));
    if (vazio) { setErr(`Informe: ${vazio[1].toLowerCase()}.`); return; }
    setBusy(true);
    try {
      const media = parseFloat(/^\d+\.\d{1,2}$/.test(f.media) ? f.media : f.media.replace(/\./g, "").replace(",", "."));  // "2506.17" (teclado com ponto) é decimal
      const corpo = { ente_tipo: ente.tipo, ente_nome: ente.nome || null, ente_reforma: ente.tipo === "uniao" ? "sim" : ente.reforma, sexo: f.sexo, nascimento: `${a}-${m.padStart(2, "0")}-${d.padStart(2, "0")}`, tc_anos: +f.tc_anos, tc_meses: +(f.tc_meses || 0),
        tc_ec_anos: +f.tc_ec_anos, tc_ec_meses: +(f.tc_ec_meses || 0), continua: f.continua, media_centavos: media > 0 ? Math.round(media * 100) : null, case_id: caseId || null,
        categoria: cat, grau_especial: +ex.grau_especial, grau_deficiencia: ex.grau_deficiencia,
        ...Object.fromEntries((EXTRA[cat] || []).map(([k]) => [`${k}_meses`, Math.round(parseFloat((ex[k] || "0").replace(",", ".")) * 12) || 0])) };
      setEntrada(corpo);
      setR(await api<any>(url, { method: "POST", headers, body: JSON.stringify(corpo) }));
    } catch (e: any) { setErr(msgErro(e, "Não foi possível simular agora.")); }
    finally { setBusy(false); }
  };
  const In = (k: keyof typeof f, rot: string, ph: string, w = 1) => (
    <View style={{ flex: w, gap: 4 }}>
      <Text style={s.lbl}>{rot}</Text>
      <TextInput testID={`${testID}-${k}`} value={String(f[k])} placeholder={ph} placeholderTextColor={colors.muted} keyboardType={k === "nascimento" ? "numbers-and-punctuation" : k === "media" ? "decimal-pad" : "number-pad"} style={s.input}
        onChangeText={(v) => setF({ ...f, [k]: k === "nascimento" ? v.replace(/[^\d/]/g, "").slice(0, 10) : k === "media" ? v.replace(/[^\d,.]/g, "") : num(v) })} />
    </View>
  );
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Simulação da aposentadoria</Text>
      <Text style={s.small}>Quando você cumpre cada regra e quanto recebe.</Text>
      {documentos ? <LeituraDocs onLido={lido} testID={`${testID}-docs`} /> : null}
      <Text style={s.sec}>Tipo de aposentadoria</Text>
      <AjudaEscolha id="categoria_simulador" opcoes={CATS.map(([v, r]) => ({ v, r }))} testID={`${testID}-cat`} valor={cat} onEscolher={setCat} />
      <View style={s.wrap}>
        {CATS.map(([k, t]) => (
          <Pressable key={k} testID={`${testID}-cat-${k}`} onPress={() => setCat(k)} style={[s.chipS, cat === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: cat === k }}>
            <Text style={[s.chipT, cat === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      {cat === "especial" ? <Opc ajuda="grau_especial" testID={`${testID}-grau-esp`} rot="A atividade especial dá direito com" val={ex.grau_especial} ops={[["15", "15 anos"], ["20", "20 anos"], ["25", "25 anos"]]} on={(v) => setEx({ ...ex, grau_especial: v })} /> : null}
      {cat === "pcd" ? <Opc ajuda="grau_deficiencia" testID={`${testID}-grau-pcd`} rot="Grau da deficiência" val={ex.grau_deficiencia} ops={[["leve", "Leve"], ["moderada", "Moderada"], ["grave", "Grave"]]} on={(v) => setEx({ ...ex, grau_deficiencia: v })} /> : null}
      {(EXTRA[cat] || []).map(([k, rot]) => (
        <View key={k} style={{ gap: 4 }}>
          <Text style={s.lbl}>{rot}</Text>
          {DICA_EX[k] ? <DicaCampo texto={DICA_EX[k]} testID={`${testID}-ex-${k}`} /> : null}
          <TextInput testID={`${testID}-ex-${k}`} value={ex[k] || ""} onChangeText={(v) => setEx({ ...ex, [k]: v.replace(/[^\d,]/g, "").slice(0, 5) })} placeholder="ex.: 12" placeholderTextColor={colors.muted} keyboardType="decimal-pad" style={s.input} />
        </View>
      ))}
      <View style={s.row}>
        {(["F", "M"] as const).map((x) => (
          <Pressable key={x} testID={`${testID}-sexo-${x}`} onPress={() => setF({ ...f, sexo: x })} style={[s.chip, f.sexo === x && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: f.sexo === x }}>
            <Text style={[s.chipT, f.sexo === x && { color: colors.onBrandPrimary }]}>{x === "F" ? "Mulher" : "Homem"}</Text>
          </Pressable>
        ))}
      </View>
      {In("nascimento", "Data de nascimento", "dd/mm/aaaa")}
      <Text style={s.sec}>Tempo de contribuição hoje</Text>
      <View style={s.row}>{In("tc_anos", "Anos", "ex.: 28")}{In("tc_meses", "Meses", "ex.: 4")}</View>
      <Text style={s.sec}>Tempo em 13/11/2019 (dia da Reforma)</Text>
      <DicaCampo testID={`${testID}-tc-ec`} texto="Some no CNIS os períodos de contribuição até 13/11/2019 (data da Reforma da Previdência). Esse número define os pedágios e o direito adquirido às regras antigas. Envie o CNIS para o app calcular." />
      <View style={s.row}>{In("tc_ec_anos", "Anos", "ex.: 21")}{In("tc_ec_meses", "Meses", "ex.: 0")}</View>
      <DicaCampo testID={`${testID}-media`} texto="Média de todos os salários de contribuição desde 07/1994, corrigidos pela inflação (INPC). Aparece no CNIS; enviando o extrato, o app calcula." />
      {In("media", "Média dos seus salários (opcional, R$)", "ex.: 3.000,00")}
      <View style={s.row}>
        <Text style={[s.small, { flex: 1 }]}>Vou continuar contribuindo todo mês</Text>
        <Switch testID={`${testID}-continua`} value={f.continua} onValueChange={(v) => setF({ ...f, continua: v })} trackColor={{ true: colors.brandPrimary }} style={{ transform: [{ scale: 1.2 }] }} />
      </View>
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      <Pressable testID={`${testID}-simular`} onPress={simular} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{r ? "Simular de novo" : "Simular"}</Text>}
      </Pressable>
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          <RelatorioTopo testID={testID} titulo="Simulação da aposentadoria" subtitulo="Quando e como você cumpre cada regra da aposentadoria, com a melhor em destaque."
            pendencias={r.regras.filter((x: any) => !x.cumpre_em).length}
            resumo={[{ rotulo: "Primeira regra", valor: r.primeira ? r.primeira.nome : "Nenhuma em 45 anos", nota: r.primeira ? (r.primeira.ja_cumpre ? "já cumpre hoje" : `em ${dt(r.primeira.cumpre_em)}`) : undefined },
                     { rotulo: "Regras que você cumpre", valor: `${r.regras.filter((x: any) => x.cumpre_em).length} de ${r.regras.length}` },
                     ...(r.tempo_vinculos ? [{ rotulo: "Tempo de contribuição", valor: `${r.tempo_vinculos.anos} anos e ${r.tempo_vinculos.meses} meses`, nota: "pelos vínculos lidos" }]
                       : f.tc_anos || f.tc_meses ? [{ rotulo: "Tempo de contribuição", valor: `${f.tc_anos || 0} anos e ${f.tc_meses || 0} meses` }] : [])]} />
          {r.tempo_vinculos ? <Text style={s.small} testID={`${testID}-tempo-vinculos`}>{r.tempo_vinculos.texto}</Text> : null}
          {(() => {
            const top = r.regras.filter((x: any) => x.cumpre_em).slice(0, 3);
            const resto = r.regras.filter((x: any) => !top.includes(x));
            return (<>
              {top.map((x: any) => <RegraLinha key={x.regra} x={x} destaque={x === top[0]} testID={testID} />)}
              {resto.length ? <Recolhivel titulo={`Demais regras analisadas (${resto.length})`} testID={`${testID}-demais`}>{resto.map((x: any) => <RegraLinha key={x.regra} x={x} testID={testID} />)}</Recolhivel> : null}
            </>);
          })()}
          <Text style={s.small} testID={`${testID}-completo`}>Requisitos, fundamentos e observações de cada regra estão no relatório.</Text>
          {r.comparar_regimes?.colunas?.length ? (
            <Recolhivel titulo="Comparar regimes: INSS x servidor" resumo={`Melhor hoje: ${r.comparar_regimes.melhor}`} cor={colors.success} testID={`${testID}-comparar-regimes`}>
              {r.comparar_regimes.colunas.map((c: any, i: number) => (
                <View key={i} style={[s.cmp, c.regime === r.comparar_regimes.melhor && { borderColor: colors.success, borderWidth: 2 }]} testID={`${testID}-regime-${i}`}>
                  <Text style={{ fontWeight: "800", color: colors.onSurface }}>{c.regime}{c.regime === r.comparar_regimes.melhor ? "  ★ melhor" : ""}</Text>
                  <Text style={s.small}>{c.ja_cumpre ? "Já cumpre hoje" : c.primeira_data ? `Primeira: ${c.primeira_regra} em ${dt(c.primeira_data)}` : "Nenhuma regra nos próximos anos"}</Text>
                  {c.melhor_regra ? <Text style={s.small}>Melhor: {c.melhor_regra}{c.valor ? ` · ${brl(c.valor)}` : ""}</Text> : null}
                </View>
              ))}
              {r.comparar_regimes.avisos.map((a: string, i: number) => <Text key={`a${i}`} style={s.small}>• {a}</Text>)}
              <Text style={[s.small, { fontWeight: "800", marginTop: 6 }]}>De quem é o regime próprio?</Text>
              <View style={s.ente}>{([["uniao", "União"], ["estado", "Estado"], ["municipio", "Município"]] as const).map(([k, t]) => (
                <Pressable key={k} onPress={() => setEnte({ ...ente, tipo: k })} style={[s.opc, ente.tipo === k && s.opcOn]} testID={`${testID}-ente-${k}`} accessibilityRole="button">
                  <Text style={[s.opcT, ente.tipo === k && { color: colors.onBrandPrimary }]}>{t}</Text></Pressable>))}</View>
              {ente.tipo !== "uniao" ? (<>
                <EscolherEnte tipo={ente.tipo as "estado" | "municipio"} valor={ente.nome} onEscolher={(nome) => setEnte({ ...ente, nome })} testID={`${testID}-ente`} />
                {r.comparar_regimes.ente_cadastrado ? <Text style={s.small} testID={`${testID}-ente-cadastrado`}>Regras deste ente cadastradas pela equipe: {r.comparar_regimes.ente_cadastrado.reforma === "sim" ? "adotou a reforma" : "regras antigas"}{r.comparar_regimes.ente_cadastrado.lei ? ` (${r.comparar_regimes.ente_cadastrado.lei})` : ""}.</Text> : (<>
                <Text style={s.small}>Esse ente já adotou a reforma da Previdência (regras iguais às da União)?</Text>
                <View style={s.ente}>{([["sim", "Sim"], ["nao", "Não"], ["nao_sei", "Não sei"]] as const).map(([k, t]) => (
                  <Pressable key={k} onPress={() => setEnte({ ...ente, reforma: k })} style={[s.opc, ente.reforma === k && s.opcOn]} testID={`${testID}-reforma-${k}`} accessibilityRole="button">
                    <Text style={[s.opcT, ente.reforma === k && { color: colors.onBrandPrimary }]}>{t}</Text></Pressable>))}</View>
                </>)}
              </>) : null}
              <Pressable testID={`${testID}-ente-comparar`} onPress={simular} style={[s.opc, { marginTop: 6, minHeight: 48 }]} accessibilityRole="button"><Text style={s.opcT}>Comparar de novo</Text></Pressable>
            </Recolhivel>
          ) : null}
          {r.ctc?.regras?.length ? (
            <Recolhivel titulo="Regime próprio: o que a CTC completaria" resumo={`Pode somar até ${Math.floor(r.ctc.meses / 12)}a ${r.ctc.meses % 12}m sem concomitância`} cor={colors.warning} testID={`${testID}-ctc`}>
              <Text style={s.small}>Há vínculo de servidor (regime próprio) no CNIS. Peça a Certidão de Tempo de Contribuição (CTC) ao órgão: só o tempo que não coincide com o INSS pode ser somado.</Text>
              {r.ctc.alerta_reduz ? <Text style={[s.small, { color: colors.error, fontWeight: "800" }]} testID={`${testID}-ctc-reduz`}>{r.ctc.alerta_reduz}</Text> : null}
              {(r.ctc.vinculos || []).filter((v: any) => v.efeito_ctc).map((v: any, i: number) => <Text key={`e${i}`} style={[s.small, { color: colors.warning, fontWeight: "700" }]}>{v.vinculo}: {v.efeito_ctc}</Text>)}
              {r.ctc.regras.map((x: any, i: number) => (
                <Text key={i} style={s.small}>• <Text style={{ fontWeight: "800" }}>{x.regra}</Text>: {x.ja_com_ctc ? "com a CTC já cumpre hoje" : x.meses_necessarios ? `faltam ${Math.floor(x.meses_necessarios / 12)}a ${x.meses_necessarios % 12}m de tempo do regime próprio para cumprir hoje` : "depende da idade; a CTC não antecipa para hoje"}{x.com_ctc && x.com_ctc !== x.sem_ctc ? ` · com CTC: ${dt(x.com_ctc)} (sem: ${x.sem_ctc ? dt(x.sem_ctc) : "—"})` : ""}{x.valor_com ? ` · ${brl(x.valor_com)}` : ""}</Text>
              ))}
            </Recolhivel>
          ) : null}
          {r.concomitancias?.length ? (
            <Recolhivel titulo={`Períodos concomitantes (${r.concomitancias.length})`} resumo="O tempo conta uma vez; os salários somam até o teto" testID={`${testID}-concomitancias`}>
              {r.concomitancias.map((x: any, i: number) => <Text key={i} style={s.small}>• {x.vinculos.join(" + ")} ({x.inicio} a {x.fim}): {x.efeito}</Text>)}
            </Recolhivel>
          ) : null}
          {r.avisos?.length ? <Recolhivel titulo={`Avisos sobre a simulação (${r.avisos.length})`} testID={`${testID}-avisos`}>{r.avisos.map((a: string, i: number) => <Text key={i} style={s.small}>• {a}</Text>)}</Recolhivel> : null}
          <EmitirRelatorio titulo="Simulação da aposentadoria" servico="simulacao" dados={entrada ? { entrada, resultado: r } : undefined} testID={`${testID}-relatorio`} linhas={() => [
            `Tipo: ${CATS.find(([k]) => k === cat)?.[1] || cat} · ${f.sexo === "F" ? "Mulher" : "Homem"} · nascimento ${f.nascimento}`,
            `Tempo de contribuição hoje: ${f.tc_anos} anos e ${f.tc_meses || 0} meses · em 13/11/2019: ${f.tc_ec_anos} anos e ${f.tc_ec_meses || 0} meses${f.media ? ` · média R$ ${f.media}` : ""}`, "",
            r.primeira ? `PRIMEIRA REGRA: ${r.primeira.nome}, ${r.primeira.ja_cumpre ? "já cumpre hoje" : `em ${dt(r.primeira.cumpre_em)}`}.` : "Nenhuma regra é cumprida nos próximos 45 anos com esses dados.", "",
            ...r.regras.flatMap((x: any) => [`${x.nome}: ${x.cumpre_em ? `${x.ja_cumpre ? "já cumpre hoje" : `cumpre em ${dt(x.cumpre_em)}`} · ${x.idade} de idade · ${x.contribuicao} de contribuição` : "não cumpre com esses dados"}`
              + (x.cumpre_em && x.percentual ? ` · ${x.percentual}% da média${x.valor_estimado_centavos ? ` (cerca de ${brl(x.valor_estimado_centavos)})` : ""}` : ""), `   ${x.detalhe || ""}`]),
            "", ...r.avisos.map((a: string) => `• ${a}`)]} />
        </View>
      ) : null}
    </View>
  );
}

function RegraLinha({ x, destaque, testID }: { x: any; destaque?: boolean; testID: string }) {
  const valor = x.salario_minimo ? "1 salário mínimo" : x.valor_estimado_centavos ? brl(x.valor_estimado_centavos) : x.percentual ? `${x.percentual}% da média` : "";
  return (
    <View style={[s.regra, destaque && x.cumpre_em && { borderColor: colors.success, borderWidth: 2 }]} testID={`${testID}-regra-${x.regra}`}>
      <Text style={s.rt} numberOfLines={2}>{x.nome}</Text>
      <Text style={[s.rv, { color: x.ja_cumpre ? colors.success : x.cumpre_em ? colors.onSurface : colors.muted }]}>
        {x.cumpre_em ? `${x.ja_cumpre ? "Já cumpre hoje" : `Cumpre em ${dt(x.cumpre_em)}`}${valor ? ` · ${valor}` : ""}` : "Não cumpre com esses dados"}
      </Text>
    </View>
  );
}

function Opc({ rot, val, ops, on, testID, ajuda }: { rot: string; val: string; ops: [string, string][]; on: (v: string) => void; testID: string; ajuda?: string }) {
  return (
    <View style={{ gap: 4 }} testID={testID}>
      <Text style={s.lbl}>{rot}</Text>
      {ajuda ? <AjudaEscolha id={ajuda} opcoes={ops.map(([v, r]) => ({ v, r }))} testID={testID} valor={val} onEscolher={on} /> : null}
      <View style={s.row}>{ops.map(([k, t]) => (
        <Pressable key={k} testID={`${testID}-${k}`} onPress={() => on(k)} style={[s.chip, val === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: val === k }}>
          <Text style={[s.chipT, val === k && { color: colors.onBrandPrimary }]}>{t}</Text>
        </Pressable>))}</View>
    </View>
  );
}

const s = StyleSheet.create({
  ente: { flexDirection: "row", gap: 8 },
  opc: { flex: 1, minHeight: 44, borderRadius: 10, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  opcOn: { backgroundColor: colors.brandPrimary },
  opcT: { color: colors.brandPrimary, fontWeight: "800" },
  cmp: { borderWidth: 1, borderColor: colors.border, borderRadius: 12, padding: 12, gap: 2, marginBottom: 8 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chipS: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: 14, fontWeight: "600", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  chip: { flex: 1, minHeight: 48, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  regra: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  rt: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  rv: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
});
