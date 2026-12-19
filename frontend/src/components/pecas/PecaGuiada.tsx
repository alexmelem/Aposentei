import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { PecaApoio, PecaFundamentos, ValidarPeca } from "@/src/components/pecas/PecaApoio";
import { QuestResp, Questionario } from "@/src/components/pecas/Questionario";
import { RelatoriosSimplificados } from "@/src/components/pecas/RelatoriosSimplificados";
import { PecaEditor } from "@/src/components/pecas/PecaEditor";
import { EmitirPeca } from "@/src/components/pecas/EmitirPeca";
import { Protocolo } from "@/src/components/pecas/Protocolo";
import { MarcaEscritorio } from "@/src/components/office/MarcaEscritorio";
import { useAuth } from "@/src/utils/auth";

export const PECA_SLUGS = ["peca-administrativa-previdenciaria", "recurso-administrativo-previdenciario", "parecer-exigencia-mob", "peca-judicial-previdenciaria", "recurso-judicial-previdenciario", "peca-administrativa-fiscal", "peca-judicial-fiscal", "analise-documental", "recurso-negativa", "recurso-indeferimento", "recurso-indeferimento-trabalhador", "peca-judicial-recurso", "acao-justica", "peticao-revisao", "analise-revisao", "revisao-beneficio",
  "tese-defensiva-auto", "guia-defesa-administrativa", "guia-orientacao-defesa"];
const ERROS: Record<string, string> = {
  servico_nao_pago: "Este serviço ainda não foi pago.", servico_nao_consumido: "Use o crédito do serviço antes de montar a peça.", peca_adicional: "Escolha um plano para criar peças (incluídas em todos os planos).", peca_exige_assinatura: "Escolha um plano para criar peças (incluídas em todos os planos).",
  relato_curto: "Conte os fatos do caso (pelo menos 2 frases) ou escolha um caso compartilhado pelo cliente.", limite_pecas_dia: "Limite diário de minutas atingido. Tente amanhã.",
  peca_ja_gerada: "Este caso já tem a peça para esse benefício. Use as revisões; outra peça só se mudar a espécie do benefício.",
  ia_indisponivel: "A IA não respondeu agora. Tente de novo em instantes.", fora_do_escopo: "O cliente não compartilhou o relatório deste caso.",
};

type Props = { slug: string; gerar: string; listar: string; arquivo: (id: string) => string; extra?: Record<string, any>; pedeRelato?: boolean; revisar?: boolean; guiada?: boolean; simplificado?: boolean; testID?: string };

/** Peça guiada por IA: monta a minuta com os documentos e a conferência do caso; o que falta vira pendência. */
function msgErro(m: string) {
  if (m.includes("G2")) { const f = m.match(/"texto":\s*"([^"]+)"/); return f ? f[1] : "Envie os documentos obrigatórios antes de gerar."; }
  if (m.includes("G6")) return "A IA escreveu trechos proibidos (promessa, julgado ou norma fora da base) e o documento não foi entregue. Tente de novo.";
  if (m.includes("PV-01") || m.includes("PV-02")) { const f = m.match(/"texto":\s*"([^"]+)"/); return f ? f[1] : "Complete o Tempo de contribuição e a Média do caso antes de montar."; }
  if (m.includes("Q-01")) return "Responda todas as perguntas antes de montar.";
  if (m.includes("GR-01")) return "O segundo grau vem depois do recurso de primeiro grau.";
  if (m.includes("GR-03")) return "O segundo grau já está contratado.";
  if (m.includes("GR-02")) return "Envie a decisão da Junta de Recursos que manteve a negativa.";
  if (m.includes("G3")) return "A base curada ainda não cobre este documento. Nada foi cobrado.";
  if (m.includes("TR-04")) return "Peça judicial é ato privativo de advogado. Declare seu registro na Ordem para continuar.";
  return ERROS[m] || "Não foi possível montar a minuta agora.";
}

export function PecaGuiada(props: Props & { grau?: "primeiro_grau" | "segundo_grau" }) {
  const { user } = useAuth();
  return <PecaGuiadaCorpo {...props} user={user} />;
}

function PecaGuiadaCorpo({ user,  slug, gerar, listar, arquivo, extra, pedeRelato, revisar, guiada, simplificado, grau = "primeiro_grau", testID = "peca" }: Props & { grau?: "primeiro_grau" | "segundo_grau"; user: any }) {
  const [editando, setEditando] = useState(false);
  const [especie, setEspecie] = useState("");
  const [outra, setOutra] = useState(false);
  const [ok, setOk] = useState<string | null>(null);
  const [sel, setSel] = useState<string | null>(null);  // espécie escolhida: um caso tem uma peça por espécie
  const [relato, setRelato] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [pecas, setPecas] = useState<any[]>([]);
  const [aviso, setAviso] = useState(false);
  const [quest, setQuest] = useState(false);  // recurso guiado: o segurado decide pelo questionário antes de montar
  const [qr, setQr] = useState<QuestResp | null>(null);
  const [gerando, setGerando] = useState(false);
  const [simp, setSimp] = useState<{ aviso: string; texto: string } | null>(null);
  const [rv, setRv] = useState(0);  // recarrega o histórico do relatório simplificado
  const noCaso = gerar.startsWith("/office/cases/");  // "Antes de gerar": aviso de escopo obrigatório antes do botão
  const load = useCallback(() => { api<any[]>(listar).then((r) => setPecas(r.filter((p) => p.slug === slug && (p.grau || "primeiro_grau") === grau))).catch(() => setPecas([])); }, [listar, slug, grau]);
  useEffect(load, [load]);
  useEffect(() => {  // relatório simplificado salvo no caso: continua visível ao recarregar
    if (!simplificado || !gerar.startsWith("/office/cases/")) return;
    api<any>(`${gerar.replace(/\/pecas$/, "/relatorio-simplificado")}?slug=${encodeURIComponent(slug)}`).then((r) => { if (r?.texto) setSimp({ aviso: r.aviso, texto: r.texto }); }).catch(() => {});
  }, [simplificado, gerar, slug]);
  const montar = async () => {
    setBusy(true); setErr(null);
    try {
      // a montagem roda em segundo plano (pode levar 2 a 3 minutos); o app consulta o andamento
      const j = await api<any>(`${gerar}/job`, { method: "POST", body: JSON.stringify({ slug, relato, ...(qr || {}), ...(grau === "segundo_grau" ? { grau } : {}), ...(extra || {}), ...(outra && especie.trim() ? { especie: especie.trim() } : {}) }) });
      setAviso(false); setGerando(true);
      for (let i = 0; i < 120; i++) {
        await new Promise((r) => setTimeout(r, 4000));
        const st = await api<any>(`/pecas/job/${j.job_id}`).catch(() => null);
        if (i === 119) throw new Error("Está demorando mais que o normal. Toque em atualizar daqui a pouco: se o documento ficar pronto, ele aparece aqui.");
        if (!st || st.estado === "gerando") continue;
        if (st.estado === "erro") throw new Error(typeof st.detail === "string" ? st.detail : JSON.stringify(st.detail));
        if (st.simplificado) { setSimp({ aviso: st.aviso, texto: st.texto }); setRv((v) => v + 1); }  // sem advogado/OAB: relatório simplificado
        break;
      }
      setOutra(false); setEspecie(""); setQr(null); load();
    }
    catch (e: any) { setErr(msgErro(String(e?.message || ""))); }
    finally { setBusy(false); setAviso(false); setGerando(false); }
  };
  const abrir = async (id: string, f: string) => Linking.openURL(`${API_URL}/api${arquivo(id)}?formato=${f}&token=${encodeURIComponent((await getToken()) || "")}`);
  const especies = Array.from(new Set(pecas.map((x) => x.especie_chave || "nao_informada")));
  const p = pecas.find((x) => (x.especie_chave || "nao_informada") === (sel || especies[0])) || pecas[0];
  return (
    <View style={s.card} testID={testID}>
      <View style={s.row}><MaterialCommunityIcons name="file-sign" size={26} color={colors.brandPrimary} /><Text style={s.h}>{simplificado ? "Relatório simplificado com IA" : guiada ? "Recurso guiado" : "Montar a peça com IA"}</Text></View>
      <Text style={s.small}>{simplificado ? "A IA resume o caso: o que os documentos mostram, o que falta conferir e os próximos passos." : pedeRelato ? "A IA monta a minuta com o relato que você escrever abaixo." : "A IA usa os documentos e a conferência do caso."}{simplificado ? "" : " O que faltar aparece marcado para completar antes de protocolar."}</Text>
      <TextInput testID={`${testID}-relato`} value={relato} onChangeText={setRelato} multiline maxLength={3000} placeholderTextColor={colors.muted} style={s.input}
        placeholder={pedeRelato ? "Conte os fatos do caso: o que foi pedido, quando, o que o INSS respondeu" : "Quer acrescentar algo? (opcional) Ex.: o que aconteceu, datas que lembra"} />
      {p && !outra ? (
        <Text style={s.small} testID={`${testID}-unica`}>Uma peça por caso, com revisões à vontade. Outra peça só se mudar a espécie do benefício.
          </Text>
      ) : null}
      {p && !outra ? (
        <Pressable onPress={() => setOutra(true)} style={s.btnO} testID={`${testID}-outra`} accessibilityRole="button"><Text style={s.btnOT}>Montar peça para outro benefício</Text></Pressable>
      ) : (<>
        {p ? <Pressable onPress={() => { setOutra(false); setEspecie(""); }} style={{ minHeight: 44, justifyContent: "center" }} testID={`${testID}-cancelar-outra`}><Text style={[s.small, { color: colors.brandPrimary, fontWeight: "700" }]}>Cancelar</Text></Pressable> : null}
        {p ? <TextInput testID={`${testID}-especie`} value={especie} onChangeText={setEspecie} placeholder="Nova espécie (ex.: aposentadoria por idade)" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 52 }]} /> : null}
        {gerando ? (
          <View style={s.gerando} testID={`${testID}-gerando`}>
            <ActivityIndicator color={colors.brandPrimary} />
            <Text style={s.small}>{simplificado ? "Preparando o relatório com a IA." : "Montando o seu documento com a IA."} Isso leva de 1 a 3 minutos; pode deixar esta tela aberta.</Text>
          </View>
        ) : null}
        {simplificado && noCaso ? <RelatoriosSimplificados url={`${gerar.replace(/\/pecas$/, "/relatorios-simplificados")}?slug=${encodeURIComponent(slug)}`} versao={rv} testID={`${testID}-simplificado`} /> : simp ? (
          <View style={{ gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface }} testID={`${testID}-simplificado`}>
            <Text style={s.t}>Relatório simplificado</Text>
            <Text style={{ fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 }}>{simp.aviso}</Text>
            <Text style={{ fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 }} selectable testID={`${testID}-simplificado-texto`}>{simp.texto}</Text>
          </View>
        ) : null}
        {quest && !aviso ? <Questionario slug={slug} grau={grau} base={`${gerar}/questionario`} corpo={{ relato, ...(extra || {}) }} testID={testID} onVoltar={() => setQuest(false)} onSemQuest={() => { setQr(null); setQuest(false); setAviso(true); }} onPronto={(r) => { setQr(r); setQuest(false); setAviso(true); }} /> : null}
        {quest && !aviso ? null : aviso ? (
          <View style={s.aviso} testID={`${testID}-antes`}>
            <Text style={s.t}>Antes de gerar</Text>
            <Text style={s.small}>{simplificado ? "O relatório é feito a partir dos documentos e do relato do caso, em linguagem simples." : "O documento é montado a partir dos documentos que você enviou. Ele mostra o que foi comprovado, com página e trecho, e o que ficou pendente."}</Text>
            <Text style={s.small}>{simplificado ? "Não é parecer jurídico nem peça: para isso, procure um advogado." : "Este documento não é parecer jurídico e não substitui a análise de advogado."}</Text>
            {guiada || simplificado ? null : <Text style={s.small}>O valor da causa e a estratégia processual são definidos pelo responsável técnico.</Text>}
            <Pressable testID={`${testID}-gerar-ok`} disabled={busy} onPress={montar} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{simplificado ? "Entendi, gerar relatório" : "Entendi, gerar documento"}</Text>}
            </Pressable>
            <Pressable testID={`${testID}-gerar-voltar`} disabled={busy} onPress={() => setAviso(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Voltar</Text></Pressable>
          </View>
        ) : <Pressable testID={`${testID}-montar`} disabled={busy || (!!p && !especie.trim())} onPress={() => (!qr && !simplificado ? setQuest(true) : setAviso(true))} style={[s.btn, (busy || (!!p && !especie.trim())) && { opacity: 0.6 }]} accessibilityRole="button">
          <Text style={s.btnT}>{simplificado ? (simp ? "Gerar novo relatório" : "Gerar relatório simplificado") : p ? "Montar peça para esta espécie" : "Montar minuta"}</Text>
        </Pressable>}
      </>)}
      {busy && !gerando ? <Text style={s.small}>Preparando o pedido...</Text> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {especies.length > 1 ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
          {especies.map((e) => { const x = pecas.find((y) => (y.especie_chave || "nao_informada") === e); const on = (sel || especies[0]) === e; return (
            <Pressable key={e} testID={`${testID}-esp-${e.replace(/\s+/g, "-")}`} onPress={() => { setSel(e); setEditando(false); }} style={[s.chip, on && s.chipOn]}><Text style={[s.small, on && { color: colors.onBrandPrimary }]}>{x?.especie || "Benefício não informado"}</Text></Pressable>); })}
        </View>
      ) : null}
      {ok ? <Text style={[s.small, { color: colors.success }]} testID={`${testID}-ok`}>{ok}</Text> : null}
      {p ? (
        <View style={s.prev} testID={`${testID}-resultado`}>
          <MarcaEscritorio marca={p.marca_escritorio} legenda="Versão revisada e devolvida por este escritório" testID={`${testID}-marca`} />
          <Text style={s.t}>{p.titulo} · versão {p.versao}</Text>
          {p.grau ? <Text style={s.small} testID={`${testID}-grau`}>{p.grau === "segundo_grau" ? "Segundo grau: recurso contra a decisão da Junta de Recursos que manteve a negativa." : "Primeiro grau: recurso contra a decisão do INSS. O grau seguinte é nova contratação."}</Text> : null}
          {p.degradado ? <Text style={[s.sec, { color: colors.error }]} testID={`${testID}-degradado`}>SEM FUNDAMENTAÇÃO. NÃO PROTOCOLAR. A base de teses ainda não cobre este documento: a parte do direito fica em branco.</Text> : null}
          {p.revisado_por ? <Text style={[s.sec, { color: colors.success }]} testID={`${testID}-final`}>{p.final ? "Versão final" : "Revisada"} por {p.revisado_por}</Text> : null}
          {guiada ? <EmitirPeca p={p} nome={user?.name || ""} onAlterar={() => setEditando(true)} onEmitido={() => { setEditando(false); load(); }} onBaixar={(f) => abrir(p.peca_id, f)} testID={testID} />
            : p.secoes.slice(0, 3).map((x: any) => (
            <View key={x.titulo}><Text style={s.sec}>{x.titulo}</Text><Text style={s.small} numberOfLines={4}>{x.paragrafos.join(" ")}</Text></View>
          ))}
          {p.pendencias?.length ? (<>
            <Text style={[s.sec, { color: colors.warning }]}>Antes de protocolar, complete:</Text>
            {(guiada ? p.pendencias : p.pendencias.slice(0, 8)).map((x: string) => <Text key={x} style={s.small}>• {x}</Text>)}
          </>) : null}
          {guiada ? null : <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <Pressable testID={`${testID}-pdf`} onPress={() => abrir(p.peca_id, "pdf")} style={s.btnO}><Text style={s.btnOT}>Abrir PDF</Text></Pressable>
            <Pressable testID={`${testID}-docx`} onPress={() => abrir(p.peca_id, "docx")} style={s.btnO}><Text style={s.btnOT}>Baixar Word</Text></Pressable>
          </View>}
          <Text style={s.small}>{p.aviso}</Text>
          <PecaFundamentos p={p} testID={testID} />
          <PecaApoio p={p} testID={testID} />
          {!guiada && p.validada && (p.tipo === "recurso" || p.tipo === "recurso_guiado") ? <Protocolo p={p} profissional onNova={load} testID={testID} /> : null}
          {guiada ? null : <ValidarPeca p={p} url={guiada ? `/pecas/${p.peca_id}/validar` : `/office/pecas/${p.peca_id}/validar`} onDone={() => { setEditando(false); load(); }} onBaixar={() => abrir(p.peca_id, "docx")} testID={testID} />}
          {guiada || p.tipo === "defesa_auto" ? <Text style={[s.small, s.faixa]} testID={`${testID}-faixa`}>Documento de apoio elaborado a partir dos documentos enviados. Não é parecer jurídico e não substitui a análise de advogado.</Text> : null}
          {(revisar || guiada) && !p.validada ? <Pressable testID={`${testID}-editar`} onPress={() => setEditando(!editando)} style={s.btnO}><Text style={s.btnOT}>{editando ? "Fechar edição" : guiada ? "Editar com sugestões da IA" : "Editar e revisar"}</Text></Pressable> : null}
        </View>
      ) : null}
      {(revisar || guiada) && p && editando && !p.validada ? <PecaEditor key={p.peca_id} peca={p} cliente={guiada} transfId={extra?.transf_id} onDone={(m) => { setEditando(false); setOk(m); load(); }} testID={`${testID}-editor`} /> : null}
    </View>
  );
}

const s = StyleSheet.create({
  gerando: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  input: { minHeight: 96, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, textAlignVertical: "top" },
  faixa: { borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.xs, fontSize: 14 },
  aviso: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  prev: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
