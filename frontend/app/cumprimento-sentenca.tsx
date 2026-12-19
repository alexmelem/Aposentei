import { useCallback, useEffect, useState } from "react";
import { useLocalSearchParams } from "expo-router";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { msgErro } from "@/src/utils/erro";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const br = (iso?: string | null) => (iso && /^\d{4}-\d{2}-\d{2}/.test(iso) ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "");
const iso = (b: string) => {
  const m = (b || "").match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (!m) return null;
  const d = new Date(Number(m[3]), Number(m[2]) - 1, Number(m[1]));
  return d.getDate() === Number(m[1]) && d.getMonth() === Number(m[2]) - 1 ? `${m[3]}-${m[2]}-${m[1]}` : null;  // recusa 32/13/2020
};
/** "1.412,50", "1412,50" e "1412.50" valem R$ 1.412,50: com vírgula, o ponto é milhar; sem vírgula, o ponto é decimal. */
const num = (t: string) => {
  const x = String(t || "").trim();
  if (!x) return null;
  const v = Number(x.includes(",") ? x.replace(/\./g, "").replace(",", ".") : x);
  return Number.isFinite(v) ? v : null;
};
const TIPOS: [string, string][] = [["previdenciario", "INSS (Justiça Federal)"], ["fazenda", "Fazenda Pública (art. 534)"], ["civel", "Cível particular (art. 523)"]];
const MODOS: [string, string][] = [["renda", "Renda mensal (atrasados)"], ["planilha", "Planilha mês a mês"], ["valor", "Valor único da condenação"]];

function Radio({ itens, valor, onMudar, id }: { itens: [string, string][]; valor: string; onMudar: (v: string) => void; id: string }) {
  return (
    <View style={s.wrap}>
      {itens.map(([k, l]) => { const on = valor === k; return (
        <Pressable key={k} testID={`${id}-${k}`} onPress={() => onMudar(k)} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on} style={[s.chip, on && s.chipOn]}>
          <Text style={[s.chipT, on && { color: colors.brandPrimary, fontWeight: "800" }]}>{l}</Text>
        </Pressable>); })}
    </View>
  );
}

function Campo({ rot, v, set, ph, id, tipo }: { rot: string; v: string; set: (t: string) => void; ph?: string; id: string; tipo?: "num" | "data" }) {
  return (
    <View style={{ flexGrow: 1, flexBasis: 150, gap: 4 }}>
      <Text style={s.label}>{rot}</Text>
      <TextInput testID={`cs-${id}`} value={v} onChangeText={set} placeholder={ph || (tipo === "data" ? "DD/MM/AAAA" : "")} placeholderTextColor={colors.muted}
        keyboardType={tipo ? "numbers-and-punctuation" : "default"} style={s.input} />
    </View>
  );
}

/** Cumprimento de sentença: a IA lê a sentença e os documentos do processo, um por vez, e diz o que falta; o motor do app calcula o valor atualizado (uso livre). */
export default function CumprimentoSentenca() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const [lista, setLista] = useState<any[] | null>(null);
  const [d, setD] = useState<any>(null);
  const [f, setF] = useState<any>(null);
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState("");
  const [tudo, setTudo] = useState(false);
  const loadLista = useCallback(() => api<any[]>("/office/cumprimentos").then(setLista).catch((e) => { setLista([]); setErr(msgErro(e)); }), []);
  useEffect(() => { loadLista(); }, [loadLista]);

  const preencher = (x: any) => {
    const dd = x.dados || {}, p = x.parametros || {};
    setF({
      tipo: p.tipo || (["previdenciario", "fazenda", "civel"].includes(dd.tipo_acao) ? dd.tipo_acao : "previdenciario"),
      modo: p.modo || ((x.parcelas_lidas || []).length ? "planilha" : dd.valor_condenacao && !dd.rmi ? "valor" : "renda"),
      rmi: String(p.rmi ?? dd.rmi ?? "").replace(".", ","), dib: br(p.dib || dd.dib), fim: br(p.fim || dd.dip), reajuste: p.reajuste || (dd.renda_minima ? "sm" : "inss"), decimo: p.decimo ?? true,
      valor: String(p.valor ?? dd.valor_condenacao ?? "").replace(".", ","), data_base: br(p.data_base || dd.data_base_valor),
      citacao: br(p.citacao || dd.citacao), sentenca: br(p.sentenca || dd.sentenca), transito: br(p.transito || dd.transito), data_calculo: br(p.data_calculo) || "",
      honorarios_pct: String(p.honorarios_pct ?? dd.honorarios_pct ?? 10).replace(".", ","), honorarios_base: p.honorarios_base || dd.honorarios_base || "sumula111",
      multa_523: p.multa_523 ?? dd.multa_523 ?? true, honorarios_523: p.honorarios_523 ?? true, indice_civel: p.indice_civel || "inpc",
      juros_civel_pct: String(p.juros_civel_pct ?? 1).replace(".", ","), processo: p.processo || dd.processo || "", autor: p.autor || dd.autor || "",
    });
  };
  const abrir = async (id: string) => {
    setErr(""); setRes(null); setTudo(false);
    try { const x = await api<any>(`/office/cumprimentos/${id}`); setD(x); preencher(x); setRes(x.resultado); } catch (e) { setErr(msgErro(e)); }
  };
  const novo = async () => {
    setBusy("novo"); setErr("");
    try { const x = await api<any>("/office/cumprimentos", { method: "POST", body: JSON.stringify(caso ? { case_id: String(caso) } : {}) }); setD(x); preencher(x); setRes(null); loadLista(); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(null); }
  };
  const enviar = async (rotulo: string) => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy(rotulo); setErr("");
    try {
      const t = await getToken();
      const x = await uploadForm(`${API_URL}/api/office/cumprimentos/${d.cump_id}/documentos`, { headers: { Authorization: `Bearer ${t}` }, files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" } } });
      const j = await x.json().catch(() => ({}));
      if (!x.ok) throw new Error(j?.detail?.texto || (j?.detail === "saldo_insuficiente" ? "saldo_insuficiente" : "Não foi possível ler o documento agora."));
      setD(j); preencher(j); loadLista();
    } catch (e: any) { setErr(msgErro(e, e?.message)); } finally { setBusy(null); }
  };
  const calcular = async () => {
    setBusy("calc"); setErr("");
    try {
      const corpo: any = { ...f, rmi: num(f.rmi), valor: num(f.valor), honorarios_pct: num(f.honorarios_pct) ?? 0, juros_civel_pct: num(f.juros_civel_pct) ?? 1,
        dib: iso(f.dib), fim: iso(f.fim), data_base: iso(f.data_base), citacao: iso(f.citacao), sentenca: iso(f.sentenca), transito: iso(f.transito), data_calculo: iso(f.data_calculo),
        parcelas: f.modo === "planilha" ? d.parcelas_lidas || [] : [] };
      for (const k of ["dib", "fim", "data_base", "citacao", "sentenca", "transito", "data_calculo"]) if (f[k] && !corpo[k]) throw new Error(`Confira a data em DD/MM/AAAA (${k.replace("_", " ")}).`);
      const r = await api<any>(`/office/cumprimentos/${d.cump_id}/calcular`, { method: "POST", body: JSON.stringify(corpo) });
      setRes(r); loadLista();
    } catch (e: any) { setErr(msgErro(e, e?.message)); } finally { setBusy(null); }
  };
  const pdf = async () => baixarPdf(`${API_URL}/api/office/cumprimentos/${d.cump_id}/pdf?token=${encodeURIComponent((await getToken()) || "")}`, "Memória de cálculo");
  const peticao = async () => Linking.openURL(`${API_URL}/api/office/cumprimentos/${d.cump_id}/peticao?token=${encodeURIComponent((await getToken()) || "")}`);
  const set = (k: string) => (v: any) => setF({ ...f, [k]: v });
  const enviados = (d?.documentos || []).length;

  return (
    <View style={s.root}>
      <ScreenHeader title="Cumprimento de sentença" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled" testID="cumprimento">
        <View style={[s.card, { borderColor: colors.warning, borderWidth: 2 }]} testID="cumprimento-ec143">
          <Text style={[s.p, { fontWeight: "800", color: colors.onSurface }]}>Atenção: Emenda Constitucional 143/2026 (em vigor desde 13/12/2026)</Text>
          <Text style={s.p}>• Precatórios e RPVs contra a União e o INSS podem passar pelo incidente de conformidade no CNJ (CF, art. 100, §§ 5º-A a 5º-C; EC 143, art. 3º), que suspende a apresentação ou o pagamento até a conclusão. Confira cálculo, título e dados do credor antes de requisitar.</Text>
          <Text style={s.p}>• Precatórios de elevado valor passam pela câmara de conciliação com deságio mínimo publicado até 1º de março (art. 100, §§ 5º-D e 5º-E); os honorários contratuais destacados só entram com a adesão do titular.</Text>
          <Text style={s.p}>• Benefícios previdenciários e assistenciais: os atrasados contam da data do requerimento administrativo (CF, art. 195, §§ 21 e 25).</Text>
        </View>
        <View style={[s.card, s.dica]}>
          <MaterialCommunityIcons name="lightbulb-on-outline" size={22} color={colors.warning} />
          <Text style={[s.p, { flex: 1 }]}>A leitura de cada documento usa IA e gasta 1 crédito. O cálculo é do motor do app: uso livre, quantas vezes quiser. Critérios: Manual de Cálculos da Justiça Federal (Res. CJF 784/2022), EC 113/2021 e CPC (arts. 523 e 534).</Text>
        </View>
        {err && !f ? <Text style={s.err} testID="cs-erro">{err}</Text> : null}
        {err && f ? <Text style={s.err} testID="cs-erro">{err}</Text> : null}
        {!d ? (<>
          <PrimaryButton testID="cs-novo" title="Novo cálculo" loading={busy === "novo"} onPress={novo} />
          <Text style={s.h2}>Cálculos salvos</Text>
          {lista === null ? <ActivityIndicator color={colors.brandPrimary} /> : !lista.length ? <View style={s.card}><Text style={s.p}>Nenhum cálculo ainda.</Text></View> : lista.map((x) => (
            <Pressable key={x.cump_id} testID={`cs-item-${x.cump_id}`} onPress={() => abrir(x.cump_id)} style={s.card}>
              <Text style={s.h}>{x.titulo}</Text>
              <Text style={s.p}>{x.documentos} documento(s) lido(s) · {x.total != null ? `Total ${brl(x.total)}` : "ainda sem cálculo"} · {new Date(x.criado_em).toLocaleDateString("pt-BR")}</Text>
            </Pressable>
          ))}
        </>) : (<>
          <Pressable onPress={() => { setD(null); setRes(null); setErr(""); }} style={s.voltar} testID="cs-voltar" accessibilityRole="button"><MaterialCommunityIcons name="arrow-left" size={20} color={colors.brandPrimary} /><Text style={s.voltarT}>Cálculos salvos</Text></Pressable>
          <Text style={s.h2}>1. Documentos do processo</Text>
          <View style={s.card} testID="cs-docs">
            {!enviados ? <Text style={s.p}>Comece pela sentença (PDF ou foto). A IA tira os dados do cálculo e diz quais documentos do processo ainda precisam ser anexados, um a um.</Text> : null}
            {(d.documentos || []).map((x: any) => (
              <View key={x.doc_id} style={s.lin}>
                <MaterialCommunityIcons name="check-circle" size={20} color={colors.success} />
                <View style={{ flex: 1 }}><Text style={s.t}>{x.tipo_documento || x.nome}</Text><Text style={s.p} numberOfLines={3}>{x.resumo}</Text></View>
              </View>
            ))}
            <PrimaryButton testID="cs-enviar-sentenca" title={enviados ? "Enviar outro documento" : "Enviar a sentença"} variant={enviados ? "outline" : undefined} loading={busy === "geral"} onPress={() => enviar("geral")} />
          </View>
          {(d.documentos_necessarios || []).length ? (
            <View style={s.card} testID="cs-faltam">
              <Text style={s.h}>Documentos que a IA pede para anexar</Text>
              {d.documentos_necessarios.map((x: any, i: number) => (
                <View key={i} style={[s.lin, { alignItems: "flex-start" }]}>
                  <MaterialCommunityIcons name={x.essencial ? "alert-circle-outline" : "information-outline"} size={20} color={x.essencial ? colors.warning : colors.muted} />
                  <View style={{ flex: 1, gap: 4 }}>
                    <Text style={s.t}>{x.documento}{x.essencial ? " (essencial)" : ""}</Text>
                    <Text style={s.p}>{x.motivo}</Text>
                    <Pressable testID={`cs-anexar-${i}`} onPress={() => enviar(`n${i}`)} style={[s.chip, { alignSelf: "flex-start" }]} accessibilityRole="button">
                      {busy === `n${i}` ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.chipT}>Anexar este documento</Text>}
                    </Pressable>
                  </View>
                </View>
              ))}
            </View>
          ) : null}
          {f ? (<>
            <Text style={s.h2}>2. Parâmetros (confira antes de calcular)</Text>
            <View style={s.card} testID="cs-param">
              <Text style={s.label}>Tipo de execução</Text>
              <Radio id="cs-tipo" itens={TIPOS} valor={f.tipo} onMudar={set("tipo")} />
              <View style={s.wrap}><Campo id="processo" rot="Processo" v={f.processo} set={set("processo")} /><Campo id="autor" rot="Exequente" v={f.autor} set={set("autor")} /></View>
              <Text style={s.label}>Como entram os valores</Text>
              <Radio id="cs-modo" itens={MODOS} valor={f.modo} onMudar={set("modo")} />
              {f.modo === "renda" ? (<>
                <View style={s.wrap}>
                  <Campo id="rmi" rot="Renda mensal inicial (R$)" v={f.rmi} set={set("rmi")} tipo="num" />
                  <Campo id="dib" rot="Início dos atrasados (DIB)" v={f.dib} set={set("dib")} tipo="data" />
                  <Campo id="fim" rot="Fim dos atrasados (DIP)" v={f.fim} set={set("fim")} tipo="data" />
                </View>
                <Text style={s.label}>Reajuste anual</Text>
                <Radio id="cs-reajuste" itens={f.tipo === "previdenciario" ? [["inss", "Índice do INSS (INPC)"], ["sm", "Salário mínimo"]] : [["inss", "Índice do INSS (INPC)"], ["sm", "Salário mínimo"], ["nenhum", "Sem reajuste"]]} valor={f.reajuste} onMudar={set("reajuste")} />
                <View style={s.lin}><Switch testID="cs-decimo" value={!!f.decimo} onValueChange={set("decimo")} /><Text style={s.p}>Incluir o 13º (abono anual)</Text></View>
              </>) : f.modo === "valor" ? (
                <View style={s.wrap}>
                  <Campo id="valor" rot="Valor da condenação (R$)" v={f.valor} set={set("valor")} tipo="num" />
                  <Campo id="data_base" rot="Data-base do valor" v={f.data_base} set={set("data_base")} tipo="data" />
                </View>
              ) : <Text style={s.p} testID="cs-planilha">{(d.parcelas_lidas || []).length ? `${d.parcelas_lidas.length} parcelas lidas da planilha enviada.` : "Envie a planilha de benefícios (ou o HISCRE) para a IA ler as parcelas mês a mês."}</Text>}
              <View style={s.wrap}>
                <Campo id="citacao" rot="Citação" v={f.citacao} set={set("citacao")} tipo="data" />
                <Campo id="sentenca" rot="Sentença" v={f.sentenca} set={set("sentenca")} tipo="data" />
                <Campo id="transito" rot="Trânsito em julgado" v={f.transito} set={set("transito")} tipo="data" />
                <Campo id="data_calculo" rot="Data do cálculo (vazio = hoje)" v={f.data_calculo} set={set("data_calculo")} tipo="data" />
              </View>
              <View style={s.wrap}><Campo id="honorarios_pct" rot="Honorários de sucumbência (%)" v={f.honorarios_pct} set={set("honorarios_pct")} tipo="num" /></View>
              <Radio id="cs-hbase" itens={[["sumula111", "Até a sentença (Súmula 111)"], ["total", "Sobre a condenação"], ["nenhum", "Sem honorários"]]} valor={f.honorarios_base} onMudar={set("honorarios_base")} />
              {f.tipo === "civel" ? (<>
                <Text style={s.label}>Correção até 08/2024 (depois: IPCA, Lei 14.905/2024)</Text>
                <Radio id="cs-indice" itens={[["inpc", "INPC"], ["ipca", "IPCA"], ["ipcae", "IPCA-E"]]} valor={f.indice_civel} onMudar={set("indice_civel")} />
                <View style={s.wrap}><Campo id="juros" rot="Juros até 08/2024 (% ao mês)" v={f.juros_civel_pct} set={set("juros_civel_pct")} tipo="num" /></View>
                <View style={s.lin}><Switch testID="cs-multa" value={!!f.multa_523} onValueChange={set("multa_523")} /><Text style={[s.p, { flex: 1 }]}>Multa de 10% (art. 523, § 1º)</Text></View>
                <View style={s.lin}><Switch testID="cs-hon523" value={!!f.honorarios_523} onValueChange={set("honorarios_523")} /><Text style={[s.p, { flex: 1 }]}>Honorários de 10% da fase de cumprimento (art. 523, § 1º)</Text></View>
              </>) : null}
              {err ? <Text style={s.err} testID="cs-erro-calc">{err}</Text> : null}
              <PrimaryButton testID="cs-calcular" title="Calcular o valor atualizado" loading={busy === "calc"} onPress={calcular} />
            </View>
          </>) : null}
          {res ? (<>
            <Text style={s.h2}>3. Resultado</Text>
            <View style={[s.card, { borderColor: colors.brandPrimary, borderWidth: 2 }]} testID="cs-resultado">
              <Text style={s.label}>Total da execução em {br(res.data_calculo)}</Text>
              <Text style={s.total} testID="cs-total">{brl(res.total_geral)}</Text>
              {[["Diferenças (devido − pago)", res.totais.diferenca], ["Correção monetária", res.totais.corrigido - res.totais.diferenca], ["Juros de mora", res.totais.juros], ["Selic (EC 113/2021)", res.totais.selic],
                ["Principal atualizado", res.totais.total], ["Honorários de sucumbência", res.honorarios], ["Multa art. 523", res.multa_523], ["Honorários art. 523", res.honorarios_523]]
                .filter(([, v]) => v).map(([l, v]) => (
                  <View key={l as string} style={s.linha}><Text style={[s.p, { flex: 1 }]}>{l}</Text><Text style={s.t}>{brl(v as number)}</Text></View>
                ))}
              {res.faltam_indices?.length ? <Text style={[s.p, { color: colors.warning }]}>Índices ainda sem dado oficial (contados como zero): {res.faltam_indices.join(", ")}.</Text> : null}
              <PrimaryButton testID="cs-pdf" title="Memória de cálculo em PDF" onPress={pdf} />
              <PrimaryButton testID="cs-peticao" title="Petição de cumprimento (Word, com a memória anexa)" variant="outline" onPress={peticao} />
            </View>
            <View style={s.card} testID="cs-tabela">
              <Text style={s.h}>Mês a mês ({res.linhas.length} parcelas)</Text>
              {(tudo ? res.linhas : res.linhas.slice(0, 12)).map((x: any) => (
                <View key={x.competencia} style={s.linha}>
                  <Text style={[s.t, { width: 72 }]}>{x.competencia}</Text>
                  <Text style={[s.p, { flex: 1 }]}>{brl(x.diferenca)} × {String(x.fator).replace(".", ",")} + juros {String(x.juros_pct).replace(".", ",")}% + Selic {String(x.selic_pct).replace(".", ",")}%</Text>
                  <Text style={s.t}>{brl(x.total)}</Text>
                </View>
              ))}
              {res.linhas.length > 12 ? <Pressable onPress={() => setTudo(!tudo)} testID="cs-ver-tudo" style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>{tudo ? "Mostrar menos" : "Ver todas as parcelas"}</Text></Pressable> : null}
            </View>
            <View style={s.card}>
              <Text style={s.h}>Critérios aplicados</Text>
              {res.criterios.map((c: string, i: number) => <Text key={i} style={s.p}>• {c}</Text>)}
            </View>
          </>) : null}
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 860, alignSelf: "center", paddingBottom: spacing.xxl },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  dica: { flexDirection: "row", alignItems: "flex-start", backgroundColor: colors.surfaceTertiary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm, paddingBottom: spacing.xs, borderBottomWidth: 2, borderBottomColor: colors.divider },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  label: { fontSize: 13, fontWeight: "700", color: colors.onSurface },
  err: { color: colors.error, fontWeight: "700" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: 6, borderTopWidth: 1, borderTopColor: colors.divider },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 999, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface },
  total: { fontSize: 30, fontWeight: "900", color: colors.brandPrimary },
  voltar: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44 },
  voltarT: { color: colors.brandPrimary, fontWeight: "700" },
});
