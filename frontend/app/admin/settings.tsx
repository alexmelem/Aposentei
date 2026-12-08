import { useCallback, useState } from "react";
import { GeminiKeyCard } from "@/src/components/admin/GeminiKeyCard";
import { ImagemIACard } from "@/src/components/admin/ImagemIACard";
import { Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useLocalSearchParams } from "expo-router";
import * as Clipboard from "expo-clipboard";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { InvoiceList } from "@/src/components/InvoiceList";
import { IntegrationHealth } from "@/src/components/admin/IntegrationHealth";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { AppConfig, setConfigCache } from "@/src/utils/config";

export default function AdminSettings() {
  const { section } = useLocalSearchParams<{ section?: string }>();
  const insets = useSafeAreaInsets();
  const [cfg, setCfg] = useState<AppConfig | null>(null);
  const [g, setG] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = useCallback(async () => {
    const [c, gs] = await Promise.all([api<AppConfig>("/admin/config"), api("/admin/google/status")]);
    setCfg(c); setG(gs);
  }, []);
  useFocusEffect(useCallback(() => { load().catch(() => {}); }, [load]));

  const save = async () => {
    if (!cfg) return;
    setBusy(true); setMsg(null);
    try { const c = await api<AppConfig>("/admin/config", { method: "PUT", body: JSON.stringify(cfg) }); setCfg(c); setConfigCache(c); setMsg({ ok: true, text: "Alterações salvas no app." }); }
    catch (e: any) { setMsg({ ok: false, text: e.message === "link_invalido" ? "O link da loja precisa começar com https://" : "Erro ao salvar. Confira os números (1 a 100)." }); } finally { setBusy(false); }
  };

  const connectGoogle = async () => {
    try { const r = await api<{ url: string }>("/admin/google/connect-url"); Linking.openURL(r.url); }
    catch { setMsg({ ok: false, text: "Faltam as chaves do Google (Client ID e Secret)." }); }
  };

  if (!cfg) return <View style={styles.root}><ScreenHeader title="Ajustes do app" /></View>;
  const set = (k: keyof AppConfig, v: any) => setCfg({ ...cfg, [k]: v });
  const steps = cfg.govbr_steps || [];

  const integrations = (
    <View style={{ gap: spacing.md }}>
    <IntegrationHealth />
    <View style={styles.card} testID="admin-integrations">
      <Text style={styles.h}>Google Agenda</Text>
      <Status ok={g?.connected} text={g?.connected ? "Conectado — reuniões criam link do Meet e avisam a equipe" : g?.configured ? "Chaves ok — falta conectar a conta da equipe" : "Faltam as chaves do Google"} />
      <Text style={styles.muted}>Endereço de retorno (cadastre no Google Cloud):</Text>
      <Pressable testID="admin-copy-redirect" onPress={() => Clipboard.setStringAsync(g?.redirect_uri || "")} style={styles.copy}>
        <Text style={styles.copyText} selectable>{g?.redirect_uri}</Text><MaterialCommunityIcons name="content-copy" size={22} color={colors.brandPrimary} />
      </Pressable>
      <PrimaryButton testID="admin-connect-google" title={g?.connected ? "Reconectar Google (Agenda e Drive)" : "Conectar Google (Agenda e Drive)"} variant="secondary" onPress={connectGoogle} />
      <Text style={styles.h}>Google Drive</Text>
      <Status ok={!!g?.drive_mode && !g?.drive_error} text={g?.drive_error ? `Falha no último envio: ${g.drive_error}` : g?.drive_mode === "service_account" ? "Salvando pela conta de serviço na pasta compartilhada" : g?.drive_mode === "oauth" ? (g?.drive_folder_url ? "Salvando pela conta Google conectada acima" : "A pasta será criada no primeiro envio de documento") : "Conecte o Google acima ou use uma conta de serviço"} />
      <Text style={styles.muted}>Opção 2 — Conta de serviço (Drive compartilhado): compartilhe a pasta com o e-mail abaixo como Colaborador e cole o link da pasta.</Text>
      {g?.service_account_email ? (
        <Pressable testID="admin-copy-sa" onPress={() => Clipboard.setStringAsync(g.service_account_email)} style={styles.copy}>
          <Text style={styles.copyText} selectable>{g.service_account_email}</Text><MaterialCommunityIcons name="content-copy" size={22} color={colors.brandPrimary} />
        </Pressable>
      ) : <Text style={styles.muted}>Chave da conta de serviço ainda não cadastrada.</Text>}
      {cfg ? <Row label="Link ou ID da pasta do Drive" testID="cfg-drive-folder" value={(cfg as any).drive_folder_id || ""} onChange={(v) => setCfg({ ...cfg, drive_folder_id: v.trim() } as any)} /> : null}
      {cfg ? <PrimaryButton testID="cfg-drive-save" title="Salvar pasta" variant="secondary" onPress={save} loading={busy} /> : null}
      <PrimaryButton testID="admin-drive-test" title="Enviar arquivo de teste" variant="outline" onPress={async () => { try { await api("/admin/drive/test", { method: "POST" }); setMsg({ ok: true, text: "Arquivo de teste salvo no Drive." }); load().catch(() => {}); } catch (e: any) { setMsg({ ok: false, text: e.message === "drive_nao_configurado" ? "Conecte o Google ou cadastre a conta de serviço e a pasta." : e.message === "drive_sem_espaco" ? "A pasta está num Drive pessoal (Gmail). A conta de serviço só consegue salvar num Drive compartilhado do Google Workspace." : "O Drive recusou o envio. Confira o compartilhamento da pasta." }); load().catch(() => {}); } }} />
      {g?.drive_folder_url ? <PrimaryButton testID="admin-open-drive" title="Abrir pasta no Drive" variant="outline" onPress={() => Linking.openURL(g.drive_folder_url)} /> : null}
      {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="admin-drive-msg">{msg.text}</Text> : null}
      <Text style={styles.h}>E-mail de novos pedidos</Text>
      <Status ok={!!cfg?.notify_email && !g?.email_error} text={g?.email_error ? `Falha no último envio: ${g.email_error}` : cfg?.notify_email ? `Enviando para ${cfg.notify_email}` : "Informe o e-mail da equipe em Ajustes do app"} />
      <Text style={styles.h}>Asaas (boletos)</Text>
      <Status ok={g?.asaas_configured} text={g?.asaas_configured ? `Configurado (${g?.asaas_env})` : "Falta a chave do Asaas"} />
      {g?.asaas_configured ? <PrimaryButton testID="admin-asaas-webhook" title="Ativar aviso de pagamento" variant="outline" onPress={async () => { try { const r: any = await api("/admin/asaas/webhook-setup", { method: "POST" }); setMsg({ ok: true, text: r.already ? "O aviso de pagamento já estava ativo." : "Aviso de pagamento ativado no Asaas." }); } catch (e: any) { setMsg({ ok: false, text: `O Asaas recusou: ${e.message}` }); } }} /> : null}
    </View>
    </View>
  );

  return (
    <View style={styles.root}>
      <ScreenHeader title={section === "integracoes" ? "Chaves de integração" : "Ajustes do app"} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl, width: "100%", maxWidth: 1000, alignSelf: "center" }} keyboardShouldPersistTaps="handled">
          {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="admin-settings-msg">{msg.text}</Text> : null}
          {section === "integracoes" ? <><Text style={styles.muted}>Chaves de integração: a chave do Gemini fica guardada com segurança e só aparece mascarada; Asaas e Google Agenda logo abaixo.</Text><GeminiKeyCard />{integrations}</> : (
            <>
              <View style={styles.card}>
                <Text style={styles.h}>Honorários</Text>
                <Row label="Contratação da Equipe de Suporte Administrativo — valor total (R$)" testID="cfg-price-self" value={String(cfg.price_self ?? "")} onChange={(v) => set("price_self", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Plano apoio jurídico — valor total (R$)" testID="cfg-price-lawyer" value={String(cfg.price_lawyer ?? "")} onChange={(v) => set("price_lawyer", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Mudança Equipe de Suporte Administrativo → Jurídico (R$)" testID="cfg-price-upgrade" value={String(cfg.price_upgrade ?? "")} onChange={(v) => set("price_upgrade", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Salário-Maternidade — valor (R$)" testID="cfg-price-maternity" value={String(cfg.price_maternity ?? 1621)} onChange={(v) => set("price_maternity", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Salário-Maternidade — nº de parcelas" testID="cfg-maternity-installments" value={String(cfg.maternity_installments ?? 1)} onChange={(v) => set("maternity_installments", v.replace(/[^\d]/g, ""))} numeric />
                <Row label="Auxílio-Doença — Equipe de Suporte Administrativo (R$, parcela única)" testID="cfg-price-ad-self" value={String(cfg.price_ad_self ?? 1621)} onChange={(v) => set("price_ad_self", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Auxílio-Doença — Apoio Jurídico (R$)" testID="cfg-price-ad-lawyer" value={String(cfg.price_ad_lawyer ?? 3242)} onChange={(v) => set("price_ad_lawyer", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Auxílio-Doença — Apoio Jurídico (nº de parcelas)" testID="cfg-ad-lawyer-installments" value={String(cfg.ad_lawyer_installments ?? 2)} onChange={(v) => set("ad_lawyer_installments", v.replace(/[^\d]/g, ""))} numeric />
                <Row label="Desconto no cartão de crédito (%)" testID="cfg-card-discount" value={String(cfg.card_discount_pct ?? 10)} onChange={(v) => set("card_discount_pct", v.replace(/[^\d]/g, ""))} numeric />
                <Row label="Cartão parcelado — máximo de parcelas" testID="cfg-card-max" value={String((cfg as any).card_max_installments ?? 3)} onChange={(v) => set("card_max_installments" as any, v.replace(/[^\d]/g, ""))} numeric />
                <Row label="Cartão parcelado — juros ao mês repassados (%)" testID="cfg-card-interest" value={String((cfg as any).card_interest_pct ?? 2.99)} onChange={(v) => set("card_interest_pct" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Link do app na Google Play (https://...)" testID="cfg-play-url" value={(cfg as any).play_store_url || ""} onChange={(v) => set("play_store_url" as any, v.trim())} />
                <Row label="Link do app na App Store (https://...)" testID="cfg-ios-url" value={(cfg as any).app_store_url || ""} onChange={(v) => set("app_store_url" as any, v.trim())} />
                <Row label="Indicação Premiada — desconto do amigo em 1 crédito da Conferência (%, 0 a 90)" testID="cfg-referral-pct" value={String((cfg as any).referral_discount_pct ?? 20)} onChange={(v) => set("referral_discount_pct" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Apoio Jurídico — % sobre o retroativo" testID="cfg-retro-pct" value={String((cfg as any).retro_pct ?? 20)} onChange={(v) => set("retro_pct" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Equipe de Suporte Administrativo — % sobre o retroativo (todos os clientes do plano)" testID="cfg-retro-pct-self" value={String(cfg.retro_pct_self ?? 10)} onChange={(v) => set("retro_pct_self", v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Análise do PPP com parecer (R$)" testID="cfg-price-ppp" value={String((cfg as any).price_ppp_analysis ?? 300)} onChange={(v) => set("price_ppp_analysis" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Apoio para emitir o CNIS (R$)" testID="cfg-price-cnis" value={String((cfg as any).price_cnis_support ?? 100)} onChange={(v) => set("price_cnis_support" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Guia do INSS gerada pela equipe (R$)" testID="cfg-price-guia" value={String((cfg as any).price_guia_support ?? 50)} onChange={(v) => set("price_guia_support" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Desconto no débito automático (%)" testID="cfg-debit-discount" value={String(cfg.debit_discount_pct ?? 10)} onChange={(v) => set("debit_discount_pct", v.replace(/[^\d]/g, ""))} numeric />
                <Row label="Número de parcelas" testID="cfg-installments" value={String(cfg.installments)} onChange={(v) => set("installments", v.replace(/\D/g, ""))} numeric />
                <Row label="Link do vídeo 'Como funciona' (YouTube, opcional)" testID="cfg-video-url" value={(cfg as any).process_video_url || ""} onChange={(v) => set("process_video_url" as any, v.trim())} />
              </View>
              <View style={styles.card} testID="cfg-nf-card">
                <Text style={styles.h}>Nota Fiscal (pelo Asaas)</Text>
                <Pressable testID="cfg-nf-enabled" onPress={() => set("nf_enabled" as any, !(cfg as any).nf_enabled)} style={styles.nfToggle} accessibilityRole="switch" accessibilityState={{ checked: !!(cfg as any).nf_enabled }}>
                  <MaterialCommunityIcons name={(cfg as any).nf_enabled ? "toggle-switch" : "toggle-switch-off-outline"} size={44} color={(cfg as any).nf_enabled ? colors.success : colors.muted} />
                  <Text style={styles.nfT}>{(cfg as any).nf_enabled ? "Emissão automática LIGADA" : "Emissão automática desligada"}</Text>
                </Pressable>
                <Row label="Código do serviço municipal (da sua prefeitura)" testID="cfg-nf-code" value={(cfg as any).nf_service_code || ""} onChange={(v) => set("nf_service_code" as any, v)} />
                <Row label="Descrição do serviço na nota (opcional)" testID="cfg-nf-name" value={(cfg as any).nf_service_name || ""} onChange={(v) => set("nf_service_name" as any, v)} />
                <Row label="ISS (%)" testID="cfg-nf-iss" value={String((cfg as any).nf_iss_pct ?? 0)} onChange={(v) => set("nf_iss_pct" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Text style={styles.nfHint}>Com a emissão ligada e o código preenchido, a nota é emitida sozinha a cada pagamento confirmado. Antes, faça o cadastro fiscal da empresa no Asaas (Notas Fiscais → Configurações).</Text>
                <InvoiceList />
              </View>
              <View style={styles.card}>
                <Text style={styles.h}>Textos</Text>
                <Row label="Título do botão principal" testID="cfg-welcome-title" value={cfg.welcome_title} onChange={(v) => set("welcome_title", v)} />
                <Row label="Texto do botão principal" testID="cfg-welcome-text" value={cfg.welcome_text} onChange={(v) => set("welcome_text", v)} multiline />
                <Row label="Mensagem do 'Preciso de ajuda'" testID="cfg-help-message" value={cfg.help_message} onChange={(v) => set("help_message", v)} multiline />
                <Row label="Telefone de atendimento" testID="cfg-support-phone" value={cfg.support_phone} onChange={(v) => set("support_phone", v)} />
                <Row label="WhatsApp do sistema (chatbot) — vira botão no balão, o número não aparece" testID="cfg-system-phone" value={(cfg as any).system_phone || ""} onChange={(v) => set("system_phone" as any, v)} />
                <Row label="Valor mínimo da reunião do advogado (R$)" testID="cfg-min-lawyer" value={String((cfg as any).min_price_lawyer ?? 150)} onChange={(v) => set("min_price_lawyer" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="Valor mínimo da consulta médica (R$)" testID="cfg-min-doctor" value={String((cfg as any).min_price_doctor ?? 250)} onChange={(v) => set("min_price_doctor" as any, v.replace(/[^\d.,]/g, ""))} numeric />
                <Row label="E-mail da equipe (recebe todos os pedidos novos)" testID="cfg-notify-email" value={cfg.notify_email || ""} onChange={(v) => set("notify_email", v.trim())} />
              </View>
              <View style={styles.card}>
                <Text style={styles.h}>Passo a passo do Meu INSS</Text>
                {steps.map((s, i) => (
                  <View key={i} style={styles.stepBox}>
                    <View style={styles.stepHead}>
                      <Text style={styles.stepNum}>Passo {i + 1}</Text>
                      <Pressable testID={`cfg-step-remove-${i}`} onPress={() => set("govbr_steps", steps.filter((_, j) => j !== i))} hitSlop={8}><MaterialCommunityIcons name="delete" size={24} color={colors.error} /></Pressable>
                    </View>
                    <TextInput testID={`cfg-step-title-${i}`} style={styles.input} value={s.title} onChangeText={(v) => set("govbr_steps", steps.map((x, j) => (j === i ? { ...x, title: v } : x)))} placeholder="Título" placeholderTextColor={colors.muted} />
                    <TextInput testID={`cfg-step-text-${i}`} style={[styles.input, { minHeight: 80, textAlignVertical: "top", paddingTop: spacing.sm }]} multiline value={s.text} onChangeText={(v) => set("govbr_steps", steps.map((x, j) => (j === i ? { ...x, text: v } : x)))} placeholder="Explicação" placeholderTextColor={colors.muted} />
                  </View>
                ))}
                <PrimaryButton testID="cfg-step-add" title="Adicionar passo" variant="outline" onPress={() => set("govbr_steps", [...steps, { title: "", text: "" }])} />
              </View>
              <View style={styles.card}>
                <Text style={styles.h}>Empresa contratada (aparece nos contratos)</Text>
                <Text style={styles.muted}>Empresa de tecnologia (software). Advogados e médicos são profissionais independentes cadastrados.</Text>
                <Row label="Razão social" testID="cfg-office-name" value={cfg.office_name || ""} onChange={(v) => set("office_name" as any, v)} />
                <Row label="CNPJ" testID="cfg-company-cnpj" value={(cfg as any).company_cnpj || ""} onChange={(v) => set("company_cnpj" as any, v)} />
                <Row label="Sócio / representante (único signatário)" testID="cfg-company-rep" value={(cfg as any).company_rep_name || ""} onChange={(v) => set("company_rep_name" as any, v)} />
                <Row label="CPF do sócio" testID="cfg-company-rep-cpf" value={(cfg as any).company_rep_cpf || ""} onChange={(v) => set("company_rep_cpf" as any, v)} />
                <Row label="Endereço da empresa" testID="cfg-office-address" value={cfg.office_address || ""} onChange={(v) => set("office_address" as any, v)} multiline />
              </View>
              <View style={styles.card}>
                <Text style={styles.h}>CRM e IA de atendimento</Text>
                <Text style={styles.muted}>O app envia cada novo cliente, pedido de ajuda, documento, adesão e resultado da triagem para estes endereços (webhook, JSON assinado com HMAC-SHA256 no cabeçalho X-INSS-Facil-Signature).</Text>
                <Row label="Webhook do CRM (https://...)" testID="cfg-crm-webhook" value={cfg.crm_webhook_url || ""} onChange={(v) => set("crm_webhook_url" as any, v.trim())} />
                <Row label="Webhook da IA de atendimento (https://...)" testID="cfg-attendant-webhook" value={cfg.attendant_webhook_url || ""} onChange={(v) => set("attendant_webhook_url" as any, v.trim())} />
                <Row label="Chave secreta de assinatura" testID="cfg-webhook-secret" value={cfg.webhook_secret || ""} onChange={(v) => set("webhook_secret" as any, v.trim())} secure />
                <PrimaryButton testID="cfg-test-webhook" title="Enviar teste" variant="outline" onPress={async () => { try { await api("/admin/integrations/test-webhook", { method: "POST" }); setMsg({ ok: true, text: "Teste entregue com sucesso." }); } catch (e: any) { setMsg({ ok: false, text: e.message === "webhook_url_invalida" ? "Salve um endereço https:// válido antes de testar." : "O endereço não respondeu ao teste." }); } }} />
              </View>
              <View style={styles.card}>
                <Text style={styles.h}>Inteligência artificial das perguntas</Text>
                <Text style={styles.muted}>Escolha a IA principal. Se ela falhar, a outra responde automaticamente.</Text>
                <View style={{ flexDirection: "row", gap: spacing.sm }}>
                  {[{ k: "claude", l: "Claude" }, { k: "gpt", l: "ChatGPT" }].map((o) => (
                    <Pressable key={o.k} testID={`cfg-ai-${o.k}`} onPress={() => set("ai_provider" as any, o.k)} style={[styles.aiOpt, (cfg as any).ai_provider === o.k && styles.aiOn]}>
                      <Text style={[styles.aiText, (cfg as any).ai_provider === o.k && { color: colors.onBrandPrimary }]}>{o.l}</Text>
                    </Pressable>
                  ))}
                </View>
                <PrimaryButton testID="cfg-ai-test" title="Testar as duas IAs" variant="outline" onPress={async () => { try { const r: any = await api("/admin/ai/test", { method: "POST" }); setMsg({ ok: true, text: `Claude: ${r.anthropic} · ChatGPT: ${r.openai}` }); } catch { setMsg({ ok: false, text: "Erro ao testar IAs." }); } }} />
              </View>
              <GeminiKeyCard />
              <ImagemIACard />
              <PrimaryButton testID="cfg-save" title="Salvar alterações" onPress={save} loading={busy} />
              {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]}>{msg.text}</Text> : null}
              {integrations}
            </>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

function Row({ label, value, onChange, testID, numeric, multiline, secure }: { label: string; value: string; onChange: (v: string) => void; testID: string; numeric?: boolean; multiline?: boolean; secure?: boolean }) {
  return (
    <View style={{ gap: 4 }}>
      <Text style={styles.label}>{label}</Text>
      <TextInput testID={testID} style={[styles.input, multiline && { minHeight: 80, textAlignVertical: "top", paddingTop: spacing.sm }]} value={value} onChangeText={onChange} keyboardType={numeric ? "number-pad" : "default"} multiline={multiline} secureTextEntry={secure} autoCapitalize="none" />
    </View>
  );
}

function Status({ ok, text }: { ok?: boolean; text: string }) {
  return (
    <View style={styles.status}>
      <MaterialCommunityIcons name={ok ? "check-circle" : "alert-circle"} size={24} color={ok ? colors.success : colors.warning} />
      <Text style={styles.line}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  nfToggle: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  nfT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  nfHint: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  root: { flex: 1, backgroundColor: colors.surface },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  line: { flex: 1, fontSize: fontSize.base, color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  stepBox: { gap: 6, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  stepHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  stepNum: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandSecondary },
  status: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  copy: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  copyText: { flex: 1, flexShrink: 1, fontSize: 13, color: colors.onSurface },
  msg: { fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
  aiOpt: { flex: 1, minHeight: 52, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  aiOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  aiText: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
});
