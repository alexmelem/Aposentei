import { LinearGradient } from "expo-linear-gradient";
import { RelatorioTopo, SecaoCard } from "@/src/components/servico/RelatorioTopo";
import { AppLinks, APP_DO_DOC } from "@/src/components/servico/AppLinks";
import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { API_URL, api, getToken } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { useRouter } from "expo-router";
import { SaldoLeituras } from "@/src/components/servico/SaldoLeituras";
import { uploadForm } from "@/src/utils/upload";
import { CampoForm, DO_DOC, type Campo } from "./CampoForm";
import { ConferenciaGuiada } from "./ConferenciaGuiada";
import { ComparaCnis } from "./ComparaCnis";
import { GraficoRegras } from "./GraficoRegras";
import { GraficoCumprimento } from "./GraficoCumprimento";
import { RegrasAnalise } from "./RegrasAnalise";

import { PlanejamentoExtras } from "./PlanejamentoExtras";
import { PassosMarcaveis } from "./PassosMarcaveis";
import { Recolhivel } from "./Recolhivel";
import { AssistenteContabil } from "./AssistenteContabil";

// mesmas regras do cálculo (motores.py): enquadramento pela função até 28/04/1995; depois, risco provável que pede o PPP
const ESP_ENQ = /motorista de (onibus|ônibus|caminh|carreta)|cobrador de (onibus|ônibus)|tratorista|vigilante|vigia|guarda|enfermeir|auxiliar de enfermagem|t[eé]cnic[oa] de enfermagem|m[eé]dic|dentista|odont|eletricista|soldador|forneiro|fundidor|metal[uú]rgic|mineiro|minera[cç]|qu[ií]mic|laboratorista|bombeiro|aeronauta|piloto|comiss[aá]ri[oa] de bordo|telefonista|torneiro|pintor a pistola|jateador/i;
const antesDe95 = (d: string) => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(d.trim()); return !!m && `${m[3]}${m[2]}${m[1]}` <= "19950428"; };
const ESP_RISCO = new RegExp(ESP_ENQ.source + "|motorista|frentista|mec[aâ]nic|pintor|caldeir|serralheir|marcene|operador de (m[aá]quina|empilhadeira|caldeira|prensa)|prensista|produ[cç][aã]o|hospital|laborat|coletor|gari|agente de sa[uú]de|radiolog|raio|frigor[ií]fic|a[cç]ougue|galvan|petroqu|refinaria|usina", "i");

type Props = { slug: string; base: "/motores" | "/office/motores"; caseId?: string; clienteId?: string; testID?: string; onResultado?: () => void; inicial?: Record<string, string> | null };
const NIVEL: Record<string, { icon: string; cor: string }> = {
  ok: { icon: "check-circle", cor: colors.success }, alerta: { icon: "alert", cor: colors.warning }, erro: { icon: "close-circle", cor: colors.error } };

/** Motor do serviço: formulário (à mão ou lido do documento), resultado com achados, tabela, passo a passo e PDF. */
// campos que o servidor sabe preencher: índices oficiais, Tempo de contribuição e Salários do caso
const AUTO_CAMPOS = ["multa", "juros", "media_atual", "media_80", "nascimento", "sexo", "tempo_anos", "tempo_meses", "tempo_1998_anos", "tempo_2019_anos", "tempo_especial_anos",
  "tempo_magisterio_anos", "tempo_pcd_anos", "tempo_rural_anos", "grau_deficiencia", "salario_medio", "media_calculada"];

export function MotorServico({ slug, base, caseId, clienteId, testID = "motor", onResultado, inicial }: Props) {
  const router = useRouter();
  const [esq, setEsq] = useState<any>(null);
  const [como, setComo] = useState<string | null>(null);  // guia "como conseguir" aberto (um por vez)
  const [dados, setDados] = useState<Record<string, string>>({});
  const [linhas, setLinhas] = useState<Record<string, string>[]>([{}]);
  const [res, setRes] = useState<any>(null);
  const [conf, setConf] = useState<any>(null);
  const [lidos, setLidos] = useState<{ campos: string[]; linhas: number; v: number }>({ campos: [], linhas: 0, v: 0 });  // o que veio da leitura, para a conferência guiada
  const [busy, setBusy] = useState<"" | "calc" | "ler">("");
  const consumidor = base === "/motores";
  const [err, setErr] = useState<string | null>(null);
  const [cq, setCq] = useState<any>(null);  // consulta em andamento (arquivos guardados)
  const [sug, setSug] = useState<Record<string, string>>({});  // fonte do que foi preenchido sozinho (índices oficiais pela data do evento)
  const autoV = useRef<Record<string, string>>({});
  const chaveSug = ["valor_principal", "data_ciencia", "competencia_final", "tipo_multa"].map((k) => dados[k] || "").join("|");
  useEffect(() => {
    if (!esq || !((esq.campos || []).some((c: any) => AUTO_CAMPOS.includes(c.id)) || slug === "restituicao-teto")) return;
    let vivo = true;
    const t = setTimeout(() => {
      api<{ valores: Record<string, string>; fontes: Record<string, string>; linhas?: Record<string, string>[] }>(`/motores/${slug}/sugerir`, { method: "POST", body: JSON.stringify({ dados, caso_id: base === "/office/motores" ? caseId || "" : "meu-caso" }) }).then((r) => {
        if (!vivo) return;
        if (r.linhas?.length) setLinhas((ls) => (ls.length <= 1 && !Object.values(ls[0] || {}).some((x) => String(x || "").trim()) ? r.linhas! : ls));  // só preenche tabela vazia
        setDados((d) => {
          const novos: Record<string, string> = {};
          for (const [k, v] of Object.entries(r.valores || {})) {
            if (!String(d[k] ?? "").trim() || d[k] === autoV.current[k]) { if (d[k] !== v) novos[k] = v; autoV.current[k] = v; }  // o que a pessoa digitou fica
          }
          for (const k of Object.keys(autoV.current)) {  // deixou de valer (ex.: multa isolada, ciência antes do vencimento): limpa o automático
            if (!(k in (r.valores || {})) && d[k] === autoV.current[k]) { novos[k] = ""; delete autoV.current[k]; }
          }
          const fin = { ...d, ...novos };  // o aviso só cita o que continua automático
          queueMicrotask(() => setSug(Object.fromEntries(Object.entries(r.fontes || {}).filter(([k]) => k === "linhas" || fin[k] === autoV.current[k]))));
          return Object.keys(novos).length ? { ...d, ...novos } : d;
        });
      }).catch(() => {});
    }, 500);
    return () => { vivo = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [esq, slug, chaveSug]);

  useEffect(() => {
    api<any>(`/motores/${slug}/esquema`).then(setEsq).catch(() => setEsq(false));
    const rotaCq = consumidor ? `/consultas/servico/${slug}` : `/office/consultas/servico/${slug}?case_id=${encodeURIComponent(caseId || "")}`;
    const cqP = api<any>(rotaCq).catch(() => ({}));  // a consulta guardada no servidor: arquivos, leitura e resultado não somem ao recarregar
    if (consumidor) Promise.all([api<any>(`/motores/${slug}/ultimo`).catch(() => ({})), cqP]).then(([u, c]) => {
      setCq(c?.consulta_id ? c : null);
      if (u?.rid) {
        const { linhas: ls, ...rest } = u.dados || {};
        setDados(rest); if (ls?.length) setLinhas(ls); setRes({ ...u.resultado, rid: u.rid });
        if (c?.leitura) setConf(c.leitura);
      } else if (c?.leitura) aplicar(c.leitura);
      else auto();  // primeira vez: preenche sozinho com os documentos já enviados
    });
    else cqP.then((c) => {
      setCq(c?.consulta_id ? c : null);
      if (c?.resultado && c?.dados) {
        const { linhas: ls, ...rest } = c.dados;
        if (!rascTem.current) { setDados(rest); if (ls?.length) setLinhas(ls); }  // rascunho já aplicado: não volta ao formulário antigo setRes({ ...c.resultado, rid: c.rid });
        if (c.leitura) setConf(c.leitura);
      } else if (c?.leitura) aplicar(c.leitura);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug, base, caseId]);
  // dez/2026: o que foi digitado fica guardado no caso; ao abrir de novo o mesmo cliente e caso, volta preenchido
  const rascOk = useRef(false);
  const rascTem = useRef(false);
  const rascUrl = !consumidor && caseId ? `/office/cases/${encodeURIComponent(caseId)}/rascunhos/${encodeURIComponent(slug)}` : "";
  useEffect(() => {
    rascOk.current = false; rascTem.current = false; rascUlt.current = "";
    if (!rascUrl) return;
    api<{ dados: { dados?: Record<string, string>; linhas?: Record<string, string>[] } }>(rascUrl).then((r) => {
      const g = r.dados || {};
      if (g.dados && Object.keys(g.dados).length) { rascTem.current = true; setDados((d) => ({ ...d, ...g.dados })); }  // o rascunho é o mais novo: vale sobre o último resultado
      if (g.linhas?.length) setLinhas((ls) => (ls.length <= 1 && !Object.values(ls[0] || {}).some((x) => String(x || "").trim()) ? g.linhas! : ls));
    }).catch(() => {}).finally(() => { rascOk.current = true; });
  }, [rascUrl]);
  const rascUlt = useRef("");
  useEffect(() => {
    if (!rascUrl || !rascOk.current) return;
    const corpo = JSON.stringify({ dados: { dados, linhas } });
    const vazio = !Object.values(dados).some((v) => String(v ?? "").trim()) && !linhas.some((l) => Object.values(l || {}).some((v) => String(v ?? "").trim()));
    if (corpo === rascUlt.current || (vazio && !rascUlt.current)) return;  // não grava formulário vazio nem repete o mesmo
    rascUlt.current = corpo;
    const t = setTimeout(() => { api(rascUrl, { method: "PUT", body: corpo }).catch(() => {}); }, 1200);
    return () => clearTimeout(t);
  }, [rascUrl, dados, linhas]);
  const tirarArq = async (aid: string) => {
    if (!cq) return;
    try { setCq(await api<any>(`${consumidor ? "" : "/office"}/consultas/${cq.consulta_id}/arquivos/${aid}`, { method: "DELETE" })); } catch (e) { setErr(msgErro(e)); }
  };

  useEffect(() => { if (inicial) aplicar({ dados: inicial, tipo_documento: "CNIS da ficha do cliente" }); }, [inicial]);
  const aplicar = (j: any) => {
    const { linhas: ls, ...rest } = j.dados || {};
    setDados((d) => ({ ...d, ...Object.fromEntries(Object.entries(rest).filter(([, v]) => v !== "" && v != null).map(([k, v]) => [k, String(v)])) }));
    if (Array.isArray(ls) && ls.length) setLinhas(ls.map((r: any) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v == null ? "" : String(v)]))));
    setLidos((x) => ({ campos: Object.entries(rest).filter(([, v]) => v !== "" && v != null).map(([k]) => k), linhas: Array.isArray(ls) ? ls.length : 0, v: x.v + 1 }));
    setConf(j);
  };

  const [escolhaInf, setEscolhaInf] = useState<{ itens: { doc_id: string; filename: string; ano: number | null }[]; sel: string[] } | null>(null);
  const auto = async (tentar = false, docsSel: string[] = []) => {
    setBusy("ler"); setErr(null);
    try {
      const q = [tentar ? "tentar=1" : "", docsSel.length ? `docs=${docsSel.join(",")}` : ""].filter(Boolean).join("&");
      const j = await api<any>(`/motores/${slug}/auto${q ? `?${q}` : ""}`, { method: "POST" });
      if (j.escolha?.length) { setEscolhaInf({ itens: j.escolha, sel: j.escolha.slice(0, j.limite || 4).map((x: any) => x.doc_id) }); setErr(`Você enviou ${j.escolha.length} informes de rendimentos: escolha até 4 anos no quadro abaixo, antes de calcular.`); return; }
      setEscolhaInf(null);
      if (j.usados?.length) aplicar(j);
      else if (j.erro) setErr("Não conseguimos ler os seus documentos agora. Toque em \"Usar meus documentos já enviados\" para tentar de novo, envie uma foto mais nítida ou preencha à mão.");
      else setConf({ vazio: true, faltam: j.faltam });
    } catch (e: any) { setErr(msgErro(e, "Não conseguimos ler os seus documentos agora. Envie um arquivo ou preencha à mão.")); } finally { setBusy(""); }
  };

  // pergunta que não se aplica (pela resposta de outra) some do formulário e não vai no cálculo
  // em cadeia: se a pergunta que controla esta também sumiu, esta some junto
  const visivel = (c: any, n = 0): boolean => !c.se || (n < 5 && Object.entries(c.se as Record<string, string[]>).some(([k, vs]) => {
    const pai = (esq?.campos || []).find((x: any) => x.id === k);
    return vs.includes(String(dados[k] ?? "")) && (!pai || visivel(pai, n + 1));
  }));
  const calcular = async () => {
    setBusy("calc"); setErr(null); setRes(null);
    try {
      const vis = Object.fromEntries(Object.entries(dados).filter(([k]) => { const c = (esq?.campos || []).find((x: any) => x.id === k); return !c || visivel(c); }));
      const r = await api<any>(`${base}/${slug}`, { method: "POST", body: JSON.stringify({ dados: { ...vis, ...(esq?.tabela ? { linhas } : {}) }, case_id: caseId || null }) });
      setRes(r); onResultado?.();
    } catch (e: any) { setErr(msgErro(e, "Não foi possível calcular agora.")); } finally { setBusy(""); }
  };

  const ler = async (): Promise<boolean> => {
    setErr(null);
    const p = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true, multiple: true });
    if (p.canceled || !p.assets?.length) return false;
    if (p.assets.length > 6) { setErr("Escolha até 6 arquivos de cada vez."); return false; }
    setBusy("ler");
    try {
      const files = Object.fromEntries(p.assets.map((a, i) => [`file${i}`, { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" }]));
      const r = await uploadForm(`${API_URL}/api${base}/${slug}/ler`, { fields: { case_id: caseId || "" }, files, headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await r.json();
      if (!r.ok) throw new Error(JSON.stringify(j.detail || ""));
      aplicar(j);
      if (j.consulta_id) api<any>(consumidor ? `/consultas/servico/${slug}` : `/office/consultas/servico/${slug}?case_id=${encodeURIComponent(caseId || "")}`).then(setCq).catch(() => setCq((c: any) => ({ ...(c || {}), consulta_id: j.consulta_id, arquivos: j.arquivos })));
      return true;
    } catch (e: any) { setErr(msgErro(e, "Não conseguimos ler o documento. Preencha à mão.")); return false; } finally { setBusy(""); }
  };

  const pdf = async (tipo: "pdf" | "gps" | "docx" = "pdf") => res?.rid && baixarPdf(`${API_URL}/api${base}/resultado/${res.rid}/${tipo}?token=${encodeURIComponent((await getToken()) || "")}`, "Relatório do serviço");

  const campo = (c: Campo, v: string, set: (x: string) => void, key: string, celula = false) => <CampoForm key={key} c={c} v={v} set={set} testID={key} celula={celula} onAuto={busy ? undefined : ler} />;

  if (esq === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (esq === false) return null;
  return (
    <View style={s.root} testID={testID}>
      <PassoBarra passo={res ? 3 : Object.values(dados).some((v) => String(v ?? "").trim()) || linhas.some((l) => Object.values(l).some((v) => String(v ?? "").trim())) ? 2 : 1} testID={`${testID}-passo`} />
      <Text style={s.h1}>{res ? "Resultado pronto" : "Preencher e calcular"}</Text>
      <Text style={s.lead}>{esq.intro}</Text>
      <View style={s.autoBox} testID={`${testID}-auto-box`}>
      <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "center" }}>
        <View style={s.autoIc}><MaterialCommunityIcons name="file-document-multiple-outline" size={26} color={colors.onBrandPrimary} /></View>
        <View style={{ flex: 1 }}>
          <Text style={s.autoT}>Comece por aqui: o app preenche para você</Text>
          <Text style={s.lead}>Envie a foto ou o PDF dos documentos (até 6 de uma vez). O app lê, preenche os campos abaixo e você só confere.</Text>
        </View>
      </View>
      <SaldoLeituras key={`${lidos.v}-${err ? 1 : 0}`} acabou={!!err && /créditos de IA do mês acabaram/.test(err)} escritorio={base.startsWith("/office")} testID={`${testID}-saldo-leituras`} />
      {busy === "ler" ? <View style={s.ach} testID={`${testID}-lendo`}><ActivityIndicator color={colors.brandPrimary} /><Text style={s.small}>Lendo os documentos e preenchendo os campos…</Text></View> : null}
      {consumidor ? (
        <Pressable testID={`${testID}-auto`} onPress={() => auto(true)} disabled={!!busy} style={[s.btn2, s.btnBranco, busy && { opacity: 0.6 }]} accessibilityRole="button">
          <MaterialCommunityIcons name="folder-account-outline" size={24} color={colors.brandPrimary} /><Text style={s.btn2T}>Usar meus documentos já enviados</Text>
        </Pressable>
      ) : null}
      <Pressable testID={`${testID}-ler`} onPress={ler} disabled={!!busy} style={[s.btn, { flexDirection: "row", gap: spacing.xs }, busy && { opacity: 0.6 }]} accessibilityRole="button">
        <MaterialCommunityIcons name="camera-plus-outline" size={24} color={colors.onBrandPrimary} /><Text style={s.btnT}>Enviar documentos para preencher</Text>
      </Pressable>
      <Text style={s.small}>Dica: foto com boa luz, a folha inteira e sem cortes. Não tem o documento agora? Preencha à mão abaixo.</Text>
      {cq?.arquivos?.length ? (
        <View style={s.arqBox} testID={`${testID}-arquivos`}>
          <Text style={s.t}>Documentos desta consulta ({cq.arquivos.length})</Text>
          <Text style={s.small}>Ficam guardados mesmo se atualizar a página. A cada envio, o app lê todos juntos e cruza as informações.</Text>
          {cq.faltam?.length ? <Text style={s.falta} testID={`${testID}-faltam`}>Para o relatório sair completo, falta enviar: {cq.faltam.join(", ")}.</Text> : <Text style={[s.small, { color: colors.success, fontWeight: "700" }]} testID={`${testID}-completo`}>Todos os documentos pedidos foram enviados.</Text>}
          {cq.arquivos.map((a: any) => (
            <View key={a.arq_id} style={s.arqLinha} testID={`${testID}-arq-${a.arq_id}`}>
              <MaterialCommunityIcons name={String(a.content_type).includes("pdf") ? "file-pdf-box" : "file-image-outline"} size={22} color={colors.brandPrimary} />
              <Text style={[s.small, { flex: 1, color: colors.onSurface }]} numberOfLines={1}>{a.nome}</Text>
              <Pressable testID={`${testID}-arq-tirar-${a.arq_id}`} onPress={() => tirarArq(a.arq_id)} style={s.mini} accessibilityLabel={`Tirar ${a.nome}`} accessibilityRole="button">
                <MaterialCommunityIcons name="close" size={20} color={colors.error} />
              </Pressable>
            </View>
          ))}
        </View>
      ) : null}
      </View>
      {esq.documentos?.length ? (
        <View style={s.card} testID={`${testID}-docs`}>
          <Text style={s.t}>O que cada documento precisa ter</Text>
          {esq.documentos.map((d: any) => <Text key={d.kind} style={s.small}>• <Text style={{ fontWeight: "700", color: colors.onSurface }}>{d.nome}:</Text> {d.deve_conter.join(", ")}</Text>)}
          {Object.entries(esq.como_obter || {}).map(([k, passos]: [string, any]) => (
            <View key={k} style={s.comoBox} testID={`${testID}-como-${k}`}>
              <Pressable onPress={() => setComo((c) => (c === k ? null : k))} style={s.comoHead} accessibilityRole="button" accessibilityState={{ expanded: como === k }} testID={`${testID}-como-${k}-toggle`}>
                <Text style={[s.t, { flex: 1 }]}>Como conseguir: {(esq.documentos.find((d: any) => d.kind === k)?.nome || k).split(" (")[0]}</Text>
                <MaterialCommunityIcons name={como === k ? "chevron-up" : "chevron-down"} size={24} color={colors.brandPrimary} />
              </Pressable>
              {como === k ? passos.map((p: string, i: number) => <Text key={i} style={s.small}>{i + 1}. {p}</Text>) : null}
              {como === k ? <AppLinks apps={APP_DO_DOC[k] || []} testID={`${testID}-como-${k}-apps`} /> : null}
            </View>
          ))}
        </View>
      ) : null}
      {conf?.vazio ? <Text style={s.small} testID={`${testID}-sem-docs`}>Você ainda não enviou os documentos deste serviço. Envie acima ou em Meus documentos, ou preencha à mão.</Text> : conf ? (
        <View style={s.card} testID={`${testID}-conferencia`}>
          <Text style={s.t}>Análise do documento{conf.tipo_documento ? `: ${conf.tipo_documento}` : ""}</Text>
          {conf.usados?.length ? <Text style={s.small}>Lidos: {conf.usados.join(", ")}</Text> : null}
          {(conf.conferencia || []).map((x: any, i: number) => (
            <View key={i} style={s.ach}><MaterialCommunityIcons name={x.ok ? "check-circle" : "alert"} size={20} color={x.ok ? colors.success : colors.warning} />
              <Text style={[s.small, { flex: 1 }]}>{x.item}{x.observacao ? ` — ${x.observacao}` : ""}</Text></View>
          ))}
          {conf.cruzamento?.length ? (<View style={{ gap: 4 }} testID={`${testID}-cruzamento`}>
            <Text style={s.t}>Cruzamento entre os documentos</Text>
            {conf.cruzamento.map((x: any, i: number) => (
              <View key={i} style={s.ach}><MaterialCommunityIcons name={x.divergencia ? "swap-horizontal-bold" : "check-circle"} size={20} color={x.divergencia ? colors.warning : colors.success} />
                <Text style={[s.small, { flex: 1 }]}><Text style={{ fontWeight: "700", color: colors.onSurface }}>{x.assunto}:</Text> {x.usado}{x.prova ? ` (prova: ${x.prova})` : ""}{x.divergencia ? ` — ${x.divergencia}` : ""}</Text></View>
            ))}
            <Text style={s.small}>Quando os documentos divergem, o app usa o dado melhor para você e diz qual documento prova. Isso entra no relatório, e o PDF traz em anexo a página de cada documento que prova.</Text>
          </View>) : null}
          <Text style={s.small}>Campos preenchidos pela leitura. Confira cada um antes de calcular.</Text>
        </View>
      ) : null}
      {conf?.comparacao?.length ? <ComparaCnis itens={conf.comparacao} testID={`${testID}-compara`} /> : null}
      {esq && (lidos.campos.length || lidos.linhas) ? (
        <ConferenciaGuiada key={lidos.v} testID={`${testID}-guiada`} itens={[
          ...(esq.campos || []).filter((c: any) => lidos.campos.includes(c.id) && visivel(c)).map((c: any) => ({
            key: c.id, titulo: c.rotulo,
            campos: [{ rotulo: c.rotulo, opcoes: c.opcoes, bruto: c.opcoes ? dados[c.id] || "" : undefined, valor: c.opcoes ? (c.opcoes.find((o: any) => o.v === dados[c.id])?.r || dados[c.id] || "") : dados[c.id] || "", set: (v: string) => setDados((d) => ({ ...d, [c.id]: v })) }],
          })),
          ...linhas.slice(0, lidos.linhas).map((ln, k) => ({
            key: `linha-${k}`, titulo: `${/emprego|v[ií]nculo|trabalho/i.test(esq.tabela_titulo || "") ? "Trabalho" : "Item"} ${k + 1}${ln.empresa ? ` · ${ln.empresa}` : ""}`,
            campos: (esq.tabela || []).filter((c: any) => !c.opcoes).slice(0, 4).map((c: any) => ({ rotulo: c.rotulo, valor: ln[c.id] || "", set: (v: string) => setLinhas((l) => l.map((x, j) => (j === k ? { ...x, [c.id]: v } : x))) })),
          })),
        ]} />
      ) : null}
      <View style={s.secao}>
        <MaterialCommunityIcons name="form-select" size={22} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={s.secaoT}>Suas respostas</Text>
          <Text style={s.small}>Toque na lâmpada ou no campo para ver uma dica. Onde aparecer “Mais seguro”, o app lê o dado direto do documento.</Text>
        </View>
      </View>
      {(esq.campos || []).filter((c: any) => visivel(c)).map((c: Campo) => campo(c, dados[c.id], (x) => setDados((d) => ({ ...d, [c.id]: x })), `${testID}-${c.id}`))}
      {esq.tabela ? (<>
        <Text style={s.t} testID={`${testID}-tabela-titulo`}>{esq.tabela_titulo || "Linhas da tabela"}</Text>
        {esq.tabela_ajuda ? <Text style={s.small}>{esq.tabela_ajuda}</Text> : null}
        {esq.tabela.some((c: any) => DO_DOC[c.id]) ? (
          <Pressable testID={`${testID}-tabela-auto`} onPress={ler} disabled={!!busy} accessibilityRole="button" style={s.seguroBox}>
            <MaterialCommunityIcons name="shield-check-outline" size={26} color={colors.success} />
            <View style={{ flex: 1 }}>
              <Text style={s.t}>Mais seguro: deixe o app ler o CNIS e a carteira</Text>
              <Text style={s.small}>As datas e empresas vêm direto do documento, sem erro de digitação. Toque para enviar.</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={24} color={colors.success} />
          </Pressable>
        ) : null}
        {linhas.map((ln, i) => (
          <View key={i} style={s.linha} testID={`${testID}-linha-${i}`}>
            <View style={s.linhaTop}><View style={s.linhaN}><MaterialCommunityIcons name={/emprego|v[ií]nculo|trabalho/i.test(esq.tabela_titulo || "") ? "briefcase-outline" : "format-list-numbered"} size={20} color={colors.onBrandPrimary} /></View><Text style={[s.t, { flex: 1 }]}>{/emprego|v[ií]nculo|trabalho/i.test(esq.tabela_titulo || "") ? "Trabalho" : "Item"} {i + 1}{ln.empresa ? ` · ${ln.empresa}` : ""}</Text>
              {linhas.length > 1 ? <Pressable testID={`${testID}-remover-${i}`} onPress={() => setLinhas((l) => l.filter((_, j) => j !== i))} style={s.mini} accessibilityLabel="Remover"><MaterialCommunityIcons name="trash-can-outline" size={22} color={colors.error} /></Pressable> : null}
            </View>
            <View style={s.grade}>{esq.tabela.filter((c: any) => !c.se || Object.entries(c.se as Record<string, string[]>).some(([k, vs]) => vs.includes(String(ln[k] ?? "")))).map((c: Campo) => campo(c, ln[c.id], (x) => setLinhas((l) => l.map((r, j) => (j === i ? { ...r, [c.id]: x } : r))), `${testID}-l${i}-${c.id}`, true))}</View>
            {ln.funcao && !/guarda[- ]livros/i.test(ln.funcao) && ESP_ENQ.test(ln.funcao) && (!ln.inicio || antesDe95(ln.inicio)) ? (
              <View style={s.espHint} testID={`${testID}-esp-enq-${i}`}><MaterialCommunityIcons name="hard-hat" size={18} color={colors.success} /><Text style={[s.small, { flex: 1, color: colors.onSurface }]}>Essa função conta como tempo especial até 28/04/1995 só pela carteira (enquadramento). O app já usa no cálculo.{!ln.fim || !antesDe95(ln.fim) ? " Depois dessa data, para contar, envie o PPP da empresa (o app lê sozinho)." : ""}</Text></View>
            ) : ln.funcao && ESP_RISCO.test(ln.funcao) ? (
              <View style={s.espHint} testID={`${testID}-esp-ppp-${i}`}><MaterialCommunityIcons name="file-alert-outline" size={18} color={colors.warning} /><Text style={[s.small, { flex: 1, color: colors.onSurface }]}>Essa função pode ter tempo especial. Para contar, envie o PPP da empresa: o app lê sozinho.</Text></View>
            ) : null}
            {ln.funcao && ESP_RISCO.test(ln.funcao) && !/guarda[- ]livros/i.test(ln.funcao) && !String(ln.especial || "").toLowerCase().startsWith("n") && (!ln.fim || !antesDe95(ln.fim)) ? (ln.ppp === "enviar" ? (
              <View style={s.espHint} testID={`${testID}-ppp-ok-${i}`}><MaterialCommunityIcons name="check-circle" size={18} color={colors.success} /><Text style={[s.small, { flex: 1, color: colors.onSurface }]}>PPP enviado para este trabalho: o tempo com risco entra no cálculo.</Text>
                <Pressable testID={`${testID}-ppp-desmarcar-${i}`} onPress={() => setLinhas((l) => l.map((x, j) => (j === i ? { ...x, ppp: "" } : x)))} hitSlop={8} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button"><Text style={s.linkT}>Desmarcar</Text></Pressable></View>
            ) : (
              <Pressable testID={`${testID}-ppp-anexar-${i}`} disabled={!!busy} onPress={async () => { if (await ler()) setLinhas((l) => l.map((x, j) => (j === i ? { ...x, ppp: "enviar" } : x))); }} accessibilityRole="button" style={s.pppBt}>
                <MaterialCommunityIcons name="paperclip" size={20} color={colors.onBrandPrimary} /><Text style={s.pppBtT}>Anexar o PPP deste trabalho</Text>
              </Pressable>
            )) : null}
          </View>
        ))}
        <Pressable testID={`${testID}-add`} onPress={() => setLinhas((l) => [...l, { ...(l[l.length - 1]?.tipo ? { tipo: l[l.length - 1].tipo } : {}) }])} style={s.add} accessibilityRole="button"><MaterialCommunityIcons name="plus-circle-outline" size={22} color={colors.brandPrimary} /><Text style={s.linkT}>{/emprego|v[ií]nculo|trabalho/i.test(esq.tabela_titulo || "") ? "Incluir trabalho" : "Incluir outro"}</Text></Pressable>
      </>) : null}
      {!consumidor ? (
        <AssistenteContabil slug={slug} caseId={caseId} clienteId={clienteId} dados={dados} linhas={linhas} temTabela={!!esq.tabela} testID={`${testID}-assist`}
          onPreencher={(r) => {  // só completa o que está vazio: o que o contador digitou fica
            setDados((d) => ({ ...r.dados, ...Object.fromEntries(Object.entries(d).filter(([, v]) => String(v ?? "").trim())) }));
            if (esq.tabela && r.linhas.length) setLinhas((l) => (l.some((x) => Object.values(x).some((v) => String(v ?? "").trim())) ? l : r.linhas.map((x) => Object.fromEntries(Object.entries(x).map(([k, v]) => [k, v == null ? "" : String(v)])))));
          }}
          onAplicar={(campo, valor, linha) => (linha != null ? setLinhas((l) => l.map((x, j) => (j === linha ? { ...x, [campo]: valor } : x))) : setDados((d) => ({ ...d, [campo]: valor })))} />
      ) : null}
      {escolhaInf ? (
        <View testID={`${testID}-escolha-informes`} style={{ gap: 8, padding: 12, borderRadius: 8, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.surface }}>
          <Text style={{ fontWeight: "800", color: colors.onSurface }}>Você enviou {escolhaInf.itens.length} informes de rendimentos. Escolha até 4 anos para ler:</Text>
          {escolhaInf.itens.map((x) => {
            const on = escolhaInf.sel.includes(x.doc_id);
            return (
              <Pressable key={x.doc_id} testID={`${testID}-informe-${x.doc_id}`} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on} style={{ minHeight: 44, flexDirection: "row", alignItems: "center", gap: 8 }}
                onPress={() => setEscolhaInf({ ...escolhaInf, sel: on ? escolhaInf.sel.filter((k) => k !== x.doc_id) : escolhaInf.sel.length < 4 ? [...escolhaInf.sel, x.doc_id] : escolhaInf.sel })}>
                <Text style={{ fontSize: 18, color: on ? colors.brandPrimary : colors.muted }}>{on ? "☑" : "☐"}</Text>
                <Text style={{ color: colors.onSurface, flexShrink: 1 }}>{x.ano ? `${x.ano} · ` : ""}{x.filename}</Text>
              </Pressable>
            );
          })}
          <Pressable testID={`${testID}-ler-informes`} disabled={!escolhaInf.sel.length} onPress={() => auto(false, escolhaInf.sel)} style={{ minHeight: 48, borderRadius: 8, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandPrimary, opacity: escolhaInf.sel.length ? 1 : 0.5 }}>
            <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>Ler os {escolhaInf.sel.length} escolhidos</Text>
          </Pressable>
        </View>
      ) : null}
      {Object.keys(sug).length ? (
        <Text testID={`${testID}-indices-auto`} style={{ fontSize: 13, color: colors.onSurface, backgroundColor: colors.warningContainer, padding: 8, borderRadius: 8, overflow: "hidden" }}>
          💡 Preenchido automaticamente: {[...new Set(Object.values(sug))].join("; ")}. Você pode corrigir; o que digitar não é trocado.
        </Text>
      ) : null}
      <Pressable testID={`${testID}-calcular`} onPress={calcular} disabled={!!busy} style={[s.btnG, busy && { opacity: 0.6 }]} accessibilityRole="button">
        <LinearGradient colors={[colors.gradientStart, colors.gradientEnd]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={s.btnGIn}>
          {busy === "calc" ? <ActivityIndicator color={colors.onBrandPrimary} /> : (<>
            <Text style={s.btnT}>{base === "/office/motores" ? (esq.usa_ia === false ? "Gerar resultado (uso livre)" : "Gerar resultado (consome o crédito)") : "Ver resultado"}</Text>
            <MaterialCommunityIcons name="arrow-right" size={22} color={colors.onBrandPrimary} />
          </>)}
        </LinearGradient>
      </Pressable>
      {busy === "ler" ? <Text style={s.small} testID={`${testID}-aguarde`}>Aguarde: estamos lendo os seus documentos para preencher. O botão Calcular libera em instantes.</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {err && /Assine um plano/.test(err) ? (
        <Pressable testID={`${testID}-ver-planos`} onPress={() => router.push("/planos" as any)} style={s.pppBt} accessibilityRole="button"><Text style={s.pppBtT}>Ver planos</Text></Pressable>
      ) : null}
      {res ? <Resultado r={res} pdf={pdf} base={base} slug={slug} testID={`${testID}-res`} /> : null}
    </View>
  );
}

const PASSOS = ["Documentos", "Perguntas", "Resultado"];
/** Passo X de 3 com barra segmentada (padrão das telas de referência). */
function PassoBarra({ passo, testID }: { passo: number; testID: string }) {
  return (
    <View style={{ gap: spacing.xs }} testID={testID} accessibilityLabel={`Passo ${passo} de 3: ${PASSOS[passo - 1]}`}>
      <View style={s.passoChip}><Text style={s.passoChipT}>Passo {passo} de 3 · {PASSOS[passo - 1]}</Text></View>
      <View style={{ flexDirection: "row", gap: 6 }}>
        {PASSOS.map((_, i) => <View key={i} style={[s.seg, { backgroundColor: i < passo ? colors.brandPrimary : colors.border }]} />)}
      </View>
    </View>
  );
}

function Resultado({ r, pdf, base, slug, testID }: { r: any; pdf: (tipo?: "pdf" | "gps" | "docx") => void; base: string; slug: string; testID: string }) {
  return (
    <View style={s.root} testID={testID}>
      <RelatorioTopo titulo={r.titulo} rid={r.rid} cliente={r.cliente} emitido={r.em} resumo={r.resumo || []} pendencias={(r.achados || []).filter((a: any) => a.nivel !== "ok").length} testID={testID} />
      {r.cumprimento ? <GraficoCumprimento c={r.cumprimento} testID={`${testID}-cumprimento`} /> : null}
      {r.regras_analise?.length ? <RegrasAnalise regras={r.regras_analise} testID={`${testID}-regras`} /> : null}
      {r.documentos_enviados?.length ? (
        <View style={s.ach} testID={`${testID}-docs-pasta`}>
          <MaterialCommunityIcons name="folder-check-outline" size={22} color={colors.success} />
          <Text style={[s.small, { flex: 1 }]}>Já estão na pasta do cliente: {r.documentos_enviados.join(", ")}. Não precisa enviar de novo.</Text>
        </View>
      ) : null}
      {r.achados?.length ? <Recolhivel titulo={`Avisos da análise (${r.achados.length})`} resumo={(r.achados || []).filter((a: any) => a.nivel !== "ok").length ? `${(r.achados || []).filter((a: any) => a.nivel !== "ok").length} ponto(s) de atenção` : "Nenhum ponto de atenção"} testID={`${testID}-achados`}>
      {r.achados.map((a: any, i: number) => (
        <View key={i} style={s.ach} testID={`${testID}-achado-${i}`}><MaterialCommunityIcons name={(NIVEL[a.nivel] || NIVEL.alerta).icon as any} size={22} color={(NIVEL[a.nivel] || NIVEL.alerta).cor} /><Text style={[s.lead, { flex: 1 }]}>{a.texto}</Text></View>
      ))}
      </Recolhivel> : null}
      {r.grafico?.length ? <GraficoRegras pontos={r.grafico} testID={`${testID}-grafico`} /> : null}
      {r.tabela?.linhas?.length ? (
        <Recolhivel titulo={r.tabela.titulo || "Detalhe"} testID={`${testID}-tabela`}>
          {r.tabela.linhas.slice(0, 120).map((ln: string[], i: number) => (
            <View key={i} style={s.tl}>{ln.map((c, j) => <Text key={j} style={s.small}><Text style={{ fontWeight: "700" }}>{r.tabela.colunas[j]}: </Text>{c}</Text>)}</View>
          ))}
        </Recolhivel>
      ) : null}
      {r.precedentes?.length ? <Recolhivel titulo={`Entendimentos aplicáveis (${r.precedentes.length})`} testID={`${testID}-precedentes`}>{r.precedentes.map((p: string) => <Text key={p} style={s.small}>• {p}</Text>)}</Recolhivel> : null}
      {r.guias?.length ? (
        <View style={s.card} testID={`${testID}-guias`}>
          <Text style={s.t}>Guias prontas para imprimir ({r.guias.length})</Text>
          <Text style={s.small}>Modelo oficial da GPS com os campos 1 a 11 preenchidos, uma guia por mês. Multa e juros valem até a data de pagamento informada.</Text>
          <Pressable testID={`${testID}-gps`} onPress={() => pdf("gps")} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Imprimir as guias (GPS)</Text></Pressable>
          <Text style={s.small}>Se o banco pedir código de barras, gere a mesma guia no SAL da Receita com estes dados (passo a passo abaixo).</Text>
        </View>
      ) : null}
      {(r.blocos || []).filter((b: any) => b.titulo !== "Resumo executivo" || !(r.resumo || []).length).map((b: any, i: number) => (
        <SecaoCard key={i} titulo={b.titulo} itens={b.itens} testID={`${testID}-bloco-${i}`} />
      ))}
      {r.texto ? <View style={s.card} testID={`${testID}-texto`}><Text style={s.t}>{/Leitura do auto/.test(r.titulo) ? "Minuta de defesa (impugnação)" : "Texto pronto"}</Text><Text selectable style={s.lead}>{r.texto}</Text></View> : null}
      <PassosMarcaveis refId={r.rid ? `motor:${r.rid}` : undefined} passos={(r.roteiro || []).map((p: any) => ({ titulo: p.onde, texto: p.texto }))}
        titulo={r.titulo || "Relatório"} url={base === "/office/motores" ? "/escritorio" : `/servico/${slug}`} testID={`${testID}-passos`} />
      {r.base_legal?.length ? <Recolhivel titulo={`Base normativa (${r.base_legal.length})`} testID={`${testID}-base-legal`}>{r.base_legal.map((x: string) => <Text key={x} style={s.small}>• {x}</Text>)}</Recolhivel> : null}
      {r.aviso ? <Text style={s.small}>{r.aviso}</Text> : null}
      {r.rid ? <Pressable testID={`${testID}-pdf`} onPress={() => pdf()} style={s.btn2} accessibilityRole="button"><MaterialCommunityIcons name="file-pdf-box" size={22} color={colors.brandPrimary} /><Text style={s.btn2T}>{/Planejamento/.test(r.titulo) && base === "/office/motores" ? "Baixar a proposta em PDF (com a sua marca)" : "Baixar em PDF"}</Text></Pressable> : null}
      {r.rid && r.texto && base === "/office/motores" ? <Pressable testID={`${testID}-docx`} onPress={() => pdf("docx")} style={s.btn2} accessibilityRole="button"><MaterialCommunityIcons name="file-word-box" size={22} color={colors.brandPrimary} /><Text style={s.btn2T}>Baixar a minuta em Word</Text></Pressable> : null}
      {r.rid && /Planejamento/.test(r.titulo) ? <PlanejamentoExtras rid={r.rid} office={base === "/office/motores"} testID={`${testID}-plano`} /> : null}
    </View>
  );
}

const s = StyleSheet.create({
  root: { gap: spacing.md },
  autoBox: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  autoIc: { width: 48, height: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  autoT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  btnBranco: { backgroundColor: colors.surface, borderWidth: 2 },
  h1: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, lineHeight: 34 },
  passoChip: { alignSelf: "flex-start", paddingHorizontal: spacing.sm, minHeight: 32, justifyContent: "center", borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  passoChipT: { fontSize: 15, fontWeight: "700", color: colors.onBrandTertiary },
  seg: { flex: 1, height: 6, borderRadius: 3 },
  btnG: { borderRadius: radius.md, overflow: "hidden" },
  btnGIn: { minHeight: 56, flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  falta: { fontSize: fontSize.sm, fontWeight: "700", color: colors.warning, lineHeight: 20 },
  arqBox: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  arqLinha: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44 },
  comoHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  comoBox: { gap: 4, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, gap: spacing.xs },
  seguroBox: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.success, backgroundColor: colors.surface },
  secao: { flexDirection: "row", gap: spacing.sm, alignItems: "center", paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  secaoT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  linha: { padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary, gap: spacing.sm, backgroundColor: colors.surfaceSecondary },
  linhaTop: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  pppBt: { flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  pppBtT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
  espHint: { flexDirection: "row", gap: spacing.xs, alignItems: "center", padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  linhaN: { width: 36, height: 36, borderRadius: 18, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  add: { minHeight: 52, flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderStyle: "dashed", borderColor: colors.brandPrimary },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  mini: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btn2: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btn2T: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  link: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  ach: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  tl: { paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  passo: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  num: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
});
