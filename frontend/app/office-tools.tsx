import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import * as DocumentPicker from "expo-document-picker";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { CaseSaveBar } from "@/src/components/office/CaseSaveBar";
import { SoProfissional } from "@/src/components/office/SoProfissional";
import { VerPontoLido } from "@/src/components/office/VerPontoLido";
import { BotaoAcao } from "@/src/components/BotaoAcao";

type Aba = "captura" | "leitura" | "ppp" | "prova";
const ABAS: { k: Aba; t: string }[] = [{ k: "captura", t: "Captura" }, { k: "leitura", t: "CNIS e PPP" }, { k: "ppp", t: "Tempo especial" }, { k: "prova", t: "Sem PPP" }];
const NAT = [{ k: "nativo", t: "PDF com texto" }, { k: "imagem", t: "Foto ou digitalização" }, { k: "camada", t: "Digitalizado com texto escondido" }];
const CICLO = ["nao_verificavel", "ok", "falha", "impedido"];
const EST: Record<string, string> = { nao_verificavel: "Não encontrado no documento", ok: "Conferido", falha: "Com falha", impedido: "Documento interrompido", impedido_documento: "Documento interrompido",
  impedido_bloco: "Bloco interrompido", nao_aplicavel: "Não se aplica" };

function Chip({ on, t, onPress, testID }: { on: boolean; t: string; onPress: () => void; testID: string }) {
  return (
    <Pressable testID={testID} accessibilityRole="button" onPress={onPress} style={[s.chip, { maxWidth: "100%" }, on && s.chipOn]}>
      <Text style={[s.chipT, on && { color: colors.onBrandPrimary }]} numberOfLines={1}>{t}</Text>
    </Pressable>
  );
}

/** Etapa 16: ferramentas do escritório (captura, leitura por ponto, tempo especial e prova substituta). */
function OfficeTools() {
  const insets = useSafeAreaInsets();
  const { office, aba: abaIni, doc: docIni, caso } = useLocalSearchParams<{ office: string; aba?: string; doc?: string; caso?: string }>();
  const [casos, setCasos] = useState<any[]>([]);
  const [casoId, setCasoId] = useState<string>(caso || "");  // a leitura fica guardada no caso do cliente
  const h = { headers: { "X-Office-Id": String(office || "") } };
  const [aba, setAba] = useState<Aba>((ABAS.find((a) => a.k === abaIni)?.k || "captura") as Aba);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // captura
  const [pags, setPags] = useState("10");
  const [nat, setNat] = useState("imagem");
  // leitura
  const [doc, setDoc] = useState<"CNIS" | "PPP_FORMAL+PPP_CONTEUDO">(docIni === "ppp" ? "PPP_FORMAL+PPP_CONTEUDO" : "CNIS");
  const [blocos, setBlocos] = useState<Record<string, string[]>>({});
  const [marc, setMarc] = useState<Record<string, string>>({});
  const [sug, setSug] = useState<Record<string, any> | null>(null);
  const [conferi, setConferi] = useState(false);
  const [lendo, setLendo] = useState(false);
  const [manual, setManual] = useState(false);
  const [calib, setCalib] = useState(false);
  const [qual, setQual] = useState<any>(null);
  const [arqLido, setArqLido] = useState<{ uri: string; name: string; mimeType?: string | null; remoto?: string } | null>(null);
  const nSug = sug ? Object.values(sug).filter((v: any) => v.estado !== "nao_verificavel").length : 0;
  const [ultima, setUltima] = useState<{ f: string; e: any } | null>(null);
  // ppp e prova
  const [ini, setIni] = useState(""); const [fim, setFim] = useState(""); const [fun, setFun] = useState(""); const [ag, setAg] = useState("");
  const [porAba, setPorAba] = useState<Record<string, any[]>>({ ppp: [], prova: [] });
  const periodos = porAba[aba] || [];
  const setPeriodos = (v: any[]) => setPorAba({ ...porAba, [aba]: v });

  useEffect(() => { api<any>("/protocolos/documental").then((r) => setBlocos(r.blocos || {})).catch(() => {}); }, []);
  useEffect(() => { setRes(null); setErr(null); setUltima(null); }, [aba, doc]);
  useEffect(() => { setSug(null); setMarc({}); setConferi(false); setQual(null); setArqLido(null); }, [doc, casoId]);
  useEffect(() => { api<any[]>("/office/cases").then(setCasos).catch(() => {}); }, []);
  useEffect(() => {  // a última leitura fica guardada no servidor: volta ao recarregar a página
    let vivo = true;
    api<any>(`/office/consultas/servico/${doc === "CNIS" ? "leitura-cnis" : "leitura-ppp"}?case_id=${encodeURIComponent(casoId)}`).then((c) => {
      const l = c?.leitura;
      if (!vivo || !l?.sugestoes || l.documento !== doc) return;
      const a = (c.arquivos || []).find((x: any) => x.arq_id === l.arq_id);
      setSug(l.sugestoes);
      setMarc(Object.fromEntries(Object.entries(l.sugestoes as Record<string, any>).filter(([, v]) => v.estado !== "nao_verificavel").map(([k, v]) => [k, v.estado])));
      if (a) setArqLido({ uri: "", name: a.nome, mimeType: a.content_type, remoto: `/office/consultas/${c.consulta_id}/arquivos/${a.arq_id}` });
    }).catch(() => {});
    return () => { vivo = false; };
  }, [doc, casoId]);

  const call = async (path: string, body: any, salvar?: { f: string; e: any }) => {
    setBusy(true); setErr(null); setRes(null); setUltima(null);
    try { setRes(await api<any>(path, { method: "POST", body: JSON.stringify(body), ...h })); setUltima(salvar || null); }
    catch (e: any) { setErr(String(e?.message || "").includes("agente") ? "Há agente fora da lista conhecida. Confira o nome." : "Não foi possível agora. Confira os dados."); }
    finally { setBusy(false); }
  };
  const addPeriodo = () => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(ini) || !/^\d{4}-\d{2}-\d{2}$/.test(fim)) { setErr("Use datas no formato AAAA-MM-DD."); return; }
    setPeriodos([...periodos, { inicio: ini, fim, funcoes: fun.split(",").map((x) => x.trim()).filter(Boolean),
      agentes: ag.split(",").map((x) => x.trim()).filter(Boolean).map((x) => { const [nome, esp] = x.split(":"); return { nome: nome.trim(), especificacao: (esp || "").trim() }; }), tem_ppp: false }]);
    setIni(""); setFim(""); setFun(""); setAg(""); setErr(null);
  };
  const leituras = () => Object.fromEntries(Object.entries(marc).filter(([, v]) => v !== "nao_verificavel")
    .map(([k, v]) => [k, { ancora: sug?.[k]?.estado === v && sug[k].ancora ? sug[k].ancora : "conferencia_manual", estado: v }]));
  const lerComIA = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setLendo(true); setErr(null); setRes(null); setUltima(null);
    try {
      const resp = await uploadForm(`${API_URL}/api/office/leitura/ia`, { fields: { documento: doc, case_id: casoId },
        files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || (a.name?.toLowerCase().endsWith(".pdf") ? "application/pdf" : "image/jpeg") } },
        headers: { Authorization: `Bearer ${await getToken()}`, "X-Office-Id": String(office || "") } });
      const j = await resp.json().catch(() => null);
      if (!resp.ok) throw new Error(String(j?.detail || resp.status));
      setSug(j.sugestoes); setArqLido(a); setConferi(false); setQual(j.qualidade_foto); setCalib(!!j.aguardando_calibracao);
      if (j.aguardando_calibracao) setManual(true);
      setMarc(Object.fromEntries(Object.entries(j.sugestoes as Record<string, any>).filter(([, v]) => v.estado !== "nao_verificavel").map(([k, v]) => [k, v.estado])));
    } catch (e: any) {
      setErr(String(e?.message || "").includes("arquivo") ? "Envie um PDF ou uma foto de até 15 MB." : "A leitura automática não respondeu agora. Tente de novo ou marque à mão.");
    } finally { setLendo(false); }
  };
  const pontos = Object.entries(blocos).filter(([b]) => (doc === "CNIS" ? b.startsWith("CNIS::") : b.startsWith("PPP")));

  return (
    <View style={s.root}>
      <ScreenHeader title="Ferramentas do caso" />
      <ScrollView testID="tools-screen" keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <View style={s.wrap}>{ABAS.map((a) => <Chip key={a.k} testID={`tools-tab-${a.k}`} on={aba === a.k} t={a.t} onPress={() => setAba(a.k)} />)}</View>
        {err ? <Text testID="tools-error" style={[s.small, { color: colors.error, fontWeight: "700" }]}>{err}</Text> : null}

        {aba === "captura" ? (<View style={s.card}>
          <Text style={s.h}>Como chegou o arquivo?</Text>
          <View style={s.wrap}>{NAT.map((n) => <Chip key={n.k} testID={`tools-nat-${n.k}`} on={nat === n.k} t={n.t} onPress={() => setNat(n.k)} />)}</View>
          <TextInput testID="tools-pages" style={s.input} value={pags} onChangeText={setPags} keyboardType="number-pad" placeholder="Número de páginas" placeholderTextColor={colors.muted} />
          <Pressable testID="tools-capture-run" style={[s.btn, !(parseInt(pags, 10) > 0) && { opacity: 0.5 }]} disabled={busy || !(parseInt(pags, 10) > 0)} onPress={() => call("/office/captura/avaliar", { paginas: Array.from({ length: Math.min(2000, parseInt(pags, 10) || 0) },
            () => (nat === "nativo" ? { texto_nativo: true } : nat === "camada" ? { camada_ocr: true, confianca_bruta: "0.99" } : { confianca_bruta: "0.95" })) })}>
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Avaliar captura</Text>}
          </Pressable>
          {res?.paginas ? (<View testID="tools-capture-result" style={{ gap: 4 }}>
            <Text style={s.t}>{res.paginas.length} página(s) · confiança máxima {res.paginas[0]?.confianca}</Text>
            <Text style={s.small}>Créditos necessários: {res.creditos_necessarios} · páginas liberadas pelo saldo: {res.paginas_liberadas}</Text>
            {res.travado ? <Text style={[s.small, { color: colors.warning, fontWeight: "700" }]}>Saldo não cobre todas as páginas. Compre créditos para liberar o restante.</Text> : null}
            {nat === "camada" ? <Text style={s.small}>Texto escondido por baixo da imagem não aumenta a confiança.</Text> : null}
          </View>) : null}
        </View>) : null}

        {aba === "leitura" ? (<View style={s.card}>
          {casos.length ? (<View style={{ gap: spacing.xs }} testID="tools-caso">
            <Text style={s.label}>Cliente / caso</Text>
            <Text style={s.small}>A leitura e o arquivo ficam guardados no caso escolhido.</Text>
            <View style={s.wrap}>
              <Chip testID="tools-caso-nenhum" on={!casoId} t="Sem caso" onPress={() => setCasoId("")} />
              {casos.slice(0, 20).map((c) => <Chip key={c.case_id} testID={`tools-caso-${c.case_id}`} on={casoId === c.case_id} t={c.title} onPress={() => setCasoId(c.case_id)} />)}
            </View>
          </View>) : null}
          <View style={s.wrap}>
            <Chip testID="tools-doc-cnis" on={doc === "CNIS"} t="CNIS (48 pontos)" onPress={() => setDoc("CNIS")} />
            <Chip testID="tools-doc-ppp" on={doc !== "CNIS"} t="PPP (58 pontos)" onPress={() => setDoc("PPP_FORMAL+PPP_CONTEUDO")} />
          </View>
          <View style={s.guia} testID="tools-photo-guide">
            <Text style={s.label}>Foto boa em 4 passos</Text>
            <Text style={s.small}>1. Folha numa mesa, fundo escuro e liso.  2. Celular paralelo à folha, folha inteira no quadro.  3. Luz clara de frente, sem flash, sombra ou reflexo.  4. Toque na tela para focar e segure firme.</Text>
          </View>
          <Pressable testID="tools-read-ai" style={s.outline} disabled={lendo} onPress={lerComIA}>
            {lendo ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.outlineT}>Ler o documento com IA (PDF ou foto)</Text>}
          </Pressable>
          {qual?.baixa ? (<View testID="tools-photo-quality" style={s.aviso}>
            <Text style={s.label}>A foto pode atrapalhar a leitura</Text>
            {qual.dicas.map((d: string) => <Text key={d} style={s.small}>{d}</Text>)}
          </View>) : null}
          {sug ? (<View testID="tools-ai-result" style={s.aviso}>
            <Text style={s.label}>{nSug ? `Leitura pronta: ${nSug} ponto(s) sugeridos.` : calib ? "A leitura automática aguarda a calibração dos pontos na base. Marque os pontos à mão por enquanto."
              : "A leitura não encontrou pontos neste arquivo. Tente outra foto ou o PDF original, ou marque à mão."}</Text>
            <Text style={s.small}>O relatório completo sai em PDF depois de salvar no caso. Abaixo aparece o lugar na página de onde veio cada dado.</Text>
            {nSug ? <Pressable testID="tools-ai-confirm" accessibilityRole="checkbox" accessibilityState={{ checked: conferi }} style={s.row} onPress={() => setConferi(!conferi)}>
              <View style={[s.check, conferi && s.chipOn]} /><Text style={[s.small, { flex: 1 }]}>Conferi a leitura no documento</Text>
            </Pressable> : null}
          </View>) : null}
          {sug && arqLido ? <VerPontoLido key={arqLido.remoto || arqLido.uri} arq={arqLido} sug={sug} office={String(office || "")} /> : null}
          <Pressable testID="tools-manual-toggle" style={s.link} onPress={() => setManual(!manual)}>
            <Text style={s.outlineT}>{manual ? "Esconder ajuste ponto a ponto" : "Ajustar pontos à mão"}</Text>
          </Pressable>
          {manual ? (<>
            <Text style={s.small}>Toque em cada ponto para marcar o que foi conferido no documento. Ponto sem marca fica como não encontrado no documento.</Text>
            {pontos.map(([b2, cods]) => (
              <View key={b2} style={{ gap: 4 }}>
                <Text style={s.label}>{b2.split("::")[1]}</Text>
                <View style={s.wrap}>{cods.map((c) => {
                  const st = marc[c] || "nao_verificavel";
                  return <Chip key={c} testID={`tools-pt-${c}`} on={st !== "nao_verificavel"} t={`${c} · ${EST[st]}`}
                    onPress={() => setMarc({ ...marc, [c]: CICLO[(CICLO.indexOf(st) + 1) % CICLO.length] })} />;
                })}</View>
              </View>
            ))}
          </>) : null}
          <Pressable testID="tools-read-run" style={[s.btn, !!nSug && !conferi && { opacity: 0.5 }]} disabled={busy || (!!nSug && !conferi)}
            onPress={() => { const l = leituras(); call("/office/leitura", { documento: doc, leituras: l }, { f: doc === "CNIS" ? "leitura_cnis" : "leitura_ppp", e: { leituras: l } }); }}>
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Gerar resumo da leitura</Text>}
          </Pressable>
          {res?.estados ? (<View testID="tools-read-result">
            <Text style={s.t}>{res.total} pontos avaliados · detalhe no relatório</Text>
            {Object.entries((Object.values(res.estados) as string[]).reduce((a: any, v) => ({ ...a, [v]: (a[v] || 0) + 1 }), {})).map(([k, n]) => (
              <Text key={k} style={s.small}>{EST[k] || k}: {String(n)}</Text>
            ))}
          </View>) : null}
        </View>) : null}

        {aba === "ppp" || aba === "prova" ? (<View style={s.card}>
          <Text style={s.h}>{aba === "ppp" ? "Períodos do PPP" : "Períodos sem PPP"}</Text>
          <TextInput testID="tools-ini" style={s.input} value={ini} onChangeText={setIni} placeholder="Início (AAAA-MM-DD)" placeholderTextColor={colors.muted} />
          <TextInput testID="tools-fim" style={s.input} value={fim} onChangeText={setFim} placeholder="Fim (AAAA-MM-DD)" placeholderTextColor={colors.muted} />
          {aba === "ppp" ? (<>
            <TextInput testID="tools-fun" style={s.input} value={fun} onChangeText={setFun} placeholder="Funções (separe com vírgula)" placeholderTextColor={colors.muted} />
            <TextInput testID="tools-ag" style={s.input} value={ag} onChangeText={setAg} placeholder="Agentes (ex.: ruido, solvente:tolueno)" placeholderTextColor={colors.muted} />
          </>) : null}
          <BotaoAcao testID="tools-add-period" onPress={addPeriodo} icon="plus-circle-outline" title="Adicionar período" />
          {periodos.map((p, i) => (
            <View key={i} style={s.row}>
              <Text style={[s.small, { flex: 1 }]}>{p.inicio} a {p.fim}{p.funcoes.length ? ` · ${p.funcoes.join(", ")}` : ""}{p.agentes.length ? ` · ${p.agentes.map((a: any) => a.nome).join(", ")}` : ""}</Text>
              <Pressable testID={`tools-remove-${i}`} accessibilityRole="button" style={s.rm} onPress={() => setPeriodos(periodos.filter((_, j) => j !== i))}><Text style={s.outlineT}>Remover</Text></Pressable>
            </View>
          ))}
          <Pressable testID="tools-period-run" style={[s.btn, !periodos.length && { opacity: 0.5 }]} disabled={busy || !periodos.length}
            onPress={() => { const n = nat === "nativo" ? "nativo" : "imagem";
              return aba === "ppp" ? call("/office/ppp/analise", { periodos, natureza: n, pontos: {} }, { f: "ppp_analise", e: { periodos, natureza: n, pontos: {} } })
                : call("/office/prova-substituta", { periodos }, { f: "prova_substituta", e: { periodos } }); }}>
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{aba === "ppp" ? "Analisar tempo especial" : "Montar mapa de prova"}</Text>}
          </Pressable>
          {res?.achados ? (<View testID="tools-ppp-result" style={{ gap: 4 }}>
            {res.achados.length ? res.achados.map((a: any, i: number) => <Text key={i} style={[s.small, { color: colors.warning }]}>{a.tipo === "mudanca_de_funcao_nao_separada" ? `Mudança de função não separada em ${a.periodo}` : `Intervalo sem registro entre ${a.entre}`}</Text>) : <Text style={s.small}>Sem achado nos períodos.</Text>}
            {res.periodos.flatMap((p: any) => p.agentes).filter((a: any) => a.situacao === "falta_especificacao").map((a: any, i: number) => <Text key={`e${i}`} style={[s.small, { color: colors.warning }]}>Falta especificar a substância de {a.agente}.</Text>)}
            <Text style={s.small}>Pontos a pedir ao empregador: {res.pedidos_ao_empregador.length}</Text>
          </View>) : null}
          {res?.periodos && res?.entregue ? (<View testID="tools-proof-result" style={{ gap: 4 }}>
            {res.periodos.filter((p: any) => p.rotas.length).map((p: any, i: number) => (
              <View key={i} style={{ gap: 2 }}>
                <Text style={s.label}>{p.inicio} a {p.fim}</Text>
                {p.rotas.map((r: any) => <Text key={r.rota} style={s.small}>{r.rota} {r.nome}. Limite: {r.limite}</Text>)}
              </View>
            ))}
            <Text style={s.small}>Nenhuma rota é garantida. A falta do PPP não encerra o caso.</Text>
          </View>) : null}
        </View>) : null}
        {ultima && res && office ? <View style={s.card}><CaseSaveBar office={String(office)} ferramenta={ultima.f} entrada={ultima.e} /></View> : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44 },
  rm: { minHeight: 44, paddingHorizontal: spacing.sm, justifyContent: "center" },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  aviso: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  guia: { gap: 2, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  link: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  check: { width: 24, height: 24, borderRadius: 6, borderWidth: 2, borderColor: colors.brandPrimary },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});

export default function Tela() {
  return <SoProfissional><OfficeTools /></SoProfissional>;
}
