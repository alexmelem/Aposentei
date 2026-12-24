import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { baixarPdf } from "@/src/utils/baixarPdf";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm, LocalFile } from "@/src/utils/upload";
import { msgErro } from "@/src/utils/erro";
import { EnviarDoc } from "./EnviarDoc";
import { RelatorioEspecial } from "./RelatorioEspecial";
import { ArquivoEnviado } from "./ArquivoEnviado";

const SLOTS = [
  { kind: "cnis", t: "CNIS com remunerações", d: "PDF do Meu INSS (Relações Previdenciárias e Remunerações)", obr: true, varios: false },
  { kind: "ctps", t: "Carteira de Trabalho", d: "Fotos das páginas de contrato ou PDF da Carteira Digital", obr: true, varios: true },
  { kind: "ppp", t: "PPP de cada empresa", d: "PDF ou fotos de todas as páginas, com assinatura", obr: true, varios: true },
  { kind: "ltcat", t: "LTCAT (se houver)", d: "Laudo do ambiente de trabalho, pedido ao RH junto com o PPP", obr: false, varios: true },
] as const;

/** Tempo especial: primeiro anexa o CNIS, a carteira, o PPP e o LTCAT (se houver), depois o app analisa tudo junto e emite o relatório. */
export function AnaliseEspecial({ modo, caseId, slug = "relatorio-caso-especial", testID }: { modo: "consumidor" | "espaco"; caseId?: string; slug?: string; testID: string }) {
  const base = modo === "consumidor" ? "/tempo-especial/consumidor" : "/office/tempo-especial";
  const [enviados, setEnviados] = useState<Record<string, any[]>>({});  // consumidor: o que já está em Meus documentos
  const [cq, setCq] = useState<any>(null);  // espaço: consulta em andamento (arquivos guardados no servidor, não somem ao recarregar)
  const [anexando, setAnexando] = useState<string | null>(null);
  const [job, setJob] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const timer = useRef<any>(null);

  const carregarDocs = useCallback(() => {
    if (modo !== "consumidor") return;
    api<any[]>("/documents").then((ds) => {
      const n: Record<string, any[]> = {};
      for (const d of ds || []) (n[d.kind] = n[d.kind] || []).push(d);
      setEnviados(n);
    }).catch(() => {});
  }, [modo]);
  const acompanhar = useCallback((id: string) => {
    clearTimeout(timer.current);
    api<any>(`${base}/${id}`).then((o) => {
      setJob(o);
      if (o.status === "processando") timer.current = setTimeout(() => acompanhar(id), 5000);
      else if (o.status === "erro") setErr(o.erro && /saldo/.test(o.erro) ? o.erro + (modo === "espaco" ? " O crédito desta análise foi devolvido." : "") : modo === "espaco" ? "Não foi possível concluir a análise. Confira se os arquivos estão legíveis e tente de novo. O crédito desta análise foi devolvido." : "Não foi possível concluir a análise. Confira se os arquivos estão legíveis e tente de novo.");
    }).catch(() => { timer.current = setTimeout(() => acompanhar(id), 8000); });
  }, [base, modo]);
  useEffect(() => {
    carregarDocs();
    if (modo === "consumidor") api<any>(`${base}/ultimo`).then((o) => { if (o?.te_id) { setJob(o); if (o.status === "processando") acompanhar(o.te_id); else if (o.status === "erro") setErr(o.erro || "Não foi possível concluir a análise. Confira se os arquivos estão legíveis e tente de novo."); } }).catch(() => {});
    else api<any>(`/office/consultas/servico/${slug}?case_id=${encodeURIComponent(caseId || "")}`).then((c) => {
      setCq(c?.consulta_id ? c : null);
      if (c?.te_id) acompanhar(c.te_id);
    }).catch(() => {});
    return () => clearTimeout(timer.current);
  }, [modo, base, slug, caseId, carregarDocs, acompanhar]);
  const doTipo = (k: string): any[] => (cq?.arquivos || []).filter((a: any) => a.kind === k);

  const tem = (k: string) => (modo === "consumidor" ? (enviados[k] || []).length : doTipo(k).length);
  // CNIS e PPP só contam como enviados depois de lidos (igual à lista do serviço)
  const lendo = (k: string) => modo === "consumidor" && (k === "cnis" || k === "ppp") && !!tem(k) && !(enviados[k] || []).some((d: any) => d.analysis);
  const faltam = SLOTS.filter((x) => x.obr && !tem(x.kind));
  const escolher = async (kind: string, varios: boolean) => {
    const p = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], multiple: varios, copyToCacheDirectory: true });
    if (p.canceled || !p.assets?.length) return;
    const novos: LocalFile[] = p.assets.slice(0, 6).map((a) => ({ uri: a.uri, name: a.name, mimeType: a.mimeType || (a.name?.toLowerCase().endsWith(".pdf") ? "application/pdf" : "image/jpeg") }));
    await anexar(kind, varios, novos, false);
  };
  // o servidor confere o nome e o CPF do cliente no PDF antes de guardar (sem IA, sem crédito); se for de outra pessoa, pergunta antes
  const [outro, setOutro] = useState<{ kind: string; varios: boolean; novos: LocalFile[]; texto: string } | null>(null);
  const anexar = async (kind: string, varios: boolean, novos: LocalFile[], forcar: boolean) => {
    setAnexando(kind); setErr(""); setOutro(null);
    try {
      if (!varios && cq) for (const a of doTipo(kind)) await api(`/office/consultas/${cq.consulta_id}/arquivos/${a.arq_id}`, { method: "DELETE" });
      const resp = await uploadForm(`${API_URL}/api/office/consultas/servico/${slug}/arquivos`, { fields: { kind, case_id: caseId || "", ...(forcar ? { forcar: "1" } : {}) }, files: { file: varios ? novos : novos.slice(0, 1) },
        headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await resp.json().catch(() => null);
      if (resp.status === 409 && j?.detail?.codigo === "TD-07") { setOutro({ kind, varios, novos, texto: j.detail.texto }); return; }
      if (!resp.ok) throw new Error(String(j?.detail || resp.status));
      setCq(j);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível anexar o arquivo. Envie PDF ou foto de até 15 MB.")); } finally { setAnexando(null); }
  };
  const limpar = async (kind: string) => {
    let c = cq;
    for (const a of doTipo(kind)) c = await api<any>(`/office/consultas/${cq.consulta_id}/arquivos/${a.arq_id}`, { method: "DELETE" }).catch(() => c);
    setCq(c);
  };
  const analisar = async () => {
    setBusy(true); setErr("");
    try {
      let r: any;
      if (modo === "consumidor") r = await api<any>(base, { method: "POST" });
      else {
        const resp = await uploadForm(`${API_URL}/api${base}`, { fields: { case_id: caseId || "", slug }, files: {}, headers: { Authorization: `Bearer ${await getToken()}` } });
        r = await resp.json().catch(() => null);
        if (!resp.ok) throw new Error(r?.detail && typeof r.detail === "object" ? r.detail.texto || JSON.stringify(r.detail) : String(r?.detail || `HTTP ${resp.status}`));
      }
      setJob({ te_id: r.te_id, status: "processando" });
      acompanhar(r.te_id);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível iniciar a análise agora.")); }
    finally { setBusy(false); }
  };
  const pdf = async () => baixarPdf(`${API_URL}/api${base}/${job.te_id}/pdf?token=${encodeURIComponent((await getToken()) || "")}`, "Análise de tempo especial");
  const parecer = async (formato: "docx" | "pdf") => baixarPdf(`${API_URL}/api${base}/${job.te_id}/parecer?formato=${formato}&token=${encodeURIComponent((await getToken()) || "")}`, "Análise de tempo especial");
  const rodando = job?.status === "processando";

  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h}>Análise de tempo especial</Text>
      <Text style={s.small}>Anexe os documentos e toque em analisar.</Text>
      {SLOTS.map((x) => (
        <View key={x.kind} style={[s.slot, !!tem(x.kind) && (lendo(x.kind) ? s.slotLendo : s.slotOk)]} testID={`${testID}-slot-${x.kind}`}>
          <MaterialCommunityIcons name={lendo(x.kind) ? "progress-clock" : tem(x.kind) ? "check-circle" : "file-upload-outline"} size={26}
            color={lendo(x.kind) ? colors.warning : tem(x.kind) ? colors.success : colors.brandPrimary} />
          <View style={{ flex: 1, gap: 4 }}>
            <Text style={s.t}>{x.t}</Text>
            {!tem(x.kind) ? <Text style={s.small} numberOfLines={2}>{x.d}</Text> : lendo(x.kind) ? <Text style={[s.small, { color: colors.warning }]} testID={`${testID}-lendo-${x.kind}`}>Enviado · aguardando a leitura</Text> : null}
            {modo === "consumidor"
              ? (enviados[x.kind] || []).map((d: any) => <ArquivoEnviado key={d.doc_id} a={{ doc_id: d.doc_id, nome: d.filename || d.nome || "arquivo", em: d.created_at }} onExcluido={carregarDocs} />)
              : doTipo(x.kind).map((f: any) => <ArquivoEnviado key={f.arq_id} a={{ doc_id: f.arq_id, nome: f.nome || "arquivo" }} caminho={`/office/consultas/${cq.consulta_id}/arquivos/${f.arq_id}`}
                  aviso="Excluir este arquivo? Ele sai desta análise e não entra mais quando você analisar de novo." onExcluido={(c) => c && setCq(c)} />)}
            {modo === "consumidor"
              ? <EnviarDoc kind={x.kind} onSent={carregarDocs} testID={`${testID}-enviar-${x.kind}`} />
              : (<View style={s.row}>
                  <Pressable testID={`${testID}-anexar-${x.kind}`} disabled={!!anexando} onPress={() => escolher(x.kind, x.varios)} style={s.mini} accessibilityRole="button">{anexando === x.kind ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.miniT}>{tem(x.kind) && x.varios ? "Anexar mais" : tem(x.kind) ? "Trocar" : "Anexar"}</Text>}</Pressable>
                  {tem(x.kind) ? <Pressable testID={`${testID}-limpar-${x.kind}`} onPress={() => limpar(x.kind)} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Remover</Text></Pressable> : null}
                </View>)}
          </View>
        </View>
      ))}
      <Pressable testID={`${testID}-analisar`} onPress={analisar} disabled={busy || rodando || faltam.length > 0} style={[s.btn, (busy || rodando || faltam.length > 0) && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{faltam.length ? `Falta anexar: ${faltam.map((x) => x.t).join(", ")}` : job?.status === "pronto" ? "Analisar de novo" : "Analisar todos os documentos"}</Text>}
      </Pressable>
      {rodando ? <View style={s.row} testID={`${testID}-rodando`}><ActivityIndicator color={colors.brandPrimary} /><Text style={[s.small, { flex: 1 }]}>Lendo e cruzando os documentos. Pode levar alguns minutos; pode sair desta tela.</Text></View> : null}
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      {outro ? (
        <View style={{ gap: spacing.xs }} testID={`${testID}-outro-titular`}>
          <Text style={[s.small, { color: colors.warning, fontWeight: "700" }]}>{outro.texto}</Text>
          <View style={s.row}>
            <Pressable onPress={() => anexar(outro.kind, outro.varios, outro.novos, true)} style={[s.btnO, { flex: 1 }]} testID={`${testID}-anexar-assim`} accessibilityRole="button"><Text style={s.btnOT}>Anexar mesmo assim</Text></Pressable>
            <Pressable onPress={() => setOutro(null)} style={[s.btnO, { flex: 1 }]} testID={`${testID}-anexar-cancelar`} accessibilityRole="button"><Text style={s.btnOT}>Cancelar</Text></Pressable>
          </View>
        </View>
      ) : null}
      {job?.status === "pronto" && job.resultado ? (<>
        <RelatorioEspecial r={job.resultado} testID={`${testID}-relatorio`} />
        <Pressable testID={`${testID}-pdf`} onPress={pdf} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar o relatório em PDF</Text></Pressable>
        <Text style={s.small} testID={`${testID}-aviso-relatorio`}>Relatório: para você e para levar ao INSS.</Text>
        {job.resultado.parecer ? (<>
          <Text style={[s.small, { fontWeight: "700" }]} testID={`${testID}-aviso-parecer`}>Parecer: para o advogado revisar e assinar (Word editável).</Text>
          <Pressable testID={`${testID}-parecer-docx`} onPress={() => parecer("docx")} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar o parecer em Word (editável)</Text></Pressable>
          <Pressable testID={`${testID}-parecer-pdf`} onPress={() => parecer("pdf")} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar o parecer em PDF</Text></Pressable>
        </>) : null}
      </>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  slot: { flexDirection: "row", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" },
  slotOk: { borderColor: colors.success },
  slotLendo: { borderColor: colors.warning },
  mini: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  miniT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm },
  linkT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
});
