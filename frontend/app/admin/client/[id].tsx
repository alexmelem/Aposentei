import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { useConfig } from "@/src/utils/config";
import { uploadForm } from "@/src/utils/upload";
import * as DocumentPicker from "expo-document-picker";
import { waDigits, waLink } from "@/src/utils/whatsapp";
import { BpcFamilyResult } from "@/src/components/BpcFamilyResult";

/** Mensagem simples (frases curtas) pedindo os documentos que o advogado requisitou e ainda não chegaram. */
const reqMessage = (name: string | undefined, r: any) => {
  const docs: string[] = r.items.filter((i: any) => !i.received).map((i: any) => i.label);
  return `Olá, ${(name || "").split(" ")[0] || "tudo bem"}! Aqui é da equipe Aposentei!\n\n` +
    `O advogado do seu caso precisa ${docs.length === 1 ? "deste documento" : "destes documentos"}:\n` + docs.map((x) => `• ${x}`).join("\n") +
    (r.note ? `\n\nObservação: ${r.note}` : "") +
    "\n\nPeça na empresa ou no órgão onde você trabalhou.\n\nDepois, é fácil enviar:\n1. Abra o aplicativo.\n2. Toque em “Meu pedido”.\n3. Toque no documento que falta.\n4. Tire uma foto ou escolha o arquivo.\n\nPrecisa de ajuda? Responda esta mensagem.";
};

const ERR: Record<string, string> = {
  cliente_sem_cpf: "Cadastre o CPF do cliente antes.",
  cliente_sem_adesao: "O cliente ainda não aceitou o termo de adesão.",
  asaas_not_configured: "Asaas não está configurado (falta a chave).",
  ja_cobrado: "Todas as parcelas do plano já foram emitidas.",
  beneficio_nao_concedido: "Marque primeiro o andamento como \"Benefício aprovado\".",
  contrato_rescindido: "O cliente rescindiu o contrato antes da aprovação: não há parcelas do plano a emitir.",
};

export default function AdminClient() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const appCfg = useConfig();
  const [d, setD] = useState<any>(null);
  const retroPct = Number(d?.adhesion?.with_lawyer ? (d?.adhesion?.retro_pct ?? appCfg?.retro_pct ?? 20) : (appCfg?.retro_pct_self ?? 10));
  const [name, setName] = useState("");
  const [cpf, setCpf] = useState("");
  const [phone, setPhone] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [busy, setBusy] = useState(false);
  const [contest, setContest] = useState("");
  const [pppText, setPppText] = useState("");
  const [pppConfirm, setPppConfirm] = useState(false);
  const [lawyers, setLawyers] = useState<any[]>([]);
  const [pppLawyer, setPppLawyer] = useState("");
  useFocusEffect(useCallback(() => { api<any[]>("/admin/lawyers").then(setLawyers).catch(() => {}); }, []));
  const [reqItems, setReqItems] = useState<string[]>(["ppp", "contrato_trabalho"]);
  const [reqNote, setReqNote] = useState("");
  const [retro, setRetro] = useState("");
  const [retroOk, setRetroOk] = useState(false);
  const retroValue = (() => { const t = retro.trim(); const n = Number(t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t); return Number.isFinite(n) ? n : 0; })();
  const billRetro = async () => {
    const v = retroValue;
    if (!v || v <= 0) return setMsg({ ok: false, text: "Digite o valor retroativo recebido pelo cliente." });
    if (!retroOk) return setRetroOk(true);
    setRetroOk(false);
    setBusy(true); setMsg(null);
    try { const r = await api<any>(`/admin/clients/${id}/retroativo`, { method: "POST", body: JSON.stringify({ valor: v }) }); setRetro(""); setMsg({ ok: true, text: `Cobrança de R$ ${Number(r.value).toFixed(2).replace(".", ",")} emitida e cliente avisado.` }); await load(); }
    catch (e: any) { setMsg({ ok: false, text: ({ valor_invalido: "Valor inválido.", percentual_zero: "O percentual do retroativo está em 0% nos Ajustes.", sem_apoio_juridico: "Só para clientes do Apoio Jurídico.", sem_plano_retroativo: "Este cliente não tem plano com percentual sobre os atrasados.", retroativo_ja_cobrado: "O percentual do retroativo já foi cobrado.", cpf_obrigatorio: "Cadastre o CPF do cliente antes." } as any)[e.message] || "Erro ao emitir a cobrança." }); }
    finally { setBusy(false); }
  };
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [gov, setGov] = useState<any>(null);
  const [caseInfo, setCaseInfo] = useState<any>(null);
  const [caseStatus, setCaseStatus] = useState<string | null>(null);
  const [confirmDel, setConfirmDel] = useState(false);
  const router = useRouter();
  const removeClient = async () => {
    setBusy(true);
    try { await api(`/admin/clients/${id}`, { method: "DELETE" }); router.replace({ pathname: "/admin", params: { tab: "clientes" } }); }
    catch (e: any) { setMsg({ ok: false, text: e.message === "nao_pode_excluir_admin" ? "Administradores não podem ser excluídos aqui." : "Não foi possível excluir." }); setConfirmDel(false); }
    finally { setBusy(false); }
  };
  const [caseText, setCaseText] = useState("");
  const [protocolo, setProtocolo] = useState("");
  const [caseWhen, setCaseWhen] = useState("");
  const [caseMsg, setCaseMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [casePlace, setCasePlace] = useState("");
  useFocusEffect(useCallback(() => { api<any>(`/admin/clients/${id}/case`).then((c) => { setCaseInfo(c); setProtocolo(c.case?.protocolo || ""); setCaseStatus((s) => s ?? c.case?.status ?? null); }).catch(() => {}); }, [id]));
  const saveCase = async () => {
    if (!caseStatus) return;
    setBusy(true); setCaseMsg(null);
    try {
      await api(`/admin/clients/${id}/case-update`, { method: "POST", body: JSON.stringify({ status: caseStatus, text: caseText, protocolo, when: caseWhen || undefined, place: casePlace || undefined }) });
      const mail = ["deferido", "indeferido", "pericia_agendada", "avaliacao_social_agendada"].includes(caseStatus);
      setCaseMsg({ ok: true, text: mail ? "Andamento atualizado. Cliente avisado no app e por e-mail." : "Andamento atualizado. Cliente avisado no app." }); setCaseText(""); setCaseWhen(""); setCasePlace("");
      setCaseInfo(await api(`/admin/clients/${id}/case`));
    } catch { setCaseMsg({ ok: false, text: "Erro ao atualizar andamento." }); } finally { setBusy(false); }
  };

  const showGov = async () => {
    try { setGov(await api(`/admin/clients/${id}/gov-credentials`)); } catch { setMsg({ ok: false, text: "O cliente ainda não cadastrou o acesso gov.br." }); }
  };
  const genDocs = async () => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/clients/${id}/legal-docs`, { method: "POST" }); setMsg({ ok: true, text: "Documentos gerados e salvos." }); await load(); }
    catch { setMsg({ ok: false, text: "Erro ao gerar documentos." }); } finally { setBusy(false); }
  };

  const load = useCallback(async () => {
    const r = await api<any>(`/admin/clients/${id}`);
    setD(r); setName(r.user.name || ""); setCpf(r.user.cpf || ""); setPhone(r.user.phone || ""); setIsAdmin(r.user.role === "admin");
    setPppText((t) => t || (r.ppp?.[0]?.status === "pago" ? r.ppp[0].draft || "" : ""));
  }, [id]);
  const pppAct = async (path: string, body: any, okText: string) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/admin/ppp/${d.ppp[0].ppp_id}/${path}`, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      if (r?.draft) setPppText(r.draft);
      if (path === "release") setPppText("");
      setMsg({ ok: true, text: okText }); await load();
    } catch (e: any) { setMsg({ ok: false, text: ({ nao_pago: "Este pedido não está pago.", ia_indisponivel: "A IA não conseguiu ler o PPP agora. Tente de novo ou escreva o parecer.", nao_esta_aguardando_pagamento: "Este pedido já não está aguardando pagamento.", advogado_obrigatorio: "Escolha o advogado que revisou o parecer." } as any)[e.message] || "O parecer precisa ter pelo menos 50 letras." }); }
    finally { setBusy(false); setPppConfirm(false); }
  };
  const requestDocs = async () => {
    if (reqItems.length === 0) return setMsg({ ok: false, text: "Marque pelo menos um documento." });
    setBusy(true); setMsg(null);
    try { await api(`/admin/clients/${id}/doc-request`, { method: "POST", body: JSON.stringify({ items: reqItems, note: reqNote }) }); setReqNote(""); setMsg({ ok: true, text: "Documentos requisitados. Cliente avisado no app e por e-mail." }); await load(); }
    catch (e: any) { setMsg({ ok: false, text: e.message === "sem_apoio_juridico" ? "Só para clientes do Apoio Jurídico." : "Erro ao requisitar." }); }
    finally { setBusy(false); }
  };
  useFocusEffect(useCallback(() => { load().catch(() => {}); }, [load]));

  const save = async () => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/clients/${id}`, { method: "PUT", body: JSON.stringify({ name, cpf, phone, role: isAdmin ? "admin" : "user" }) }); setMsg({ ok: true, text: "Dados salvos." }); await load(); }
    catch (e: any) { setMsg({ ok: false, text: e.message === "cpf_invalido" ? "CPF inválido (11 números)." : e.message === "ultimo_admin" ? "Precisa existir pelo menos um administrador." : "Erro ao salvar." }); } finally { setBusy(false); }
  };

  const bill = async () => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/clients/${id}/cobrar`, { method: "POST" }); setMsg({ ok: true, text: "Parcelas emitidas. Cliente avisado." }); await load(); }
    catch (e: any) { setMsg({ ok: false, text: ERR[e.message] || `Erro: ${e.message}` }); } finally { setBusy(false); }
  };
  const setDebitStatus = async (s: string) => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/clients/${id}/debit-authorization`, { method: "PUT", body: JSON.stringify({ status: s }) }); setMsg({ ok: true, text: "Situação do desconto atualizada." }); await load(); }
    catch { setMsg({ ok: false, text: "Erro ao atualizar." }); } finally { setBusy(false); }
  };

  const attachGuia = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/jpeg", "image/png"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const f = r.assets[0];
    setBusy(true); setMsg(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/admin/clients/${id}/guia`, { headers: { Authorization: `Bearer ${t}` }, files: { file: { uri: f.uri, name: f.name || "guia_inss.pdf", mimeType: f.mimeType || "application/pdf" } } });
      if (!res.ok) throw new Error();
      setMsg({ ok: true, text: "Guia anexada. Cliente avisada no app e por e-mail." }); await load();
    } catch { setMsg({ ok: false, text: "Erro ao anexar a guia (use PDF, JPG ou PNG)." }); } finally { setBusy(false); }
  };

  const attachCnis = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const f = r.assets[0];
    setBusy(true); setMsg(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/admin/clients/${id}/cnis`, { headers: { Authorization: `Bearer ${t}` }, files: { file: { uri: f.uri, name: f.name || "cnis.pdf", mimeType: "application/pdf" } } });
      if (!res.ok) throw new Error();
      setMsg({ ok: true, text: "CNIS anexado. Cliente avisado no app e por e-mail." }); await load();
    } catch { setMsg({ ok: false, text: "Erro ao anexar o CNIS." }); } finally { setBusy(false); }
  };

  const openDoc = async (docId: string) => {
    const t = await getToken();
    Linking.openURL(`${API_URL}/api/admin/files/${docId}?token=${encodeURIComponent(t || "")}`);
  };

  if (!d) return <View style={styles.root}><ScreenHeader title="Cliente" /><View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View></View>;

  return (
    <View style={styles.root}>
      <ScreenHeader title={d.user.name} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="admin-client-msg">{msg.text}</Text> : null}
          <View style={styles.card}>
            <Text style={styles.h}>Dados do cliente</Text>
            <Text style={styles.muted}>{d.user.email}</Text>
            <TextInput testID="admin-client-name" style={styles.input} value={name} onChangeText={setName} placeholder="Nome" placeholderTextColor={colors.muted} />
            <TextInput testID="admin-client-cpf" style={styles.input} value={cpf} onChangeText={setCpf} placeholder="CPF" keyboardType="number-pad" placeholderTextColor={colors.muted} />
            <TextInput testID="admin-client-phone" style={styles.input} value={phone} onChangeText={setPhone} placeholder="Telefone" keyboardType="phone-pad" placeholderTextColor={colors.muted} />
            <Pressable testID="admin-client-role" onPress={() => setIsAdmin(!isAdmin)} style={styles.check}>
              <MaterialCommunityIcons name={isAdmin ? "checkbox-marked" : "checkbox-blank-outline"} size={28} color={colors.brandPrimary} />
              <Text style={styles.line}>Faz parte da equipe (administrador)</Text>
            </Pressable>
            <PrimaryButton testID="admin-client-save" title="Salvar dados" onPress={save} loading={busy} />
          </View>

          <View style={styles.card}><Text style={styles.h}>Resumo</Text><Text style={styles.line} selectable>{d.summary}</Text></View>

          {d.adhesion?.with_lawyer ? (
            <View style={styles.card} testID="admin-legal-assign">
              <Text style={styles.h}>Advogado do Plano Jurídico</Text>
              {d.user.responsible_lawyer_id ? <Text style={styles.line}>Responsável: {d.user.responsible_lawyer_name}{(() => { const o = lawyers.find((l: any) => l.lawyer_id === d.user.responsible_lawyer_id)?.oab; return o ? ` · ${/^oab/i.test(o) ? o : `OAB ${o}`}` : ""; })()}</Text>
                : <Text style={[styles.line, { color: colors.warning, fontWeight: "800" }]} testID="admin-legal-need-lawyer">Sem advogado: designe um para ativar o chat do cliente.</Text>}
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
                {lawyers.map((l: any) => (
                  <Pressable key={l.lawyer_id} testID={`admin-legal-assign-${l.lawyer_id}`} disabled={busy}
                    onPress={async () => { setBusy(true); try { await api(`/admin/clients/${id}/legal-lawyer`, { method: "POST", body: JSON.stringify({ lawyer_id: l.lawyer_id }) }); setMsg({ ok: true, text: `Advogado designado: ${l.name}. O cliente foi avisado.` }); await load(); } catch { setMsg({ ok: false, text: "Não foi possível designar o advogado (o cliente precisa ter o Plano Jurídico ativo)." }); } finally { setBusy(false); } }}
                    style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: d.user.responsible_lawyer_id === l.lawyer_id ? colors.brandPrimary : "transparent" }}>
                    <Text style={{ fontWeight: "700", color: d.user.responsible_lawyer_id === l.lawyer_id ? colors.onBrandPrimary : colors.brandPrimary }}>{l.name}{l.oab ? ` · ${/^oab/i.test(l.oab) ? l.oab : `OAB ${l.oab}`}` : ""}</Text>
                  </Pressable>
                ))}
              </View>
              <PrimaryButton testID="admin-legal-chat" title="Ver chat com o advogado" variant="outline" onPress={() => router.push(`/admin/legal-chat/${id}` as any)} />
            </View>
          ) : null}
          <View style={styles.card} testID="admin-drive-analyses">
            <Text style={styles.h}>Análises e petições no Google Drive</Text>
            {d.docs_missing?.length ? <Text style={[styles.line, { color: colors.warning, fontWeight: "800" }]} testID="admin-client-docs-missing">Falta enviar: {d.docs_missing.join(", ")}</Text> : null}
            {d.drive_analyses?.length ? d.drive_analyses.map((a: any, i: number) => (
              <Pressable key={`${a.file_id}-${i}`} testID={`admin-drive-link-${i}`} accessibilityRole="link" onPress={() => a.link && Linking.openURL(a.link)} style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 }}>
                <MaterialCommunityIcons name={a.kind === "peticao" ? "gavel" : "file-document-outline"} size={22} color={colors.brandPrimary} />
                <Text style={[styles.line, { flex: 1, color: colors.brandPrimary, fontWeight: "700" }]}>{a.name} · {new Date(a.created_at).toLocaleDateString("pt-BR")}</Text>
                <MaterialCommunityIcons name="open-in-new" size={18} color={colors.brandPrimary} />
              </Pressable>
            )) : <Text style={styles.muted}>Ainda não há análise salva no Drive. Cada nova análise salva aqui o resumo e o modelo de petição.</Text>}
          </View>

          {d.bpc_family ? (
            <View style={styles.card} testID="admin-bpc-family">
              <Text style={styles.h}>Grupo familiar (BPC)</Text>
              <BpcFamilyResult calc={d.bpc_family} team />
            </View>
          ) : null}

          <View style={styles.card}>
            <Text style={styles.h}>Andamento do processo (avisa o cliente)</Text>
            {caseInfo?.case ? <Text style={styles.muted} testID="admin-case-current">Atual: {caseInfo.statuses[caseInfo.case.status]}{caseInfo.case.protocolo ? ` · Protocolo ${caseInfo.case.protocolo}` : ""}</Text> : null}
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
              {Object.entries(caseInfo?.statuses || {}).map(([k, v]: any) => (
                <Pressable key={k} testID={`case-status-${k}`} onPress={() => setCaseStatus(k)} style={[styles.chip, caseStatus === k && styles.chipOn]}>
                  <Text style={[styles.chipText, caseStatus === k && { color: colors.onBrandPrimary }]}>{v}</Text>
                </Pressable>
              ))}
            </View>
            <TextInput testID="admin-case-protocolo" style={styles.input} value={protocolo} onChangeText={setProtocolo} placeholder="Nº do protocolo no INSS (opcional)" placeholderTextColor={colors.muted} />
            {caseStatus === "pericia_agendada" || caseStatus === "avaliacao_social_agendada" ? (
              <>
                <TextInput testID="admin-case-when" style={styles.input} value={caseWhen} onChangeText={setCaseWhen} placeholder="Data e hora (ex.: 25/11 às 9h)" placeholderTextColor={colors.muted} />
                <TextInput testID="admin-case-place" style={styles.input} value={casePlace} onChangeText={setCasePlace} placeholder="Local (agência do INSS e endereço)" placeholderTextColor={colors.muted} />
              </>
            ) : null}
            <TextInput testID="admin-case-text" style={[styles.input, { minHeight: 80, textAlignVertical: "top", paddingTop: 8 }]} multiline value={caseText} onChangeText={setCaseText} placeholder="Mensagem simples para o cliente" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="admin-case-save" title="Atualizar e avisar cliente" onPress={saveCase} loading={busy} disabled={!caseStatus} />
            {caseMsg ? <Text testID="admin-case-msg" style={{ fontSize: 16, fontWeight: "700", color: caseMsg.ok ? colors.success : colors.error }}>{caseMsg.text}</Text> : null}
          </View>

          <View style={styles.card}>
            <Text style={styles.h}>Acesso gov.br do cliente</Text>
            {gov ? (
              <View style={{ gap: 4 }} testID="admin-gov-creds">
                <Text style={styles.line} selectable>Login: {gov.login}</Text>
                <Text style={styles.line} selectable>Senha: {gov.password}</Text>
                <Text style={[styles.line, gov.has_2fa && { color: colors.warning, fontWeight: "700" }]}>{gov.has_2fa ? "Tem verificação em 2 etapas: ligue para o cliente pedir o código." : "Sem verificação em 2 etapas."}</Text>
              </View>
            ) : (
              <PrimaryButton testID="admin-show-gov" title="Ver acesso gov.br" variant="outline" onPress={showGov} />
            )}
          </View>

          {d.guia_support ? (
            <View style={styles.card} testID="admin-guia-support">
              <Text style={styles.h}>Guia do INSS pela equipe (R$ {Number(d.guia_support.value || 50).toFixed(2).replace(".", ",")})</Text>
              <Text style={styles.line} testID="admin-guia-status">Situação: {({ aguardando_pagamento: "Aguardando pagamento", pago: "Pago — gerar a guia (facultativa, código 1473 ou 1929) e anexar", guia_anexada: "Guia anexada e cliente avisada" } as any)[d.guia_support.status] || d.guia_support.status}</Text>
              <Text style={styles.muted}>Gere a guia no SAL da Receita Federal (sal.rfb.gov.br) com o CPF/NIT da cliente, com vencimento antes do parto, e anexe aqui.</Text>
              <PrimaryButton testID="admin-guia-attach" title="Anexar guia e avisar cliente" variant="secondary" onPress={attachGuia} loading={busy}
                icon={<MaterialCommunityIcons name="file-upload" size={24} color={colors.brandPrimary} />} />
            </View>
          ) : null}

          {d.cnis_support ? (
            <View style={styles.card} testID="admin-cnis-support">
              <Text style={styles.h}>Apoio para emitir o CNIS (R$ {Number(d.cnis_support.value || 100).toFixed(2).replace(".", ",")})</Text>
              <Text style={styles.line} testID="admin-cnis-status">Situação: {({ aguardando_pagamento: "Aguardando pagamento", pago: "Pago — emitir o CNIS no Meu INSS", cnis_anexado: "CNIS anexado e cliente avisado" } as any)[d.cnis_support.status] || d.cnis_support.status}</Text>
              <Text style={styles.muted}>Use o “Acesso gov.br do cliente” acima para entrar no Meu INSS, baixe o CNIS em PDF e anexe aqui.</Text>
              <PrimaryButton testID="admin-cnis-attach" title="Anexar CNIS (PDF) e avisar cliente" variant="secondary" onPress={attachCnis} loading={busy}
                icon={<MaterialCommunityIcons name="file-upload" size={24} color={colors.brandPrimary} />} />
            </View>
          ) : null}

          {d.retirement ? (
            <View style={styles.card} testID="admin-retirement">
              <Text style={styles.h}>Data provável da aposentadoria</Text>
              <Text style={styles.line}>{d.retirement.date.split("-").reverse().join("/")}{d.retirement.rule ? ` · ${d.retirement.rule}` : ""}</Text>
              <Text style={[styles.line, d.retirement.prebooked && { color: colors.success, fontWeight: "700" }]}>{d.retirement.prebooked ? `Cliente deixou o pedido contratado para essa data${d.adhesion ? "" : " (ainda sem plano assinado)"}.` : "Cliente não reservou o pedido para a data."}</Text>
              <Text style={styles.muted}>Previsão calculada pela IA no CNIS. Confira a documentação antes de protocolar.</Text>
            </View>
          ) : null}

          {d.ppp?.[0] ? (
            <View style={styles.card} testID="admin-ppp">
              <Text style={styles.h}>Análise do PPP (R$ {Number(d.ppp[0].value || 300).toFixed(2).replace(".", ",")})</Text>
              <Text style={styles.line} testID="admin-ppp-status">Situação: {d.ppp[0].status_label}{d.ppp[0].paid_manually_by ? ` · baixa manual por ${d.ppp[0].paid_manually_by}` : ""}</Text>
              {(d.ppp[0].doc_ids || []).map((docId: string, i: number) => (
                <Pressable key={docId} testID={`admin-ppp-doc-${i}`} onPress={() => openDoc(docId)} style={styles.docRow}>
                  <MaterialCommunityIcons name="file-eye" size={24} color={colors.brandSecondary} />
                  <Text style={styles.line}>Abrir PPP: {d.ppp[0].files?.[i] || `arquivo ${i + 1}`}</Text>
                </Pressable>
              ))}
              {d.ppp[0].status === "aguardando_pagamento" ? (
                <>
                  <Text style={styles.muted}>{d.ppp[0].invoice_url ? "O cliente recebeu a cobrança (boleto, PIX ou cartão). A baixa é automática." : "Sem cobrança on-line (Asaas não configurado). Combine o pagamento com o cliente."} Use a baixa manual só se o valor foi recebido por fora.</Text>
                  <PrimaryButton testID="admin-ppp-confirm" title={pppConfirm ? "Confirmar: o pagamento foi recebido" : "Dar baixa manual no pagamento"} variant={pppConfirm ? "danger" : "outline"} loading={busy}
                    onPress={() => (pppConfirm ? pppAct("confirm-payment", null, "Pagamento confirmado. A IA está preparando o rascunho do parecer.") : setPppConfirm(true))} />
                </>
              ) : null}
              {d.ppp[0].status === "pago" ? (
                <>
                  <Text style={styles.muted}>{d.ppp[0].draft ? "Rascunho escrito pela IA. Leia o PPP, corrija o texto e só então libere: o cliente recebe exatamente o que estiver abaixo." : d.ppp[0].draft_error ? "A IA não conseguiu ler o PPP. Gere de novo ou escreva o parecer." : "A IA ainda está preparando o rascunho. Toque em “Gerar rascunho com IA” ou escreva o parecer."}</Text>
                  <TextInput testID="admin-ppp-text" style={[styles.input, { minHeight: 260, textAlignVertical: "top", paddingTop: 8 }]} multiline value={pppText} onChangeText={setPppText} placeholder="Texto do parecer" placeholderTextColor={colors.muted} />
                  <PrimaryButton testID="admin-ppp-redraft" title="Gerar rascunho com IA" variant="outline" loading={busy} onPress={() => pppAct("draft", null, "Rascunho gerado. Revise antes de liberar.")} />
                  <Text style={styles.line}>Advogado que revisou (sai no PDF do parecer):</Text>
                  <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                    {lawyers.map((l) => (
                      <Pressable key={l.lawyer_id} testID={`admin-ppp-lawyer-${l.lawyer_id}`} onPress={() => setPppLawyer(l.lawyer_id)} style={[styles.chip, pppLawyer === l.lawyer_id && styles.chipOn]}>
                        <Text style={[styles.chipText, pppLawyer === l.lawyer_id && { color: colors.onBrandPrimary }]}>{l.name}{l.oab ? ` · ${l.oab}` : ""}</Text>
                      </Pressable>
                    ))}
                  </View>
                  {lawyers.length === 0 ? <Text style={styles.muted}>Cadastre um advogado na aba Advogados para liberar o parecer.</Text> : null}
                  <PrimaryButton testID="admin-ppp-release" title="Liberar parecer para o cliente" loading={busy} disabled={pppText.trim().length < 50 || !pppLawyer} onPress={() => pppAct("release", { parecer: pppText, lawyer_id: pppLawyer }, "Parecer liberado. Cliente avisado no app e por e-mail.")} />
                </>
              ) : null}
              {d.ppp[0].status === "liberado" ? (<>
                <Text style={styles.muted}>Revisado por {d.ppp[0].lawyer_name || "—"}{d.ppp[0].lawyer_oab ? ` · ${d.ppp[0].lawyer_oab}` : ""}</Text>
                {d.ppp[0].pdf_url ? <PrimaryButton testID="admin-ppp-pdf" title="Abrir PDF do parecer" variant="outline" onPress={() => Linking.openURL(d.ppp[0].pdf_url.startsWith("/") ? `${API_URL}${d.ppp[0].pdf_url}` : d.ppp[0].pdf_url)} /> : null}
                <Text style={styles.line} selectable testID="admin-ppp-parecer">{d.ppp[0].parecer}</Text>
              </>) : null}
            </View>
          ) : null}

          {d.adhesion?.with_lawyer && !d.adhesion?.rescinded_at ? (
            <View style={styles.card} testID="admin-doc-request">
              <Text style={styles.h}>Requisitar documentos (Apoio Jurídico)</Text>
              <Text style={styles.muted}>O cliente é avisado no app e por e-mail e vê a pendência na tela inicial.</Text>
              {[{ k: "ppp", l: "PPP (Perfil Profissiográfico Previdenciário)" }, { k: "contrato_trabalho", l: "Contratos de trabalho (prefeitura, órgãos públicos e afins)" }].map((o) => (
                <Pressable key={o.k} testID={`admin-req-${o.k}`} onPress={() => setReqItems((s) => (s.includes(o.k) ? s.filter((x) => x !== o.k) : [...s, o.k]))} style={styles.check}>
                  <MaterialCommunityIcons name={reqItems.includes(o.k) ? "checkbox-marked" : "checkbox-blank-outline"} size={28} color={colors.brandPrimary} />
                  <Text style={styles.line}>{o.l}</Text>
                </Pressable>
              ))}
              <TextInput testID="admin-req-note" style={styles.input} value={reqNote} onChangeText={setReqNote} placeholder="Observação (ex.: Prefeitura de Belém, 1998 a 2005)" placeholderTextColor={colors.muted} />
              <PrimaryButton testID="admin-req-send" title="Requisitar do cliente" variant="secondary" loading={busy} onPress={requestDocs} />
              {(d.doc_requests || []).map((r: any) => (
                <View key={r.request_id} testID={`admin-req-row-${r.request_id}`} style={{ gap: 2 }}>
                  <Text style={styles.muted}>Pedido em {new Date(r.created_at).toLocaleDateString("pt-BR")}{r.note ? ` · ${r.note}` : ""}</Text>
                  {r.items.map((i: any) => <Text key={i.kind} style={[styles.line, { color: i.received ? colors.success : colors.warning }]}>{i.received ? "✔ Recebido" : "⏳ Aguardando"}: {i.label}</Text>)}
                  {r.complete ? null : waDigits(d.user.whatsapp || d.user.phone) ? (
                    <Pressable testID={`admin-req-whatsapp-${r.request_id}`} accessibilityRole="button" style={styles.waBtn}
                      onPress={() => Linking.openURL(waLink(d.user.whatsapp || d.user.phone, reqMessage(d.user.name, r)))}>
                      <MaterialCommunityIcons name="whatsapp" size={24} color={colors.surface} />
                      <Text style={styles.waText}>Chamar no WhatsApp</Text>
                    </Pressable>
                  ) : <Text style={styles.muted} testID={`admin-req-nophone-${r.request_id}`}>Sem WhatsApp cadastrado.</Text>}
                </View>
              ))}
            </View>
          ) : null}

          <View style={styles.card}>
            <Text style={styles.h}>Procuração e documentos (IN 128/2022)</Text>
            <Text style={styles.muted}>Gera procuração, termo de representação e declaração de contratação com os dados do cliente e da empresa contratada (Ajustes).</Text>
            <PrimaryButton testID="admin-gen-docs" title="Gerar documentos agora" variant="outline" onPress={genDocs} loading={busy} />
          </View>

          <View style={styles.card}>
            <Text style={styles.h}>Documentos ({d.documents.length})</Text>
            <PrimaryButton testID="admin-client-zip" title="Baixar pasta do cliente (ZIP)" variant="outline" onPress={async () => { const t = await getToken(); Linking.openURL(`${API_URL}/api/admin/clients/${d.user.user_id}/pasta.zip?token=${encodeURIComponent(t || "")}`); }}
              icon={<MaterialCommunityIcons name="folder-zip" size={24} color={colors.brandPrimary} />} />
            {d.documents.map((doc: any) => (
              <Pressable key={doc.doc_id} testID={`admin-doc-${doc.doc_id}`} onPress={() => openDoc(doc.doc_id)} style={styles.docRow}>
                <MaterialCommunityIcons name="file-eye" size={24} color={colors.brandSecondary} />
                <Text style={styles.line}>{doc.detected_type || doc.kind} · {new Date(doc.created_at).toLocaleDateString("pt-BR")}</Text>
              </Pressable>
            ))}
          </View>

          {d.user?.deletion_requested_at ? (
            <View style={styles.danger} testID="admin-client-deletion">
              <Text style={styles.h}>Cliente excluiu a conta</Text>
              <Text style={styles.line}>Em {new Date(d.user.deletion_requested_at).toLocaleString("pt-BR")}. O cliente já não acessa o app nem recebe e-mails.</Text>
              <Text style={styles.muted}>Confira pendências (pagamentos, processo). Para concluir, use “Excluir cliente” abaixo; se foi engano, desfaça.</Text>
              {d.user.deletion_contested_at ? <Text style={styles.line} testID="admin-client-contested">Contestada: {d.user.deletion_contest_reason}</Text> : (
                <>
                  <Text style={styles.muted}>Prazo para concluir: {new Date(new Date(d.user.deletion_requested_at).getTime() + 7 * 864e5).toLocaleDateString("pt-BR")}. Nada é apagado sozinho: toque em “Excluir cliente” abaixo para concluir, e o cliente recebe o resultado por e-mail.</Text>
                  <TextInput testID="admin-contest-motivo" style={styles.input} value={contest} onChangeText={setContest} placeholder="Motivo para manter os dados (ex.: parcelas em aberto)" placeholderTextColor={colors.muted} multiline />
                  <PrimaryButton testID="admin-contest" title="Contestar exclusão e avisar cliente" variant="secondary" loading={busy}
                    onPress={async () => { if (!contest.trim()) return; setBusy(true); try { await api(`/admin/clients/${id}/contest-deletion`, { method: "POST", body: JSON.stringify({ motivo: contest }) }); setContest(""); await load(); } finally { setBusy(false); } }} />
                </>
              )}
              <PrimaryButton testID="admin-client-restore" title="Desfazer exclusão (reativar conta)" variant="outline" loading={busy}
                onPress={async () => { setBusy(true); try { await api(`/admin/clients/${id}/restore-account`, { method: "POST" }); await load(); } finally { setBusy(false); } }} />
            </View>
          ) : null}

          {d.rescission ? (
            <View style={styles.danger} testID="admin-client-rescission">
              <Text style={styles.h}>Contrato rescindido pelo cliente</Text>
              <Text style={styles.line}>Em {new Date(d.rescission.created_at).toLocaleString("pt-BR")} · multa {d.rescission.pct}% = R$ {Number(d.rescission.fine || 0).toFixed(2).replace(".", ",")}</Text>
              {d.rescission.motivo ? <Text style={styles.muted}>Motivo: {d.rescission.motivo}</Text> : null}
              <Text style={styles.muted}>Desista/cancele o pedido no Meu INSS usando o acesso gov.br do cliente.</Text>
            </View>
          ) : null}

          <View style={styles.card} testID="admin-client-debit">
            <Text style={styles.h}>Desconto no benefício (PrevSempre)</Text>
            {d.debit ? (
              <>
                <Text style={styles.line}>{d.debit.method === "prevsempre" ? "Débito automático — Banco Mercantil" : `Boleto · ${d.debit.bank_name || "-"} ag. ${d.debit.agency || "-"} c/c ${d.debit.account || "-"}`} · UF {d.debit.uf}</Text>
                <Text style={styles.muted}>Autorizado em {new Date(d.debit.authorized_at).toLocaleString("pt-BR")} · titular da conta · sem prejuízo à subsistência</Text>
                <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                  {Object.entries(d.debit_statuses || {}).map(([k, v]: any) => (
                    <Pressable key={k} testID={`debit-status-${k}`} onPress={() => setDebitStatus(k)} style={[styles.chip, d.debit.status === k && styles.chipOn]}>
                      <Text style={[styles.chipText, d.debit.status === k && { color: colors.onBrandPrimary }]}>{v}</Text>
                    </Pressable>
                  ))}
                </View>
                {d.debit.method === "prevsempre" ? <PrimaryButton testID="admin-open-prevsempre" title="Abrir PrevSempre (cadastrar cliente)" variant="outline" onPress={() => Linking.openURL("https://app.prevsempre.com.br/login")} /> : null}
              </>
            ) : <Text style={styles.muted}>O cliente ainda não escolheu a forma de pagamento.</Text>}
          </View>

          <View style={styles.card}>
            <Text style={styles.h}>Financeiro (boletos)</Text>
            <Text style={styles.muted}>{d.adhesion ? `Plano: ${d.adhesion.with_lawyer ? "Apoio jurídico" : "Contratação da Equipe de Suporte Administrativo"}${d.adhesion.upgraded ? " (upgrade)" : ""} — ${d.adhesion.installments}x de R$ ${Number(d.adhesion.installment_value || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}` : "Sem plano."} {d.billing?.mode === "demo" ? "Modo demonstração (sem chave Asaas)." : ""}</Text>
            {(d.billing?.payments || []).map((p: any, i: number) => (
              <Text key={p.asaas_payment_id} style={styles.muted} testID="admin-client-billing">Parcela {i + 1}: R$ {Number(p.value).toLocaleString("pt-BR", { minimumFractionDigits: 2 })} · vence {p.due_date?.split("-").reverse().join("/")} · {({ PENDING: "em aberto", RECEIVED: "pago", CONFIRMED: "pago", OVERDUE: "vencido" } as any)[p.status] || p.status}</Text>
            ))}
            <Text style={styles.label}>Benefício concedido? Emita as parcelas do plano (inclui o upgrade, se houver).</Text>
            <PrimaryButton testID="admin-client-bill" title="Emitir parcelas do plano" variant="secondary" onPress={bill} loading={busy} />
            {d.adhesion && (d.adhesion.with_lawyer || d.adhesion.plan !== "maternidade") ? (
              <View style={{ gap: spacing.sm }} testID="admin-retro-box">
                <Text style={styles.line}>Percentual sobre os atrasados ({d.adhesion.with_lawyer ? "Apoio Jurídico" : "Equipe de Suporte Administrativo"} — {retroPct}%)</Text>
                <TextInput testID="admin-retro-valor" style={styles.input} value={retro} onChangeText={(v) => { setRetro(v); setRetroOk(false); }} keyboardType="decimal-pad" placeholder="Valor retroativo recebido (R$)" placeholderTextColor={colors.muted} />
                {retroOk ? <Text style={styles.line} testID="admin-retro-confirm-text">Confirma cobrar R$ {(retroValue * retroPct / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ({retroPct}% de R$ {retroValue.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })})?</Text> : null}
                <PrimaryButton testID="admin-retro-bill" title={retroOk ? "Sim, emitir a cobrança" : "Cobrar percentual do retroativo"} variant={retroOk ? "secondary" : "outline"} onPress={billRetro} loading={busy} />
              </View>
            ) : null}
            {msg ? <Text style={[styles.muted, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="admin-client-bill-msg">{msg.text}</Text> : null}
          </View>
          <View style={styles.danger} testID="admin-client-delete-box">
            {!confirmDel ? (
              <PrimaryButton testID="admin-client-delete" title="Excluir cliente" variant="outline" onPress={() => setConfirmDel(true)}
                icon={<MaterialCommunityIcons name="delete" size={22} color={colors.error} />} />
            ) : (
              <>
                <Text style={[styles.line, { color: colors.error, fontWeight: "800" }]}>Excluir {d.user.name}? Todos os dados, documentos, boletos e reuniões serão apagados. Não dá para desfazer.</Text>
                <PrimaryButton testID="admin-client-delete-confirm" title="Sim, excluir definitivamente" onPress={removeClient} loading={busy} />
                <PrimaryButton testID="admin-client-delete-cancel" title="Cancelar" variant="outline" onPress={() => setConfirmDel(false)} />
              </>
            )}
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  waBtn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.success, marginTop: spacing.xs },
  waText: { color: colors.surface, fontSize: fontSize.base, fontWeight: "800" },
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  line: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26, flexShrink: 1 },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: spacing.sm },
  danger: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error, gap: spacing.sm },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
  docRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
  msg: { fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
  chip: { minHeight: 44, maxWidth: "100%", paddingHorizontal: 12, paddingVertical: 6, justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
