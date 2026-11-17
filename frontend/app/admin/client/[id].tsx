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
  const [d, setD] = useState<any>(null);
  const [name, setName] = useState("");
  const [cpf, setCpf] = useState("");
  const [phone, setPhone] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [busy, setBusy] = useState(false);
  const [contest, setContest] = useState("");
  const [retro, setRetro] = useState("");
  const [retroOk, setRetroOk] = useState(false);
  const retroValue = (() => { const t = retro.trim(); const n = Number(t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t); return Number.isFinite(n) ? n : 0; })();
  const retroPct = Number(useConfig()?.retro_pct ?? 10);
  const billRetro = async () => {
    const v = retroValue;
    if (!v || v <= 0) return setMsg({ ok: false, text: "Digite o valor retroativo recebido pelo cliente." });
    if (!retroOk) return setRetroOk(true);
    setRetroOk(false);
    setBusy(true); setMsg(null);
    try { const r = await api<any>(`/admin/clients/${id}/retroativo`, { method: "POST", body: JSON.stringify({ valor: v }) }); setRetro(""); setMsg({ ok: true, text: `Cobrança de R$ ${Number(r.value).toFixed(2).replace(".", ",")} emitida e cliente avisado.` }); await load(); }
    catch (e: any) { setMsg({ ok: false, text: ({ valor_invalido: "Valor inválido.", percentual_zero: "O percentual do retroativo está em 0% nos Ajustes.", sem_apoio_juridico: "Só para clientes do Apoio Jurídico.", retroativo_ja_cobrado: "O percentual do retroativo já foi cobrado.", cpf_obrigatorio: "Cadastre o CPF do cliente antes." } as any)[e.message] || "Erro ao emitir a cobrança." }); }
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
  }, [id]);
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

          {d.cnis_support ? (
            <View style={styles.card} testID="admin-cnis-support">
              <Text style={styles.h}>Apoio para emitir o CNIS (R$ {Number(d.cnis_support.value || 100).toFixed(2).replace(".", ",")})</Text>
              <Text style={styles.line} testID="admin-cnis-status">Situação: {({ aguardando_pagamento: "Aguardando pagamento", pago: "Pago — emitir o CNIS no Meu INSS", cnis_anexado: "CNIS anexado e cliente avisado" } as any)[d.cnis_support.status] || d.cnis_support.status}</Text>
              <Text style={styles.muted}>Use o “Acesso gov.br do cliente” acima para entrar no Meu INSS, baixe o CNIS em PDF e anexe aqui.</Text>
              <PrimaryButton testID="admin-cnis-attach" title="Anexar CNIS (PDF) e avisar cliente" variant="secondary" onPress={attachCnis} loading={busy}
                icon={<MaterialCommunityIcons name="file-upload" size={24} color={colors.brandPrimary} />} />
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
                  <Text style={styles.muted}>Sem contestação, a conta e os dados são excluídos automaticamente em {new Date(new Date(d.user.deletion_requested_at).getTime() + 7 * 864e5).toLocaleDateString("pt-BR")} e o cliente recebe o resultado por e-mail.</Text>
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
            <Text style={styles.muted}>{d.adhesion ? `Plano: ${d.adhesion.with_lawyer ? "Apoio jurídico" : "Plano de Apoio do App"}${d.adhesion.upgraded ? " (upgrade)" : ""} — ${d.adhesion.installments}x de R$ ${Number(d.adhesion.installment_value || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}` : "Sem plano."} {d.billing?.mode === "demo" ? "Modo demonstração (sem chave Asaas)." : ""}</Text>
            {(d.billing?.payments || []).map((p: any, i: number) => (
              <Text key={p.asaas_payment_id} style={styles.muted} testID="admin-client-billing">Parcela {i + 1}: R$ {Number(p.value).toLocaleString("pt-BR", { minimumFractionDigits: 2 })} · vence {p.due_date?.split("-").reverse().join("/")} · {({ PENDING: "em aberto", RECEIVED: "pago", CONFIRMED: "pago", OVERDUE: "vencido" } as any)[p.status] || p.status}</Text>
            ))}
            <Text style={styles.label}>Benefício concedido? Emita as parcelas do plano (inclui o upgrade, se houver).</Text>
            <PrimaryButton testID="admin-client-bill" title="Emitir parcelas do plano" variant="secondary" onPress={bill} loading={busy} />
            {d.adhesion?.with_lawyer ? (
              <View style={{ gap: spacing.sm }} testID="admin-retro-box">
                <Text style={styles.line}>Percentual sobre os atrasados (Apoio Jurídico)</Text>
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
