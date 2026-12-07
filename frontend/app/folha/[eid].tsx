import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { useFocusEffect, useLocalSearchParams } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import * as DocumentPicker from "expo-document-picker";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { s, ST_FOLHA } from "./index";
import { FuncDocs } from "@/src/components/folha/FuncDocs";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
const CAMPOS: [string, string][] = [["he50", "HE 50% (h)"], ["he100", "HE 100% (h)"], ["faltas_dias", "Faltas (dias)"], ["noturno_horas", "Noturno (h)"], ["outros_proventos", "Outros proventos R$"], ["outros_descontos", "Outros descontos R$"]];
const PROX: Record<string, [string, string]> = { aberta: ["conferida", "Marcar como conferida"], conferida: ["fechada", "Fechar a folha"], fechada: ["guias_pagas", "Marcar guias pagas"] };
const VAZIO = { nome: "", cpf: "", cargo: "", admissao: "", salario: "", dependentes: "0", vt: false };

/** Folha de uma empresa: funcionários, lançamentos do mês ou planilha, cálculo, documentos e acompanhamento. */
export default function FolhaEmpresa() {
  const insets = useSafeAreaInsets();
  const { eid } = useLocalSearchParams<{ eid: string }>();
  const [comp, setComp] = useState(mesAtual());
  const [d, setD] = useState<any>(null);
  const [lanc, setLanc] = useState<Record<string, any>>({});
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [novo, setNovo] = useState<any>(null);
  const [aberto, setAberto] = useState<string | null>(null);
  const load = useCallback(() => {
    api<any>(`/folha/empresas/${eid}/competencias/${comp}`).then((r) => { setD(r); setLanc(r.lancamentos || {}); }).catch(() => setMsg({ ok: false, t: "Não foi possível carregar a folha." }));
  }, [eid, comp]);
  useFocusEffect(load);
  const mover = (n: number) => { const [y, m] = comp.split("-").map(Number); const x = new Date(y, m - 1 + n, 1); setComp(`${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`); setD(null); };
  const run = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg({ ok: true, t: ok }); load(); } catch (e: any) {
      const m = String(e?.message || "");
      if (["competencia_conferida", "competencia_fechada", "ordem_de_status"].includes(m)) load();  // mostra a situação real e o botão Reabrir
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
  const salvarFunc = () => run(async () => {
    const b = { ...novo, salario: Number(String(novo.salario).replace(/\./g, "").replace(",", ".")), dependentes: Number(novo.dependentes) || 0, cpf: novo.cpf || null, cargo: novo.cargo || null,
      admissao: /^\d{2}\/\d{2}\/\d{4}$/.test(novo.admissao) ? novo.admissao.split("/").reverse().join("-") : novo.admissao };
    await api(`/folha/empresas/${eid}/funcionarios${novo.func_id ? `/${novo.func_id}` : ""}`, { method: novo.func_id ? "PUT" : "POST", body: JSON.stringify(b) });
    setNovo(null);
  }, "Funcionário salvo.");
  const doc = async (tipo: string) => Linking.openURL(`${API_URL}/api/folha/empresas/${eid}/competencias/${comp}/pdf/${tipo}?token=${encodeURIComponent((await getToken()) || "")}`);
  const aberta = d?.status === "aberta";
  const calc = d?.calculo;
  const [stT, stC] = ST_FOLHA[d?.status] || ST_FOLHA.aberta;
  return (
    <View style={s.root}>
      <ScreenHeader title={d?.empresa?.razao || "Folha da empresa"} />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <View style={[s.row, { alignItems: "center", justifyContent: "center" }]}>
          <Pressable testID="folha-comp-ant" onPress={() => mover(-1)} style={s.chip} accessibilityLabel="Mês anterior"><Text style={s.chipT}>‹</Text></Pressable>
          <Text style={s.h} testID="folha-comp">{comp.slice(5)}/{comp.slice(0, 4)}</Text>
          <Pressable testID="folha-comp-prox" onPress={() => mover(1)} style={s.chip} accessibilityLabel="Próximo mês"><Text style={s.chipT}>›</Text></Pressable>
        </View>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="folha-status">
            <Text style={[s.t, { color: (colors as any)[stC] }]}>Situação: {stT}</Text>
            {calc ? <Text style={s.small}>{calc.totais.funcionarios} funcionários · bruto {brl(calc.totais.bruto)} · líquido {brl(calc.totais.liquido)} · FGTS {brl(calc.totais.fgts)} · DCTFWeb {brl(calc.totais.dctfweb)}</Text> : null}
            {calc?.nota ? <Text style={s.small}>{calc.nota}</Text> : null}
            <View style={s.row}>
              {PROX[d.status] ? <Pressable testID={`folha-st-${PROX[d.status][0]}`} disabled={busy} onPress={() => status(PROX[d.status][0])} style={s.cta}><Text style={s.ctaT}>{PROX[d.status][1]}</Text></Pressable> : null}
              {!aberta ? <Pressable testID="folha-st-reabrir" disabled={busy} onPress={() => status("aberta")} style={s.ghost}><Text style={s.ghostT}>Reabrir</Text></Pressable> : null}
            </View>
            {d.status === "conferida" ? <Text style={s.small}>Ao fechar, o cálculo fica congelado e conta 1 uso do plano.</Text> : null}
          </View>
          <View style={s.card} testID="folha-docs">
            <Text style={s.t}>Documentos do mês</Text>
            <View style={s.row}>
              {[["holerites", "Holerites"], ["resumo", "Resumo da folha"], ["guias", "Guias e valores"]].map(([k, t]) => (
                <Pressable key={k} testID={`folha-pdf-${k}`} onPress={() => doc(k)} style={s.chip}><Text style={s.chipT}>{t}</Text></Pressable>
              ))}
            </View>
            {calc?.guias?.map((g: any) => <Text key={g.guia} style={s.small}>• {g.guia}: {brl(g.valor)} até {g.vencimento.split("-").reverse().join("/")}</Text>)}
          </View>
          <View style={[s.row, { justifyContent: "space-between", alignItems: "center" }]}>
            <Text style={s.h}>Funcionários</Text>
            <View style={s.row}>
              {aberta ? <Pressable testID="folha-importar" disabled={busy} onPress={importar} style={s.chip}><Text style={s.chipT}>Importar planilha</Text></Pressable> : null}
              <Pressable testID="folha-func-novo" onPress={() => setNovo({ ...VAZIO })} style={s.chip}><Text style={s.chipT}>+ Funcionário</Text></Pressable>
            </View>
          </View>
          {aberta ? <Text style={s.small}>Planilha: colunas nome, cpf, cargo, admissao, salario, dependentes, vt, he50, he100, faltas, noturno, outros_proventos, outros_descontos.</Text> : null}
          {novo ? (
            <View style={s.card} testID="folha-func-form">
              {[["nome", "Nome"], ["cpf", "CPF"], ["cargo", "Cargo"], ["admissao", "Admissão (dd/mm/aaaa)"], ["salario", "Salário (R$)"], ["dependentes", "Dependentes para IR"]].map(([k, t]) => (
                <View key={k}><Text style={s.lbl}>{t}</Text><TextInput testID={`folha-func-${k}`} value={String(novo[k] ?? "")} onChangeText={(v) => setNovo({ ...novo, [k]: v })} style={s.input}
                  keyboardType={["salario", "dependentes", "cpf"].includes(k) ? "numeric" : "default"} /></View>
              ))}
              <Pressable testID="folha-func-vt" onPress={() => setNovo({ ...novo, vt: !novo.vt })} style={[s.chip, novo.vt && s.chipOn, { alignSelf: "flex-start", marginTop: spacing.sm }]} accessibilityRole="checkbox" accessibilityState={{ checked: !!novo.vt }}>
                <Text style={[s.chipT, novo.vt && { color: colors.onBrandPrimary }]}>Vale-transporte (desconto de 6%)</Text>
              </Pressable>
              <View style={s.row}>
                <Pressable testID="folha-func-salvar" disabled={busy} onPress={salvarFunc} style={s.cta}><Text style={s.ctaT}>Salvar funcionário</Text></Pressable>
                <Pressable testID="folha-func-cancelar" onPress={() => setNovo(null)} style={s.ghost}><Text style={s.ghostT}>Cancelar</Text></Pressable>
              </View>
            </View>
          ) : null}
          {msg ? <Text testID="folha-msg" style={[s.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
          {d.funcionarios.map((f: any) => {
            const l = calc?.linhas?.find((x: any) => x.func_id === f.func_id);
            const v = lanc[f.func_id] || {};
            return (
              <View key={f.func_id} style={s.card} testID={`folha-func-${f.func_id}`}>
                <Pressable onPress={() => setAberto(aberto === f.func_id ? null : f.func_id)} accessibilityRole="button">
                  <Text style={s.t}>{f.nome}{f.demissao ? " (desligado)" : ""}</Text>
                  <Text style={s.small}>{f.cargo || "—"} · salário {brl(f.salario)}{l ? ` · líquido ${brl(l.liquido)} (INSS ${brl(l.inss)}, IRRF ${brl(l.irrf)})` : ""}</Text>
                </Pressable>
                {aberta ? (
                  <View style={s.row}>
                    {CAMPOS.map(([k, t]) => (
                      <View key={k} style={{ width: 140 }}>
                        <Text style={s.small}>{t}</Text>
                        <TextInput testID={`folha-lanc-${f.func_id}-${k}`} value={v[k] != null ? String(v[k]).replace(".", ",") : ""} keyboardType="decimal-pad" style={s.input}
                          onChangeText={(x) => setLanc({ ...lanc, [f.func_id]: { ...v, [k]: x === "" ? undefined : x } })} />
                      </View>
                    ))}
                  </View>
                ) : null}
                {aberto === f.func_id ? (<>
                  <Pressable testID={`folha-func-editar-${f.func_id}`} onPress={() => setNovo({ ...f, salario: String(f.salario), dependentes: String(f.dependentes || 0) })} style={[s.chip, { alignSelf: "flex-start" }]}><Text style={s.chipT}>Editar cadastro</Text></Pressable>
                  <FuncDocs eid={eid as string} f={f} onChange={load} />
                </>) : <Text style={s.small}>Toque no nome para férias, 13º, rescisão e editar.</Text>}
              </View>
            );
          })}
          {aberta && d.funcionarios.length ? <Pressable testID="folha-salvar" disabled={busy} onPress={salvar} style={s.cta}><Text style={s.ctaT}>Salvar lançamentos e recalcular</Text></Pressable> : null}
        </>)}
      </ScrollView>
    </View>
  );
}
