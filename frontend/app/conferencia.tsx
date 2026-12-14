import { useCallback, useState } from "react";
import { CriteriosLista } from "@/src/components/servico/CriteriosLista";
import { RegrasTabela } from "@/src/components/servico/RegrasTabela";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { baixarPdf } from "@/src/utils/baixarPdf";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { CnisPppGuide, type Req } from "@/src/components/CnisPppGuide";
import { TempoConferido } from "@/src/components/conferencia/TempoConferido";
import { QuadroTempo } from "@/src/components/conferencia/QuadroTempo";
import { CONECTADOS, OfertasPagas } from "@/src/components/home/OfertasPagas";
import { CpfNaHora } from "@/src/components/servico/CpfNaHora";
import { RelatorioExtra } from "@/src/components/servico/RelatorioExtra";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";
import { Recolhivel } from "@/src/components/servico/Recolhivel";
import { Balao } from "@/src/components/servico/Balao";

const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;
type Task = { tipo: string; descricao: string; done?: boolean };
type Item = { requisito: string; situacao: string; base_legal?: string; detalhe?: string; consequencia?: string; como_corrigir?: string; documentos?: Task[] };
type Reanalise = { beneficio?: string; elegivel?: boolean; explicacao?: string; aproveitados?: string[]; nao_aproveitados?: string[] };
type Conf = { conf_id: string; created_at: string; result: { beneficio?: string; itens: Item[]; sintese?: { item: string; efeito: string }[]; conclusao?: string; normas?: string[]; reanalise?: Reanalise; pontos_favoraveis?: string[]; criterios?: any[]; conclusao_especial?: { possibilidade?: string; fundamento?: string }; in128?: { atualizada_em?: string; ultima_norma?: string; status?: string } } };

/** Conferência formal por IA (créditos pré-pagos): cada requisito da lei como Cumprido / Não Cumprido + síntese matemática. Sem parecer jurídico. */
export default function Conferencia() {
  const router = useRouter();
  const [d, setD] = useState<{ balance: number; price: number; history: any[]; conferences: Conf[]; incluidas: number } | null>(null);
  const [pedeCpf, setPedeCpf] = useState<number | null>(null);
  const [regrasV, setRegrasV] = useState(0);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [req, setReq] = useState<Req | null>(null);
  const onReq = useCallback((r: Req) => setReq(r), []);
  const load = useCallback(() => { api<any>("/credits").then(setD).catch(() => setMsg({ ok: false, t: "Não foi possível carregar. Verifique a internet." })); }, []);
  useFocusEffect(load);

  const buy = async (qty: number, installments = 1) => {
    setBusy(installments > 1 ? "buy2x" : `buy${qty}`); setMsg(null);
    try { const r = await api<any>("/credits/buy", { method: "POST", body: JSON.stringify({ qty, installments }) }); if (r.invoice_url) abrirPagamento(r.invoice_url); setMsg({ ok: true, t: "Pague por PIX ou cartão. Os créditos entram sozinhos depois do pagamento." }); load(); }
    catch (e: any) { if (String(e?.message || "").includes("cpf")) { setPedeCpf(installments); return; } setMsg({ ok: false, t: "Não foi possível gerar o pagamento." }); }
    finally { setBusy(null); }
  };
  const run = async () => {
    setBusy("run"); setMsg(null);
    try {
      const r = await api<any>("/conference", { method: "POST" });
      setMsg({ ok: true, t: "Conferindo os seus documentos com a IA. Leva cerca de 1 minuto — pode ficar nesta tela." });
      for (let i = 0; i < 40; i++) {
        await new Promise((res) => setTimeout(res, 5000));
        const x = await api<any>("/credits").catch(() => null);
        const c = x?.conferences?.find((k: any) => k.conf_id === r.conf_id);
        if (c && c.status !== "processando") {
          setD(x);
          setMsg(c.status === "erro" ? { ok: false, t: x?.incluidas > 0 ? "A IA não conseguiu agora. A conferência continua incluída no seu serviço: tente de novo." : "A IA não conseguiu agora. O seu crédito foi devolvido." } : { ok: true, t: "Conferência pronta. Veja abaixo." });
          return;
        }
      }
      setMsg({ ok: true, t: "A conferência ainda está sendo feita. Você recebe um aviso quando ficar pronta." });
    }
    catch (e: any) {
      const k = String(e?.message || "");
      setMsg({ ok: false, t: k.includes("falta_cnis") ? "A sua análise tem contribuição ou vínculo de trabalho: envie o CNIS antes (veja como acima)." : k.includes("falta_ppp") ? "A sua análise tem tempo especial: envie também o PPP (veja como acima)." : k.includes("sem_cnis_ppp") ? "Envie primeiro o seu CNIS ou PPP (foto ou PDF) aqui acima." : k.includes("sem_creditos") ? "Você não tem créditos. Compre abaixo." : "A IA não conseguiu agora. Tente de novo." });
    } finally { setBusy(null); }
  };
  const last = d?.conferences?.find((c: any) => !c.status || c.status === "pronto");
  const pdf = async () => { const t = await getToken(); baixarPdf(`${API_URL}/api/conference/${last!.conf_id}/pdf?token=${encodeURIComponent(t || "")}`, "Conferência do CNIS / PPP"); };
  const parecer = async (formato: "docx" | "pdf") => { const t = await getToken(); baixarPdf(`${API_URL}/api/conference/${last!.conf_id}/parecer?formato=${formato}&token=${encodeURIComponent(t || "")}`, "Conferência do CNIS / PPP"); };
  const sendDoc = async (i: number, j: number, task: Task, photo: boolean) => {
    const key = `doc-${i}-${j}`;
    let file: { uri: string; name?: string; mimeType?: string } | null = null;
    if (photo) {
      const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7 });
      if (r.canceled || !r.assets?.[0]) return;
      file = { uri: r.assets[0].uri, name: r.assets[0].fileName || "foto.jpg", mimeType: r.assets[0].mimeType || "image/jpeg" };
    } else {
      const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
      if (r.canceled || !r.assets?.[0]) return;
      file = { uri: r.assets[0].uri, name: r.assets[0].name, mimeType: r.assets[0].mimeType || "application/pdf" };
    }
    setBusy(key); setMsg(null);
    try {
      const t = await getToken();
      const up = await uploadForm(`${API_URL}/api/upload`, { fields: { kind: task.tipo || "outros" }, files: { file }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (!up.ok) throw new Error("upload");
      const doc = await up.json();
      await api(`/conference/${last!.conf_id}/docs`, { method: "POST", body: JSON.stringify({ item: i, doc: j, doc_id: (doc as any).doc_id }) });
      setMsg({ ok: true, t: "Documento enviado e já guardado nos seus documentos." }); load();
    } catch { setMsg({ ok: false, t: "Não foi possível enviar o documento. Tente de novo." }); }
    finally { setBusy(null); }
  };
  const pending = (d?.history || []).find((h) => h.status === "aguardando_pagamento");

  return (
    <View style={styles.root}>
      <ScreenHeader title="Conferência por IA" />
      <ScrollView contentContainerStyle={styles.body} testID="conferencia-screen">
        <Text style={styles.lead}>A IA confere o seu CNIS e o seu PPP item por item, conforme a Lei 8.213/91, a IN PRES/INSS 128/2022, a EC 103/2019 e o Decreto 3.048/99. Cada requisito aparece como Cumprido ou Não Cumprido, com o que a pendência pode causar, como corrigir, a lista de documentos para enviar e um relatório em PDF.</Text>
        <Text style={styles.small}>É uma conferência matemática feita por software. Não é parecer jurídico e não substitui advogado.</Text>
        {req?.in128 ? <Text style={styles.small} testID="in128-version">IN 128 conferida no portal oficial do INSS antes de cada análise · versão atualizada em {req.in128.atualizada_em} ({req.in128.ultima_norma})</Text> : null}
        <CnisPppGuide onReq={onReq} />
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          {d.incluidas > 0 ? (
            <View style={styles.wallet} testID="conference-incluida">
              <MaterialCommunityIcons name="check-decagram" size={26} color={colors.success} />
              <View style={{ flex: 1 }}>
                <Text style={styles.b}>Incluído no serviço que você já pagou</Text>
                <Text style={styles.small}>Nada a pagar aqui. {d.incluidas === 1 ? "Resta 1 conferência" : `Restam ${d.incluidas} conferências`} (a primeira e a refeita depois de enviar o que faltar).</Text>
              </View>
            </View>
          ) : (
            <View style={styles.wallet} testID="credits-wallet">
              <MaterialCommunityIcons name="wallet" size={26} color={colors.brandPrimary} />
              <View style={{ flex: 1 }}>
                <Text style={styles.b} testID="credits-balance">{d.balance} crédito(s)</Text>
                <Text style={styles.small}>1 crédito = análise do CNIS/PPP e emissão do CNIS · {brl(d.price)} (PIX ou cartão, ou cartão em até 2x com a taxa do parcelamento)</Text>
              </View>
            </View>
          )}
          <PrimaryButton testID="conference-run" title={d.incluidas > 0 ? "Gerar meu relatório" : "Conferir meu CNIS/PPP (1 crédito)"} loading={busy === "run"} disabled={!!busy || (d.incluidas < 1 && d.balance < 1) || !!req?.missing?.length || (!!req && !req.has_cnis && !req.has_ppp)} onPress={run} />
          {d.incluidas > 0 || !compraNoApp() ? null : (
            <View style={styles.row}>
              <View style={{ flex: 1 }}><PrimaryButton testID="credits-buy-1" title={`Comprar à vista (${brl(d.price)})`} variant="outline" loading={busy === "buy1"} disabled={!!busy} onPress={() => buy(1)} /></View>
              <View style={{ flex: 1 }}><PrimaryButton testID="credits-buy-2x" title="1 crédito em 2x" variant="outline" loading={busy === "buy2x"} disabled={!!busy} onPress={() => buy(1, 2)} /></View>
            </View>
          )}
          {pedeCpf ? <CpfNaHora onOk={() => { const q = pedeCpf; setPedeCpf(null); buy(1, q); }} testID="credits-cpf" /> : null}
          {compraNoApp() && pending?.invoice_url ? <Pressable testID="credits-pending" onPress={() => abrirPagamento(pending.invoice_url)}><Text style={styles.link}>Pagamento em aberto ({brl(pending.value)}) — toque para pagar</Text></Pressable> : null}
          {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="conference-msg">{msg.t}</Text> : null}
          {last ? (
            <View style={styles.card} testID="conference-result">
              <Text style={styles.b}>{last.result.beneficio || "Conferência"} · {new Date(last.created_at).toLocaleDateString("pt-BR")}</Text>
              <RelatorioExtra r={last.result} confId={last.conf_id} />
              <Recolhivel titulo={`Itens conferidos (${last.result.itens.length})`} resumo={`${last.result.itens.filter((x: any) => !String(x.situacao || "").toLowerCase().startsWith("cumprido")).length} com pendência`} testID="conference-itens">
              {last.result.itens.map((it, i) => {
                const ok = /^cumprido/i.test(it.situacao);
                return (
                  <View key={i} style={styles.item}>
                    <MaterialCommunityIcons name={ok ? "check-circle" : "close-circle"} size={22} color={ok ? colors.success : colors.error} />
                    <View style={{ flex: 1 }}>
                      <Text style={styles.t}><Text style={{ fontWeight: "800" }}>{it.requisito}</Text> — {ok ? "Cumprido" : "Não Cumprido"}</Text>
                      {!ok && it.detalhe ? <Text style={styles.small}>{it.detalhe}</Text> : null}
                      {!ok && it.base_legal ? <Text style={styles.small}>{it.base_legal}</Text> : null}
                      {!ok && it.consequencia ? <Text style={styles.t} testID={`conf-item-consequencia-${i}`}><Text style={{ fontWeight: "800" }}>Pode resultar em: </Text>{it.consequencia}</Text> : null}
                      {!ok && it.como_corrigir ? <Text style={styles.t} testID={`conf-item-corrigir-${i}`}><Text style={{ fontWeight: "800" }}>Como corrigir: </Text>{it.como_corrigir}</Text> : null}
                      {!ok && it.documentos?.length ? (
                        <View style={styles.tasks} testID={`conf-tasks-${i}`}>
                          <Text style={[styles.small, { fontWeight: "800" }]}>Documentos para corrigir</Text>
                          {it.documentos.map((t, j) => (
                            <View key={j} style={styles.task} testID={`conf-task-${i}-${j}`}>
                              <View style={styles.taskHead}>
                                <MaterialCommunityIcons name={t.done ? "checkbox-marked" : "checkbox-blank-outline"} size={24} color={t.done ? colors.success : colors.muted} />
                                <Text style={[styles.t, { flex: 1 }]}>{t.descricao}{t.done ? " — enviado" : ""}</Text>
                              </View>
                              {!t.done ? (
                                <View style={styles.row}>
                                  <View style={{ flex: 1 }}><PrimaryButton testID={`conf-task-photo-${i}-${j}`} title="Foto" variant="outline" loading={busy === `doc-${i}-${j}`} disabled={!!busy} onPress={() => sendDoc(i, j, t, true)} /></View>
                                  <View style={{ flex: 1 }}><PrimaryButton testID={`conf-task-pdf-${i}-${j}`} title="PDF" variant="outline" disabled={!!busy} onPress={() => sendDoc(i, j, t, false)} /></View>
                                </View>
                              ) : null}
                            </View>
                          ))}
                        </View>
                      ) : null}
                    </View>
                  </View>
                );
              })}
              </Recolhivel>
              {last.result.conclusao ? <Balao titulo="Conclusão" icone="gavel" texto={last.result.conclusao + (last.result.normas?.length ? `\n\nBase: ${last.result.normas.join(" · ")}` : "")} testID="conference-conclusao" /> : null}
              {last.result.conclusao_especial?.possibilidade ? <Balao titulo={`Tempo especial: ${last.result.conclusao_especial.possibilidade}`} icone="shield-check-outline" texto={last.result.conclusao_especial.fundamento || ""} previa={false} testID="conference-especial" /> : null}
              {last.result.pontos_favoraveis?.length ? (
                <Recolhivel titulo={`Pontos a seu favor (${last.result.pontos_favoraveis.length})`} cor={colors.success} testID="conference-favoraveis">
                  {last.result.pontos_favoraveis.map((x, i) => <Text key={i} style={styles.t}>• {x}</Text>)}
                </Recolhivel>
              ) : null}
              {last.result.sintese?.length ? (
                <Recolhivel titulo="Síntese matemática" resumo={`${last.result.sintese.length} item(ns) que mudam o resultado`} testID="conference-sintese">
                  {last.result.sintese.map((s, i) => <Text key={i} style={styles.t}>• {s.item}: <Text style={{ fontWeight: "800" }}>{s.efeito}</Text></Text>)}
                </Recolhivel>
              ) : null}
              {last.result.criterios?.length ? <CriteriosLista itens={last.result.criterios} testID="conference-criterios" /> : null}
              <QuadroTempo onMudou={() => setRegrasV((v) => v + 1)} testID="conference-quadro" />
              <RegrasTabela key={`regras-${regrasV}`} url={`/conference/${last.conf_id}/regras`} testID="conference-regras" />
              {last.result.reanalise ? (
                <Recolhivel titulo="Nova análise com os seus documentos" resumo={last.result.reanalise.beneficio} testID="conference-reanalise">
                  {last.result.reanalise.explicacao ? <Text style={styles.t}>{last.result.reanalise.explicacao}</Text> : null}
                  {last.result.reanalise.aproveitados?.length ? <Text style={styles.small}>Pode ser usado: {last.result.reanalise.aproveitados.join("; ")}</Text> : null}
                  {last.result.reanalise.nao_aproveitados?.length ? <Text style={styles.small}>Ainda não pode ser usado: {last.result.reanalise.nao_aproveitados.join("; ")}</Text> : null}
                </Recolhivel>
              ) : null}
              <TempoConferido testID="conference-tempo" />
              <OfertasPagas slugs={CONECTADOS.conferencia} titulo="Deixe sua conferência mais completa" testID="conference-conectados" />
              <PrimaryButton testID="conference-pdf" title="Baixar relatório em PDF" variant="secondary" onPress={pdf}
                icon={<MaterialCommunityIcons name="file-pdf-box" size={24} color={colors.brandPrimary} />} />
              <Recolhivel titulo="Outros documentos" resumo="Parecer em Word ou PDF e a conferência regra por regra" testID="conference-outros-docs">
              <Text style={styles.small} testID="conference-aviso-parecer">Parecer: documento técnico-jurídico destinado ao advogado ou ao escritório, para revisar, assinar e juntar ao pedido ou ao processo. O Word é editável; o relatório em PDF é para você entender o resultado.</Text>
              <PrimaryButton testID="conference-parecer-docx" title="Parecer em Word" variant="outline" onPress={() => parecer("docx")} />
              <PrimaryButton testID="conference-parecer-pdf" title="Parecer em PDF" variant="outline" onPress={() => parecer("pdf")} />
              {(last.result as any).motor_id ? <PrimaryButton testID="conference-motor-pdf" title="Conferência regra por regra (PDF)" variant="outline"
                onPress={async () => { const t = await getToken(); baixarPdf(`${API_URL}/api/conferencia/motor/${(last.result as any).motor_id}/pdf?token=${encodeURIComponent(t || "")}`, "Conferência do CNIS / PPP"); }}
                icon={<MaterialCommunityIcons name="file-check-outline" size={24} color={colors.brandPrimary} />} /> : null}
              {last.result.in128 ? <Text style={styles.small} testID="conference-in128">IN 128 usada: atualizada em {last.result.in128.atualizada_em} ({last.result.in128.ultima_norma}){last.result.in128.status === "ok" ? "" : " — portal indisponível na hora; usada a última versão conferida"}</Text> : null}
              </Recolhivel>
              <Text style={styles.small}>Estimativas geradas por software com base na Lei 8.213/91 e na IN PRES/INSS 128/2022. Não são parecer jurídico e não substituem advogado.</Text>
            </View>
          ) : null}
        </>)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  wallet: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.sm },
  link: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  item: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  tasks: { gap: spacing.xs, marginTop: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  task: { gap: 6 },
  taskHead: { flexDirection: "row", alignItems: "flex-start", gap: 6 },
  conclusion: { gap: spacing.xs, marginTop: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
});
