import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useLocalSearchParams } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";

const ERR: Record<string, string> = {
  cliente_sem_cpf: "Cadastre o CPF do cliente antes.",
  cliente_sem_adesao: "O cliente ainda não aceitou o termo de adesão.",
  asaas_not_configured: "Asaas não está configurado (falta a chave).",
  retroativo_ja_cobrado: "O boleto do retroativo já foi emitido.",
  mensalidades_ja_cobradas: "Os boletos mensais já foram emitidos.",
};

export default function AdminClient() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<any>(null);
  const [name, setName] = useState("");
  const [cpf, setCpf] = useState("");
  const [phone, setPhone] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [value, setValue] = useState("");
  const [monthly, setMonthly] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [gov, setGov] = useState<any>(null);
  const [caseInfo, setCaseInfo] = useState<any>(null);
  const [caseStatus, setCaseStatus] = useState<string | null>(null);
  const [caseText, setCaseText] = useState("");
  const [protocolo, setProtocolo] = useState("");
  useFocusEffect(useCallback(() => { api<any>(`/admin/clients/${id}/case`).then((c) => { setCaseInfo(c); setProtocolo(c.case?.protocolo || ""); }).catch(() => {}); }, [id]));
  const saveCase = async () => {
    if (!caseStatus) return;
    setBusy(true); setMsg(null);
    try {
      await api(`/admin/clients/${id}/case-update`, { method: "POST", body: JSON.stringify({ status: caseStatus, text: caseText, protocolo }) });
      setMsg({ ok: true, text: "Andamento atualizado. Cliente avisado." }); setCaseText("");
      setCaseInfo(await api(`/admin/clients/${id}/case`));
    } catch { setMsg({ ok: false, text: "Erro ao atualizar andamento." }); } finally { setBusy(false); }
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

  const bill = async (kind: "retroativo" | "mensalidades", raw: string) => {
    const v = raw.includes(",") ? parseFloat(raw.replace(/\./g, "").replace(",", ".")) : parseFloat(raw);
    if (!v || v <= 0) return setMsg({ ok: false, text: kind === "retroativo" ? "Digite o valor do retroativo creditado." : "Digite o valor mensal deferido." });
    setBusy(true); setMsg(null);
    try {
      await api(`/admin/clients/${id}/${kind}`, { method: "POST", body: JSON.stringify(kind === "retroativo" ? { retroativo_value: v } : { monthly_value: v }) });
      setMsg({ ok: true, text: kind === "retroativo" ? "Boleto do retroativo emitido. Cliente avisado." : "12 boletos mensais emitidos. Cliente avisado." }); await load();
    } catch (e: any) { setMsg({ ok: false, text: ERR[e.message] || `Erro: ${e.message}` }); } finally { setBusy(false); }
  };
  const setDebitStatus = async (s: string) => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/clients/${id}/debit-authorization`, { method: "PUT", body: JSON.stringify({ status: s }) }); setMsg({ ok: true, text: "Situação do desconto atualizada." }); await load(); }
    catch { setMsg({ ok: false, text: "Erro ao atualizar." }); } finally { setBusy(false); }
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
            <TextInput testID="admin-case-text" style={[styles.input, { minHeight: 80, textAlignVertical: "top", paddingTop: 8 }]} multiline value={caseText} onChangeText={setCaseText} placeholder="Mensagem simples para o cliente" placeholderTextColor={colors.muted} />
            <PrimaryButton testID="admin-case-save" title="Atualizar e avisar cliente" onPress={saveCase} loading={busy} disabled={!caseStatus} />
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

          <View style={styles.card}>
            <Text style={styles.h}>Procuração e documentos (IN 128/2022)</Text>
            <Text style={styles.muted}>Gera procuração, termo de representação e declaração de contratação com os dados do cliente e do escritório (Ajustes).</Text>
            <PrimaryButton testID="admin-gen-docs" title="Gerar documentos agora" variant="outline" onPress={genDocs} loading={busy} />
          </View>

          <View style={styles.card}>
            <Text style={styles.h}>Documentos ({d.documents.length})</Text>
            {d.documents.map((doc: any) => (
              <Pressable key={doc.doc_id} testID={`admin-doc-${doc.doc_id}`} onPress={() => openDoc(doc.doc_id)} style={styles.docRow}>
                <MaterialCommunityIcons name="file-eye" size={24} color={colors.brandSecondary} />
                <Text style={styles.line}>{doc.detected_type || doc.kind} · {new Date(doc.created_at).toLocaleDateString("pt-BR")}</Text>
              </Pressable>
            ))}
          </View>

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
            <Text style={styles.muted}>{d.adhesion ? `Contrato: ${d.adhesion.percentage}% do retroativo + ${d.adhesion.percentage}% de ${d.adhesion.installments} mensalidades.` : "Sem adesão."} {d.billing?.mode === "demo" ? "Modo demonstração (sem chave Asaas)." : ""}</Text>
            {(d.billing?.payments || []).map((p: any) => (
              <Text key={p.asaas_payment_id} style={styles.muted} testID="admin-client-billing">{p.kind === "mensal" ? `Mensal ${p.installment_number}` : "Retroativo"}: R$ {Number(p.value).toLocaleString("pt-BR", { minimumFractionDigits: 2 })} · vence {p.due_date?.split("-").reverse().join("/")} · {({ PENDING: "em aberto", RECEIVED: "pago", CONFIRMED: "pago", OVERDUE: "vencido" } as any)[p.status] || p.status}</Text>
            ))}
            {!(d.billing?.payments || []).some((p: any) => p.kind === "retroativo") ? (
              <>
                <Text style={styles.label}>1) Crédito do retroativo apareceu no Meu INSS</Text>
                <TextInput testID="admin-client-retro" style={styles.input} value={value} onChangeText={setValue} placeholder="Valor do retroativo creditado (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
                <PrimaryButton testID="admin-client-bill-retro" title={`Emitir boleto de ${d.adhesion?.percentage ?? 30}% do retroativo`} variant="secondary" onPress={() => bill("retroativo", value)} loading={busy} />
              </>
            ) : null}
            {!(d.billing?.payments || []).some((p: any) => p.kind === "mensal") ? (
              <>
                <Text style={styles.label}>2) Valor mensal deferido</Text>
                <TextInput testID="admin-client-monthly" style={styles.input} value={monthly} onChangeText={setMonthly} placeholder="Valor mensal do benefício (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
                <PrimaryButton testID="admin-client-bill-monthly" title={`Emitir ${d.adhesion?.installments ?? 12} boletos mensais`} variant="secondary" onPress={() => bill("mensalidades", monthly)} loading={busy} />
              </>
            ) : null}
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
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
  docRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
  msg: { fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
  chip: { minHeight: 44, maxWidth: "100%", paddingHorizontal: 12, paddingVertical: 6, justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
