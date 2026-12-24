import { FolhaPagAuto } from "@/src/components/folha/FolhaPagAuto";
import { PortalPedidos } from "@/src/components/folha/PortalPedidos";
import { PontoEmpresa } from "@/src/components/folha/PontoEmpresa";
import { PresencaPainel } from "@/src/components/folha/PresencaPainel";
import { PlrEmpresa } from "@/src/components/folha/PlrEmpresa";
import { parseNum } from "@/src/utils/numero";
import { ConviteFuncionarios } from "@/src/components/folha/ConviteFuncionarios";
import { RpaEmpresa } from "@/src/components/folha/RpaEmpresa";
import { FuncJornadaPpp, PppEmpresa } from "@/src/components/folha/FuncJornadaPpp";
import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import * as DocumentPicker from "expo-document-picker";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { s, ST_FOLHA } from "./index";
import { FuncDocs } from "@/src/components/folha/FuncDocs";
import { PlanoContas } from "@/src/components/folha/PlanoContas";
import { EsocialInss, InformesCard } from "@/src/components/folha/Esocial";
import { compraNoApp } from "@/src/utils/compras";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { SaldoMotor } from "@/src/components/servico/SaldoMotor";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
const CAMPOS: [string, string][] = [["he50", "HE 50% (h)"], ["he100", "HE 100% (h)"], ["faltas_dias", "Faltas (dias)"], ["atrasos_horas", "Atrasos (h)"], ["noturno_horas", "Noturno (h)"], ["outros_proventos", "Outros proventos R$"], ["outros_descontos", "Outros descontos R$"]];
const PROX: Record<string, [string, string]> = { aberta: ["conferida", "Marcar como conferida"], conferida: ["fechada", "Fechar a folha"], fechada: ["guias_pagas", "Marcar guias pagas"] };
// tipo da chave Pix pelo formato digitado
const tipoPix = (c: string) => { const t = c.trim(); if (!t) return null; if (t.includes("@")) return "EMAIL"; const d = t.replace(/\D/g, ""); if (/^[0-9a-f-]{32,36}$/i.test(t) && t.includes("-")) return "EVP"; if (d.length === 14) return "CNPJ"; if (d.length === 11 && !/^\(?\d{2}\)?\s?9/.test(t)) return "CPF"; if (d.length >= 10) return "PHONE"; return "EVP"; };
const VAZIO = { nome: "", cpf: "", cargo: "", admissao: "", salario: "", dependentes: "0", vt: false, email: "", ferias_quitadas_ate: "", va: false, va_modo: "mensal", va_valor: "", va_desconto_pct: "" };
const DOCS: [string, string][] = [["holerites", "Holerites"], ["resumo", "Resumo da folha"], ["guias", "Guias e valores"], ["receita", "Receita Federal (DCTFWeb e DARF)"], ["contabil", "Lançamentos contábeis (Diário)"], ["contabil_csv", "Arquivo contábil (CSV)"]];
const dmy = (v: string) => (v && /^\d{4}-\d{2}-\d{2}$/.test(v) ? v.split("-").reverse().join("/") : v || "");
const ymd = (v: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(v) ? v.split("/").reverse().join("-") : v || null);

/** Folha de uma empresa: funcionários, lançamentos do mês ou planilha, cálculo, documentos e acompanhamento. */
export default function FolhaEmpresa() {
  const insets = useSafeAreaInsets();
  const { eid, ponto } = useLocalSearchParams<{ eid: string; ponto?: string }>();
  const soPonto = ponto === "1";  // aberto por “Ponto e presença”: só o ponto da empresa
  const router = useRouter();
  const [comp, setComp] = useState(mesAtual());
  const [d, setD] = useState<any>(null);
  const [lanc, setLanc] = useState<Record<string, any>>({});
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [novo, setNovo] = useState<any>(null);
  const [aberto, setAberto] = useState<string | null>(null);
  const [bloq, setBloq] = useState(false);
  const [envEmail, setEnvEmail] = useState<string | null>(null);
  const [envFunc, setEnvFunc] = useState(true);
  const [recibo, setRecibo] = useState<any[] | null>(null);
  const load = useCallback(() => {
    api<any>(`/folha/empresas/${eid}/competencias/${comp}`).then((r) => { setD(r); setLanc(r.lancamentos || {}); setEnvEmail((x) => x ?? (r.empresa?.email || "")); })
      .catch((e) => (["folha_adicional", "folha_exige_assinatura"].includes(String(e?.message)) ? setBloq(true) : setMsg({ ok: false, t: "Não foi possível carregar a folha." })));
  }, [eid, comp]);
  useFocusEffect(load);
  const mover = (n: number) => { const [y, m] = comp.split("-").map(Number); const x = new Date(y, m - 1 + n, 1); setComp(`${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`); setD(null); };
  const run = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg({ ok: true, t: ok }); load(); } catch (e: any) {
      const m = String(e?.message || "");
      if (["competencia_conferida", "competencia_fechada", "ordem_de_status"].includes(m)) load();  // mostra a situação real e o botão Reabrir
      if (ERRO_ENVIO[m]) { setMsg({ ok: false, t: ERRO_ENVIO[m] }); return; }
      setMsg({ ok: false, t: m === "competencia_conferida" ? "A folha está conferida. Reabra para alterar." : m === "lancamento_invalido" ? "Confira os lançamentos: use só números (ex.: 1,5)." : m === "ordem_de_status" ? "Feche a folha antes de marcar as guias como pagas." : m === "competencia_fechada" ? "A folha deste mês já foi fechada. Reabra para alterar." : m === "limite_uso_mes" ? "Limite de usos com IA do mês atingido. Compre um pacote no painel." : m === "planilha_invalida" ? "Não consegui ler a planilha. Use CSV ou XLSX com a primeira linha de títulos." : "Não foi possível concluir agora." });
    } finally { setBusy(false); }
  };
  const salvar = () => run(() => api(`/folha/empresas/${eid}/competencias/${comp}`, { method: "PUT", body: JSON.stringify({ lancamentos: lanc }) }), "Lançamentos salvos e folha recalculada.");
  const status = (st: string) => run(() => api(`/folha/empresas/${eid}/competencias/${comp}/status?status=${st}`, { method: "POST" }), st === "aberta" ? "Folha reaberta." : "Situação atualizada.");
  const importar = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["text/csv", "text/comma-separated-values", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy(true); setMsg(null);
    try {
      const res: any = await uploadForm(`${API_URL}/api/folha/empresas/${eid}/importar`, { fields: { competencia: comp }, files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined } },
        headers: { Authorization: `Bearer ${(await getToken()) || ""}` } });
      const j = typeof res?.json === "function" ? await res.json() : res;
      setMsg({ ok: !j?.detail, t: j?.detail ? "Não consegui ler a planilha. Use CSV ou XLSX com a primeira linha de títulos." : `Planilha importada: ${j.criados} novos, ${j.atualizados} atualizados${j.erros?.length ? ` · ${j.erros.length} linha(s) com erro: ${j.erros.slice(0, 3).join("; ")}` : ""}.` });
      load();
    } catch { setMsg({ ok: false, t: "Não foi possível enviar a planilha." }); } finally { setBusy(false); }
  };
  const verRecibo = () => api<any>(`/folha/empresas/${eid}/competencias/${comp}/envio`).then((r) => setRecibo(r.destinos)).catch(() => setRecibo([]));
  const abrir = async (path: string) => Linking.openURL(`${API_URL}/api${path}${path.includes("?") ? "&" : "?"}token=${encodeURIComponent((await getToken()) || "")}`);
  const enviar = () => run(() => api(`/folha/empresas/${eid}/competencias/${comp}/enviar`, { method: "POST", body: JSON.stringify({ email: envEmail?.trim() || null, funcionarios: envFunc }) }), "Enviado ao cliente por e-mail.");
  const usarAnterior = () => { const n: Record<string, any> = { ...lanc }; Object.entries(d?.sugestao || {}).forEach(([fid, v]: any) => { n[fid] = { ...v, ...(lanc[fid] || {}) }; }); setLanc(n); setMsg({ ok: true, t: "Valores do mês anterior preenchidos. Confira e salve." }); };
  const salvarFunc = () => run(async () => {
    const b = { ...novo, email: novo.email?.trim() || null, ferias_quitadas_ate: ymd(novo.ferias_quitadas_ate || ""), salario: parseNum(novo.salario), dependentes: Number(novo.dependentes) || 0, cpf: novo.cpf || null, cargo: novo.cargo || null,
      admissao: /^\d{2}\/\d{2}\/\d{4}$/.test(novo.admissao) ? novo.admissao.split("/").reverse().join("-") : novo.admissao,
      pix_chave: novo.pix_chave?.trim() || null, pix_tipo: tipoPix(novo.pix_chave || ""), telefone: String(novo.telefone || "").replace(/\D/g, "") || null,
      va: !!novo.va, va_modo: novo.va_modo || "mensal", va_valor: parseNum(novo.va_valor), va_desconto_pct: Math.min(20, parseNum(novo.va_desconto_pct)) };
    await api(`/folha/empresas/${eid}/funcionarios${novo.func_id ? `/${novo.func_id}` : ""}`, { method: novo.func_id ? "PUT" : "POST", body: JSON.stringify(b) });
    setNovo(null);
  }, "Funcionário salvo.");
  const doc = async (tipo: string) => Linking.openURL(`${API_URL}/api/folha/empresas/${eid}/competencias/${comp}/pdf/${tipo}?token=${encodeURIComponent((await getToken()) || "")}`);
  const aberta = d?.status === "aberta";
  const calc = d?.calculo;
  const [stT, stC] = ST_FOLHA[d?.status] || ST_FOLHA.aberta;
  const sug = d?.sugestao || {};
  const temSug = aberta && Object.keys(sug).length > 0;
  const ERRO_ENVIO: Record<string, string> = { empresa_sem_email: "Informe o e-mail da empresa.", feche_antes_de_enviar: "Feche a folha antes de enviar.", email_nao_enviado: "O e-mail não saiu agora. Tente de novo." };
  if (bloq) return (
    <View style={s.root}>
      <ScreenHeader title="Folha de pagamento" />
      <View style={[s.scroll, s.card]} testID="folha-bloq"><Text style={s.t}>Folha de pagamento é um adicional da Assinatura</Text><Text style={s.small}>R$ 49,90 por mês: empresas e funcionários sem limite, documentos para a Receita e o contábil e envio ao cliente.</Text>
        {compraNoApp() ? <Pressable testID="folha-bloq-planos" onPress={() => router.push("/planos" as any)} style={s.cta}><Text style={s.ctaT}>Ver planos e adicionar</Text></Pressable> : null}</View>
    </View>
  );
  return (
    <View style={s.root}>
      <ScreenHeader title={soPonto ? `Ponto · ${d?.empresa?.razao || "empresa"}` : d?.empresa?.razao || "Folha da empresa"} />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <View style={[s.row, { alignItems: "center", justifyContent: "center" }]}>
          <Pressable testID="folha-comp-ant" onPress={() => mover(-1)} style={s.chip} accessibilityLabel="Mês anterior"><Text style={s.chipT}>‹</Text></Pressable>
          <Text style={s.h} testID="folha-comp">{comp.slice(5)}/{comp.slice(0, 4)}</Text>
          <Pressable testID="folha-comp-prox" onPress={() => mover(1)} style={s.chip} accessibilityLabel="Próximo mês"><Text style={s.chipT}>›</Text></Pressable>
        </View>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : soPonto ? (<>
          <PresencaPainel eid={String(eid)} />
          <PontoEmpresa eid={String(eid)} comp={comp} abrir={abrir} onLancado={load} />
          <Pressable testID="folha-ver-completa" onPress={() => router.replace(`/folha/${eid}` as any)} style={s.ghost} accessibilityRole="button"><Text style={s.ghostT}>Ver a folha de pagamento completa</Text></Pressable>
        </>) : (<>
          <SaldoMotor funcao="folha-fechar" versao={d?.status === "fechada" ? 1 : 0} />
          <FolhaPagAuto eid={String(eid)} empresa={d.empresa} />
          <PortalPedidos eid={String(eid)} />
          <PresencaPainel eid={String(eid)} />
          <PlrEmpresa eid={String(eid)} />
          <ConviteFuncionarios eid={String(eid)} />
          <PontoEmpresa eid={String(eid)} comp={comp} abrir={abrir} onLancado={load} />
          <RpaEmpresa eid={String(eid)} comp={comp} abrir={abrir} />
          <PppEmpresa eid={String(eid)} empresa={d.empresa} onChange={load} />
          <View style={s.card} testID="folha-status">
            <Text style={[s.t, { color: (colors as any)[stC] }]}>Situação: {stT}</Text>
            {calc ? (
              <View style={s.tiles} testID="folha-totais">
                {[["Funcionários", String(calc.totais.funcionarios)], ["Salário bruto", brl(calc.totais.bruto)], ["Líquido a pagar", brl(calc.totais.liquido)], ["DCTFWeb (INSS + IRRF)", brl(calc.totais.dctfweb)], ["FGTS", brl(calc.totais.fgts)]].map(([k, v]) => (
                  <View key={k} style={s.tile}><Text style={s.tileL}>{k}</Text><Text style={s.tileV}>{v}</Text></View>
                ))}
              </View>
            ) : null}
            {d.copiado_de && aberta ? <Text style={s.small} testID="folha-copiado">Mês aberto com os valores fixos de {d.copiado_de.slice(5)}/{d.copiado_de.slice(0, 4)} (outros proventos e descontos, insalubridade e periculosidade).</Text> : null}
            {calc?.nota ? <Text style={s.small}>{calc.nota}</Text> : null}
            <View style={s.row}>
              {PROX[d.status] ? <Pressable testID={`folha-st-${PROX[d.status][0]}`} disabled={busy} onPress={() => status(PROX[d.status][0])} style={s.cta}><Text style={s.ctaT}>{PROX[d.status][1]}</Text></Pressable> : null}
              {!aberta ? <Pressable testID="folha-st-reabrir" disabled={busy} onPress={() => status("aberta")} style={s.ghost}><Text style={s.ghostT}>Reabrir</Text></Pressable> : null}
            </View>
            {d.status === "conferida" ? <Text style={s.small}>Ao fechar, o cálculo fica congelado e você pode enviar ao cliente.</Text> : null}
          </View>
          <View style={s.card} testID="folha-docs">
            <Text style={s.t}>Documentos do mês</Text>
            <View style={s.row}>
              {DOCS.map(([k, t]) => (
                <Pressable key={k} testID={`folha-pdf-${k}`} onPress={() => doc(k)} style={s.chip}><Text style={s.chipT}>{t}</Text></Pressable>
              ))}
            </View>
            {calc?.guias?.map((g: any) => <Text key={g.guia} style={s.small}>• {g.guia}: {brl(g.valor)} até {g.vencimento.split("-").reverse().join("/")}</Text>)}
            <Text style={s.small}>Receita Federal: valores por código para conferir a DCTFWeb e o DARF. Contábil: lançamentos do livro Diário com provisões de férias e 13º, em PDF ou CSV para importar.</Text>
          </View>
          <EsocialInss eid={eid as string} comp={comp} />
          <InformesCard eid={eid as string} ano={Number(comp.slice(0, 4)) - (comp.slice(5) === "12" ? 0 : 1)} />
          <PlanoContas eid={eid as string} />
          {d.status === "fechada" || d.status === "guias_pagas" ? (
            <View style={s.card} testID="folha-envio">
              <Text style={s.t}>Enviar ao cliente</Text>
              <Text style={s.small}>A empresa recebe por e-mail o resumo, os holerites, as guias, os valores da Receita e os lançamentos contábeis. Os links valem por 60 dias.</Text>
              <Text style={s.lbl}>E-mail da empresa</Text>
              <TextInput testID="folha-envio-email" value={envEmail || ""} onChangeText={setEnvEmail} style={s.input} keyboardType="email-address" autoCapitalize="none" placeholder="financeiro@empresa.com.br" />
              <Pressable testID="folha-envio-func" onPress={() => setEnvFunc(!envFunc)} style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 }} accessibilityRole="checkbox" accessibilityState={{ checked: envFunc }}>
                <View style={[s.chk, envFunc && s.chkOn]}>{envFunc ? <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>✓</Text> : null}</View>
                <Text style={[s.small, { flex: 1, color: colors.onSurface }]}>Mandar também o holerite a cada funcionário com e-mail</Text>
              </Pressable>
              <Pressable testID="folha-envio-enviar" disabled={busy} onPress={enviar} style={s.cta}>
                <Text style={s.ctaT}>Enviar por e-mail</Text>
              </Pressable>
              {d.envio ? <Pressable testID="folha-recibo" onPress={verRecibo} style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>Ver quem abriu os documentos</Text></Pressable> : null}
              {recibo ? (recibo.length ? recibo.map((g: any) => (
                <View key={g.destino} style={{ gap: 2 }} testID={`folha-recibo-${g.destino}`}>
                  <Text style={[s.small, { color: colors.onSurface, fontWeight: "700" }]}>{g.nome ? `${g.nome} · ` : ""}{g.destino}</Text>
                  {g.docs.map((x: any) => <Text key={x.tipo} style={[s.small, { color: x.aberto_em ? colors.success : colors.muted }]}>• {x.nome}: {x.aberto_em ? `aberto em ${new Date(x.aberto_em).toLocaleString("pt-BR")}${x.aberturas > 1 ? ` (${x.aberturas} vezes)` : ""}` : "ainda não aberto"}</Text>)}
                </View>
              )) : <Text style={s.small}>Nenhum envio registrado.</Text>) : null}
              {d.envio ? <Text style={s.small} testID="folha-envio-ultimo">Último envio: {new Date(d.envio.em).toLocaleString("pt-BR")} para {d.envio.para}{d.envio.funcionarios ? ` e ${d.envio.funcionarios} funcionário(s)` : ""}{d.envio.falhas ? ` · ${d.envio.falhas} e-mail(s) de funcionário não saíram; envie de novo` : ""}.</Text> : null}
            </View>
          ) : null}
          <View style={[s.row, { justifyContent: "space-between", alignItems: "center" }]}>
            <Text style={s.h}>Funcionários</Text>
            <View style={[s.row, { flexShrink: 1 }]}>
              {aberta ? <Pressable testID="folha-modelo" onPress={() => abrir("/folha/modelo-planilha")} style={s.chip}><Text style={s.chipT}>Baixar planilha modelo</Text></Pressable> : null}
              {aberta ? <Pressable testID="folha-importar" disabled={busy} onPress={importar} style={s.chip}><Text style={s.chipT}>Importar planilha</Text></Pressable> : null}
              <Pressable testID="folha-func-novo" onPress={() => setNovo({ ...VAZIO })} style={s.chip}><Text style={s.chipT}>+ Funcionário</Text></Pressable>
            </View>
          </View>
          {temSug ? <Pressable testID="folha-usar-anterior" disabled={busy} onPress={usarAnterior} style={[s.ghost, { alignSelf: "flex-start" }]}><Text style={s.ghostT}>Usar valores de {d.comp_anterior.slice(5)}/{d.comp_anterior.slice(0, 4)}</Text></Pressable> : null}
          {aberta ? <Text style={s.small}>Planilha: colunas nome, cpf, cargo, admissao, salario, dependentes, vt, he50, he100, faltas, noturno, outros_proventos, outros_descontos.</Text> : null}
          {novo ? (
            <View style={s.card} testID="folha-func-form">
              {[["nome", "Nome"], ["cpf", "CPF"], ["cargo", "Cargo"], ["admissao", "Admissão (dd/mm/aaaa)"], ["salario", "Salário (R$)"], ["dependentes", "Dependentes para IR"], ["email", "E-mail (recebe o holerite)"], ["pix_chave", "Chave Pix para receber o salário (CPF, e-mail, celular ou aleatória)"], ["telefone", "WhatsApp com DDD (recebe o contracheque quando o salário for pago)"], ["ferias_quitadas_ate", "Férias concedidas até o período que termina em (dd/mm/aaaa, opcional)"]].map(([k, t]) => (
                <View key={k}><Text style={s.lbl}>{t}</Text><TextInput testID={`folha-func-${k}`} value={String(novo[k] ?? "")} onChangeText={(v) => setNovo({ ...novo, [k]: v })} style={s.input}
                  keyboardType={["salario", "dependentes", "cpf"].includes(k) ? "numeric" : k === "email" ? "email-address" : k === "telefone" ? "phone-pad" : "default"} autoCapitalize={k === "email" ? "none" : "sentences"} /></View>
              ))}
              <Pressable testID="folha-func-vt" onPress={() => setNovo({ ...novo, vt: !novo.vt })} style={[s.chip, novo.vt && s.chipOn, { alignSelf: "flex-start", marginTop: spacing.sm }]} accessibilityRole="checkbox" accessibilityState={{ checked: !!novo.vt }}>
                <Text style={[s.chipT, novo.vt && { color: colors.onBrandPrimary }]}>Vale-transporte (desconto de 6%)</Text>
              </Pressable>
              <Pressable testID="folha-func-va" onPress={() => setNovo({ ...novo, va: !novo.va })} style={[s.chip, novo.va && s.chipOn, { alignSelf: "flex-start", marginTop: spacing.sm }]} accessibilityRole="checkbox" accessibilityState={{ checked: !!novo.va }}>
                <Text style={[s.chipT, novo.va && { color: colors.onBrandPrimary }]}>Vale-alimentação</Text>
              </Pressable>
              {novo.va ? (
                <View style={{ gap: spacing.xs }} testID="folha-func-va-campos">
                  <View style={{ flexDirection: "row", gap: spacing.xs, flexWrap: "wrap" }}>
                    {([["mensal", "Valor por mês"], ["diario", "Valor por dia trabalhado"]] as const).map(([k, t]) => (
                      <Pressable key={k} testID={`folha-func-va-${k}`} onPress={() => setNovo({ ...novo, va_modo: k })} style={[s.chip, (novo.va_modo || "mensal") === k && s.chipOn]}>
                        <Text style={[s.chipT, (novo.va_modo || "mensal") === k && { color: colors.onBrandPrimary }]}>{t}</Text>
                      </Pressable>
                    ))}
                  </View>
                  <Text style={s.lbl}>{novo.va_modo === "diario" ? "Valor por dia (R$) — usa os dias úteis menos as faltas" : "Valor no mês (R$)"}</Text>
                  <TextInput testID="folha-func-va_valor" value={String(novo.va_valor ?? "")} onChangeText={(v) => setNovo({ ...novo, va_valor: v })} style={s.input} keyboardType="decimal-pad" />
                  <Text style={s.lbl}>Desconto do funcionário na folha (%, no máximo 20%)</Text>
                  <TextInput testID="folha-func-va_desconto_pct" value={String(novo.va_desconto_pct ?? "")} onChangeText={(v) => setNovo({ ...novo, va_desconto_pct: v.replace(/[^\d,.]/g, "") })} style={s.input} keyboardType="decimal-pad" />
                  {Number(String(novo.va_desconto_pct || "0").replace(",", ".")) > 20 ? <Text style={[s.lbl, { color: colors.error }]}>O desconto do vale-alimentação (PAT) é limitado a 20%: será salvo 20%.</Text> : null}
                </View>
              ) : null}
              <View style={{ gap: spacing.xs, alignItems: "center" }}>
                <BotaoAcao testID="folha-func-salvar" disabled={busy} onPress={salvarFunc} icon="content-save-outline" title="Salvar funcionário" />
                <Pressable testID="folha-func-cancelar" onPress={() => setNovo(null)} style={s.ghost}><Text style={s.ghostT}>Cancelar</Text></Pressable>
              </View>
            </View>
          ) : null}
          {msg ? <Text testID="folha-msg" style={[s.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
          {d.funcionarios.map((f: any) => {
            const l = calc?.linhas?.find((x: any) => x.func_id === f.func_id);
            const v = lanc[f.func_id] || {};
            const sv = sug[f.func_id] || {};
            return (
              <View key={f.func_id} style={s.card} testID={`folha-func-${f.func_id}`}>
                <Pressable testID={`folha-func-nome-${f.func_id}`} onPress={() => setAberto(aberto === f.func_id ? null : f.func_id)} accessibilityRole="button">
                  <Text style={s.t}>{f.nome}{f.demissao ? " (desligado)" : ""}{l?.afastado ? " · afastado pelo INSS" : ""}</Text>
                  <Text style={s.small}>{f.cargo || "—"} · salário {brl(f.salario)}{f.email ? ` · ${f.email}` : ""}</Text>
                  {l ? (
                    <View style={s.tiles}>
                      {[["Bruto", l.bruto], ["INSS", l.inss], ["IRRF", l.irrf], ["FGTS", l.fgts], ["Líquido", l.liquido]].map(([k, x]) => (
                        <View key={k as string} style={s.tileS}><Text style={s.tileL}>{k}</Text><Text style={[s.tileV, { fontSize: 15 }]}>{brl(x as number)}</Text></View>
                      ))}
                    </View>
                  ) : null}
                </Pressable>
                {aberta ? (
                  <View style={s.row}>
                    {CAMPOS.map(([k, t]) => (
                      <View key={k} style={{ width: 140 }}>
                        <Text style={s.small}>{t}</Text>
                        <TextInput testID={`folha-lanc-${f.func_id}-${k}`} value={v[k] != null ? String(v[k]).replace(".", ",") : ""} keyboardType="decimal-pad" style={s.input}
                          placeholder={sv[k] != null ? `último: ${String(sv[k]).replace(".", ",")}` : "0"} placeholderTextColor={colors.muted}
                          onChangeText={(x) => setLanc({ ...lanc, [f.func_id]: { ...v, [k]: x === "" ? undefined : x } })} />
                      </View>
                    ))}
                  </View>
                ) : null}
                {aberto === f.func_id ? (<>
                  <Pressable testID={`folha-func-editar-${f.func_id}`} onPress={() => setNovo({ ...f, salario: String(f.salario), dependentes: String(f.dependentes || 0), email: f.email || "", ferias_quitadas_ate: dmy(f.ferias_quitadas_ate || "") })} style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>Editar cadastro</Text></Pressable>
                  <FuncDocs eid={eid as string} f={f} onChange={load} />
                  <FuncJornadaPpp eid={eid as string} f={f} abrir={abrir} onChange={load} />
                </>) : <Text style={s.small}>Toque no nome para férias, 13º, rescisão, jornada do ponto, PPP e editar.</Text>}
              </View>
            );
          })}
          {aberta && d.funcionarios.length ? <BotaoAcao testID="folha-salvar" disabled={busy} onPress={salvar} icon="content-save-outline" title="Salvar lançamentos e recalcular" /> : null}
        </>)}
      </ScrollView>
    </View>
  );
}
