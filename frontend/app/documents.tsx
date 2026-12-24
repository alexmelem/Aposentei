import { DocLampada } from "@/src/components/DocLampada";
import { useCallback, useEffect, useRef, useState } from "react";
import { GuiaDocs } from "@/src/components/servico/GuiaUso";
import { AiNotice } from "@/src/components/AiNotice";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useLocalSearchParams, useRouter, useSegments } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ConsultasLista } from "@/src/components/consultas/ConsultasLista";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { aoTerminarLeitura, lerEmFundo } from "@/src/utils/leituras";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { FotoGuiada } from "@/src/components/servico/FotoGuiada";
import { DocsResponsibility } from "@/src/components/PreviewNotice";
import { ReportAnswer } from "@/src/components/ReportAnswer";
import { LaudoCheck, type LaudoCheckData } from "@/src/components/LaudoCheck";
import { msgErro } from "@/src/utils/erro";

const KINDS = [
  // Só os documentos usados pelos nove serviços do consumidor (relatório, revisão, pagamento não recebido, simulação, recurso e perícia)
  { key: "cnis", label: "CNIS (extrato INSS)", cat: "comprovacao" },
  { key: "ctps", label: "Carteira de trabalho", cat: "comprovacao" },
  { key: "ppp", label: "PPP (atividade especial)", cat: "comprovacao" },
  { key: "carta_inss", label: "Carta do INSS (concessão ou negativa)", cat: "comprovacao" },
  { key: "extrato_pagamento", label: "Extrato de pagamento do benefício", cat: "comprovacao" },
  { key: "guia_inss", label: "Guia de pagamento do INSS (GPS, carnê ou DAS)", cat: "comprovacao" },
  { key: "ctc", label: "CTC – Certidão de Tempo de Contribuição (servidor)", cat: "comprovacao" },
  { key: "ficha_financeira", label: "Ficha financeira do órgão (servidor)", cat: "comprovacao" },
  { key: "certidao_ingresso", label: "Certidão de ingresso no serviço público", cat: "comprovacao" },
  { key: "declaracao_magisterio", label: "Declaração de magistério", cat: "comprovacao" },
  { key: "autodeclaracao_rural", label: "Autodeclaração rural", cat: "comprovacao" },
  { key: "decisao_junta", label: "Decisão da Junta de Recursos (recurso negado)", cat: "comprovacao" },
  { key: "laudo", label: "Laudo médico (perícia)", cat: "medicos" },
  { key: "atestado", label: "Atestado médico", cat: "medicos" },
  { key: "exame", label: "Exames", cat: "medicos" },
  { key: "rg", label: "RG ou CNH", cat: "pessoais" },
  { key: "outros", label: "Outro", cat: "outros" },
];
const CATS = [
  { key: "pessoais", label: "Documentos pessoais", icon: "card-account-details" },
  { key: "medicos", label: "Documentos médicos", icon: "medical-bag" },
  { key: "comprovacao", label: "Documentos de comprovação", icon: "file-certificate" },
  { key: "outros", label: "Outros", icon: "folder" },
];
const catOf = (k: string) => KINDS.find((x) => x.key === k)?.cat || "outros";
type Req = { kind: string; title: string; required: boolean; done: boolean };
const GENERATED: Record<string, string> = { procuracao: "Procuração (gerada)", termo_representacao: "Termo de Representação (gerado)", declaracao: "Declaração de contratação (gerada)", autorizacao_desconto: "Autorização de débito PrevSempre (gerada)", contrato_adesao: "Contrato de adesão — Termos Gerais (gerado)",
  termo_responsabilidade: "Termo de responsabilidade (gerado)", declaracao_outro_regime: "Declaração de outro regime (gerada)", autodeclaracao_rural: "Autodeclaração rural (gerada)",
  declaracao_uniao_dependentes: "Declaração de união/dependentes (gerada)", declaracao_grupo_familiar: "Declaração do grupo familiar (gerada)", carta_ppp: "Carta para a empresa pedir o PPP (gerada)" };

type Doc = { doc_id: string; kind: string; filename: string; created_at: string; analysis?: string | null; detected_type?: string | null; content_type: string; laudo_check?: LaudoCheckData | null };

export default function Documents() {
  const segs = useSegments();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { kind: qKind } = useLocalSearchParams<{ kind?: string }>();
  const [kind, setKind] = useState(qKind || "rg");
  const [todos, setTodos] = useState(!!qKind);  // lista completa de tipos fica recolhida
  const [cats, setCats] = useState<string[]>([...CATS.map((c) => c.key), "gerados"]);  // categorias já abertas, para a lixeira de cada arquivo ficar à vista
  const [reqs, setReqs] = useState<{ required: Req[]; optional: Req[] }>({ required: [], optional: [] });
  const [notice, setNotice] = useState<string | null>(null);
  const [problema, setProblema] = useState<{ tipo: string; titulo: string; texto: string; dica?: string | null } | null>(null);
  const scrollRef = useRef<any>(null);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setDocs(await api<Doc[]>("/documents")); } catch {}
    api<any>("/doc-requirements").then((r) => setReqs({ required: r.required || [], optional: r.optional || [] })).catch(() => {});
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => aoTerminarLeitura((l) => {  // leitura terminou: atualiza a lista e mostra o problema aqui também
    load();
    if (l.problema) { setProblema(l.problema as any); scrollRef.current?.scrollTo({ y: 0, animated: true }); }
    else if (l.notice) setNotice(l.notice);
  }), [load]);

  const sendFile = async (uri: string, name: string, mimeType: string, lote?: string) => {
    if (!lote) { setError(null); setNotice(null); setProblema(null); }  // em lote, o aviso de uma página não some na próxima
    setBusy(lote ? `Enviando ${lote}...` : "Enviando documento...");
    try {
      const token = await getToken();
      const res = await uploadForm(`${API_URL}/api/upload`, {
        headers: { Authorization: `Bearer ${token}` },
        fields: { kind },
        files: { file: { uri, name, mimeType } },
      });
      if (!res.ok) throw new Error(String(res.status));
      const doc = await res.json();
      if (mimeType.startsWith("image/") || mimeType === "application/pdf") {  // a leitura segue em segundo plano; o aviso aparece em qualquer tela
        await lerEmFundo(doc.doc_id, KINDS.find((k) => k.key === kind)?.label || name).catch(() => setError("Documento salvo, mas a leitura automática falhou."));
      }
      await load();
    } catch { setError("Não foi possível enviar. Tente de novo."); }
    finally { setBusy(null); }
  };

  // câmera com moldura (a própria tela da câmera explica e pede a permissão)
  const [guiada, setGuiada] = useState(false);
  const takePhoto = () => setGuiada(true);

  const pickGallery = async () => {
    // várias fotos de uma vez (ex.: todas as páginas do carnê do INSS): cada página vira um documento e a leitura junta tudo
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.6, allowsMultipleSelection: true, selectionLimit: 30 });
    if (r.canceled || !r.assets?.length) return;
    if (r.assets.length > 1) { setError(null); setNotice(null); setProblema(null); }
    for (const [i, a] of r.assets.entries()) {
      await sendFile(a.uri, a.fileName || `foto_${i + 1}.jpg`, a.mimeType || "image/jpeg", r.assets.length > 1 ? `${i + 1} de ${r.assets.length}` : undefined);
    }
    if (r.assets.length > 1) setNotice(`${r.assets.length} fotos enviadas.`);
  };

  const pickPdf = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    await sendFile(a.uri, a.name || "documento.pdf", a.mimeType || "application/pdf");
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Meus documentos" noBack={segs[0] === "(tabs)"} />
      <FotoGuiada visible={guiada} onClose={() => setGuiada(false)} onFoto={(f) => sendFile(f.uri, f.name, f.mimeType)} titulo={kind === "cnis" ? "o CNIS" : kind === "ctps" ? "a página da carteira" : "o documento"} />
      <ScrollView ref={scrollRef} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: insets.bottom + spacing.xl }}>
        <ConsultasLista modo="consumidor" limite={30} titulo="Consultas em andamento" testID="docs-consultas" />
        <GuiaDocs testID="documentos-como-obter" />
        {problema ? (
          <View style={styles.problema} testID={`doc-problema-${problema.tipo}`} accessibilityLiveRegion="assertive">
            <Text style={styles.problemaT} accessibilityRole="header">{problema.titulo}</Text>
            <Text style={styles.problemaS}>{problema.texto}</Text>
            {problema.dica ? <Text style={styles.problemaS}>Dica: {problema.dica}</Text> : null}
            <PrimaryButton testID="doc-problema-nova-foto" title="Enviar outra foto" onPress={() => { setProblema(null); takePhoto(); }} />
            <Pressable testID="doc-problema-fechar" onPress={() => setProblema(null)} style={{ minHeight: 48, justifyContent: "center", alignSelf: "center" }}><Text style={styles.problemaLink}>Entendi</Text></Pressable>
          </View>
        ) : null}
        <AiNotice />
        <DocsResponsibility testID="documents-responsibility" />
        <Text style={styles.label}>1. Que documento é?</Text>
        {[["Obrigatórios para o seu pedido", reqs.required], ["Opcionais (ajudam o pedido)", reqs.optional]].map(([title, list]: any) => list.length ? (
          <View key={title} style={{ gap: spacing.sm }} testID={title.startsWith("Obr") ? "docs-required" : "docs-optional"}>
            <Text style={styles.sub}>{title}</Text>
            <View style={styles.kinds}>
              {list.map((r: Req) => (
                <Pressable key={r.kind} testID={`doc-req-${r.kind}`} onPress={() => setKind(r.kind)} style={[styles.kind, kind === r.kind && styles.kindOn, r.done && kind !== r.kind && styles.kindDone]}>
                  <Text style={[styles.kindText, kind === r.kind && styles.kindTextOn]}>{r.done ? "✔ " : ""}{r.title}</Text>
                </Pressable>
              ))}
            </View>
          </View>
        ) : null)}
        <Pressable testID="docs-todos-tipos" onPress={() => setTodos(!todos)} style={styles.toggle} accessibilityRole="button" accessibilityState={{ expanded: todos }}>
          <Text style={[styles.sub, { flex: 1 }]}>Outro tipo de documento</Text>
          <MaterialCommunityIcons name={todos ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
        </Pressable>
        {todos && CATS.map((c) => (
          <View key={c.key} style={styles.kinds}>
            {KINDS.filter((k) => k.cat === c.key).map((k) => (
              <Pressable key={k.key} testID={`doc-kind-${k.key}`} onPress={() => setKind(k.key)} style={[styles.kind, kind === k.key && styles.kindOn]}>
                <Text style={[styles.kindText, kind === k.key && styles.kindTextOn]}>{k.label}</Text>
              </Pressable>
            ))}
          </View>
        ))}
        <DocLampada kind={kind} nome={KINDS.find((k) => k.key === kind)?.label} testID={`doc-lampada-${kind}`} />
        <Text style={styles.label}>2. Envie o documento</Text>
        {busy ? (
          <View style={styles.busy} testID="doc-busy"><ActivityIndicator size="large" color={colors.brandPrimary} /><Text style={styles.busyText}>{busy}</Text></View>
        ) : (
          <>
            <PrimaryButton testID="doc-take-photo" title="Tirar foto" onPress={takePhoto} icon={<MaterialCommunityIcons name="camera" size={28} color="#FFFFFF" />} />
            <PrimaryButton testID="doc-pick-gallery" title="Escolher da galeria" variant="secondary" onPress={pickGallery} icon={<MaterialCommunityIcons name="image" size={28} color="#FFFFFF" />} />
            <PrimaryButton testID="doc-pick-file" title="Enviar arquivo PDF" variant="outline" onPress={pickPdf} icon={<MaterialCommunityIcons name="file-pdf-box" size={28} color={colors.brandPrimary} />} />
          </>
        )}
        {error ? <Text style={styles.err} testID="doc-error">{error}</Text> : null}
        {notice ? <View style={styles.notice} testID="doc-notice"><MaterialCommunityIcons name="folder-move" size={28} color={colors.warning} /><Text style={styles.noticeT}>{notice}</Text></View> : null}
        <HelpButton step="Anexar documentos" testID="documents-help" />

        <Text style={styles.label}>Documentos enviados ({docs.length})</Text>
        {docs.length === 0 ? <Text style={styles.empty} testID="docs-empty">Nenhum documento ainda.</Text> : <Text style={styles.empty} testID="docs-dica-lixeira">Para excluir um arquivo, toque na lixeira ao lado dele.</Text>}
        {CATS.map((c) => {
          const list = docs.filter((d) => !GENERATED[d.kind] && catOf(d.kind) === c.key);
          return list.length ? (
            <View key={c.key} style={{ gap: spacing.sm }} testID={`docs-cat-${c.key}`}>
              <Pressable testID={`docs-cat-toggle-${c.key}`} onPress={() => setCats((x) => (x.includes(c.key) ? x.filter((y) => y !== c.key) : [...x, c.key]))} style={[styles.catHead, styles.toggle]} accessibilityRole="button" accessibilityState={{ expanded: cats.includes(c.key) }}>
                <MaterialCommunityIcons name={c.icon as any} size={26} color={colors.brandPrimary} />
                <Text style={[styles.sub, { flex: 1 }]}>{c.label} ({list.length})</Text>
                <MaterialCommunityIcons name={cats.includes(c.key) ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
              </Pressable>
              {cats.includes(c.key) ? list.map((d) => <DocCard key={d.doc_id} d={d} onApagado={load} />) : null}
            </View>
          ) : null;
        })}
        {docs.some((d) => GENERATED[d.kind]) ? (
          <Pressable testID="docs-cat-toggle-gerados" onPress={() => setCats((x) => (x.includes("gerados") ? x.filter((y) => y !== "gerados") : [...x, "gerados"]))} style={[styles.catHead, styles.toggle]} accessibilityRole="button" accessibilityState={{ expanded: cats.includes("gerados") }}>
            <MaterialCommunityIcons name="file-document-edit-outline" size={26} color={colors.brandPrimary} />
            <Text style={[styles.sub, { flex: 1 }]}>Cartas geradas pelo app ({docs.filter((d) => GENERATED[d.kind]).length})</Text>
            <MaterialCommunityIcons name={cats.includes("gerados") ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
          </Pressable>
        ) : null}
        {cats.includes("gerados") ? docs.filter((d) => GENERATED[d.kind]).map((d) => <DocCard key={d.doc_id} d={d} onApagado={load} gerado />) : null}
      </ScrollView>
    </View>
  );
}

function DocCard({ d, onApagado, gerado }: { d: Doc; onApagado?: () => void; gerado?: boolean }) {
  const [confirma, setConfirma] = useState(false);
  const [apagando, setApagando] = useState(false);
  const [erroApagar, setErroApagar] = useState("");
  const apagar = async () => {
    setApagando(true); setErroApagar("");
    try { await api(`/documents/${d.doc_id}`, { method: "DELETE" }); onApagado?.(); }
    catch (e: any) { setErroApagar(msgErro(e, "Não foi possível excluir agora. Tente de novo.")); setApagando(false); }
  };
  const label = GENERATED[d.kind] || KINDS.find((k) => k.key === d.kind)?.label || d.kind;
  const analysis = (d.analysis || "").replace(/\*\*/g, "");
  const resumo = analysis.match(/RESUMO:\s*([\s\S]*?)(\n[A-Z_]+:|$)/)?.[1]?.trim();
  const beneficio = analysis.match(/BENEFICIO:\s*(.*)/)?.[1]?.trim();
  const qualidade = analysis.match(/QUALIDADE:\s*(.*)/)?.[1]?.trim();
  const dados = analysis.match(/DADOS:\s*(.*)/)?.[1]?.trim();
  const dica = analysis.match(/DICA_FOTO:\s*(.*)/)?.[1]?.trim();
  const bad = qualidade?.toLowerCase().startsWith("ruim");
  return (
    <View style={styles.doc} testID={`doc-${d.doc_id}`}>
      <View style={styles.docHead}>
        <MaterialCommunityIcons name={d.content_type.startsWith("image/") ? "file-image" : "file-document"} size={32} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={styles.docTitle}>{label}</Text>
          <Text style={styles.docDate}>{new Date(d.created_at).toLocaleDateString("pt-BR")}</Text>
        </View>
        {analysis ? <MaterialCommunityIcons name={bad ? "alert-circle" : "check-circle"} size={30} color={bad ? colors.warning : colors.success} />
          : (d as any).leitura_status === "lendo" ? <View style={{ flexDirection: "row", alignItems: "center", gap: 4 }} testID={`doc-lendo-${d.doc_id}`}><ActivityIndicator color={colors.brandPrimary} /><Text style={styles.docDate}>Lendo…</Text></View> : null}
        {onApagado && !confirma ? (
          <Pressable testID={`doc-excluir-${d.doc_id}`} onPress={() => setConfirma(true)} style={styles.lixo} accessibilityRole="button" accessibilityLabel={`Excluir ${label}`}>
            <MaterialCommunityIcons name="trash-can-outline" size={26} color={colors.error} />
          </Pressable>
        ) : null}
      </View>
      {confirma ? (
        <View style={styles.confirma} testID={`doc-excluir-confirma-${d.doc_id}`}>
          <Text style={styles.docText}>{gerado ? "Excluir este documento da sua pasta? Se precisar dele de novo, gere outra vez no app." : "Excluir este arquivo? Ele sai da sua pasta e não entra mais nas próximas análises."}</Text>
          {erroApagar ? <Text style={[styles.docText, { color: colors.error }]}>{erroApagar}</Text> : null}
          <View style={{ flexDirection: "row", gap: 8 }}>
            <Pressable testID={`doc-excluir-sim-${d.doc_id}`} onPress={apagar} disabled={apagando} style={[styles.confBtn, { backgroundColor: colors.error }]} accessibilityRole="button">
              {apagando ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={styles.confT}>Excluir</Text>}
            </Pressable>
            <Pressable testID={`doc-excluir-nao-${d.doc_id}`} onPress={() => { setConfirma(false); setErroApagar(""); }} style={[styles.confBtn, { backgroundColor: colors.surfaceTertiary }]} accessibilityRole="button">
              <Text style={[styles.confT, { color: colors.onSurface }]}>Cancelar</Text>
            </Pressable>
          </View>
        </View>
      ) : null}
      {resumo ? <Text style={styles.docText}>{resumo}</Text> : analysis ? <Text style={styles.docText}>{analysis}</Text> : null}
      {resumo || analysis ? <ReportAnswer screen="Análise de documento" content={resumo || analysis} testID={`doc-report-${d.doc_id}`} /> : null}
      {beneficio ? <Text style={styles.docBen}>Ajuda no pedido de: {beneficio}</Text> : null}
      {dados && dados !== "-" ? <Text style={styles.docText} testID={`doc-data-${d.doc_id}`}>Dados lidos: {dados}</Text> : null}
      {d.laudo_check ? <LaudoCheck check={d.laudo_check} testID={`doc-laudo-check-${d.doc_id}`} /> : null}
      {bad ? <Text style={styles.docBad} testID={`doc-photo-tip-${d.doc_id}`}>A foto não ficou boa. {dica && dica !== "-" ? dica : "Tire outra com mais luz, sem reflexo, com o documento inteiro e em foco."}</Text> : null}
      {resumo ? <ListenButton text={`${resumo}. ${beneficio ? "Ajuda no pedido de " + beneficio : ""}`} testID={`doc-listen-${d.doc_id}`} /> : null}
      <Pressable testID={`doc-open-${d.doc_id}`} onPress={async () => { const t = await getToken(); Linking.openURL(`${API_URL}/api/files/${d.doc_id}?token=${encodeURIComponent(t || "")}`); }} style={styles.openBtn}>
        <MaterialCommunityIcons name="eye" size={22} color={colors.brandPrimary} /><Text style={styles.openText}>Abrir</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  lixo: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  confirma: { gap: 8, padding: 12, borderRadius: 12, borderWidth: 1, borderColor: colors.error },
  confBtn: { flex: 1, minHeight: 48, borderRadius: 12, alignItems: "center", justifyContent: "center" },
  confT: { fontSize: 16, fontWeight: "700", color: colors.onBrandPrimary },
  toggle: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  problema: { gap: spacing.sm, padding: spacing.lg, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  problemaT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  problemaS: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
  problemaLink: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  root: { flex: 1, backgroundColor: colors.surface },
  label: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  catHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  kindDone: { borderColor: colors.success },
  notice: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  noticeT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24, fontWeight: "600" },
  kinds: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kind: { minHeight: 56, maxWidth: "100%", paddingHorizontal: spacing.md, paddingVertical: spacing.xs, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, justifyContent: "center" },
  kindOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  kindText: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface, flexShrink: 1 },
  kindTextOn: { color: colors.onBrandPrimary },
  busy: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, backgroundColor: colors.surfaceSecondary, borderRadius: radius.md },
  busyText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  permBox: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, gap: spacing.sm },
  permText: { fontSize: fontSize.base, color: colors.onSurface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  empty: { fontSize: fontSize.base, color: colors.muted },
  doc: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "flex-start" },
  docHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm, alignSelf: "stretch" },
  docTitle: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  docDate: { fontSize: fontSize.sm, color: colors.muted },
  docText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  docBen: { fontSize: fontSize.base, color: colors.brandPrimary, fontWeight: "700" },
  docBad: { fontSize: fontSize.base, color: colors.warning, fontWeight: "700" },
  openBtn: { flexDirection: "row", gap: 6, alignItems: "center", minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 2, borderColor: colors.brandPrimary },
  openText: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
