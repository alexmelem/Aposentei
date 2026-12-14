import { ProtocoloTaskActions } from "@/src/components/admin/ProtocoloTaskActions";
import { useCallback, useRef, useState } from "react";
import { ActivityIndicator, Alert, FlatList, Linking, Platform, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter, useLocalSearchParams } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { fmtDate } from "@/src/utils/format";
import { FinancePanel } from "@/src/components/admin/FinancePanel";
import { PromoCodesPanel } from "@/src/components/admin/PromoCodesPanel";
import { CampanhasPanel } from "@/src/components/admin/CampanhasPanel";
import { SupportChatsPanel } from "@/src/components/admin/SupportChatsPanel";
import { SuportePedidosPanel } from "@/src/components/admin/SuportePedidosPanel";
import { UsuariosCrmPanel } from "@/src/components/admin/UsuariosCrmPanel";
import { CreditsPanel } from "@/src/components/admin/CreditsPanel";
import { AiStudioPanel } from "@/src/components/admin/AiStudioPanel";
import { IntegrationHealth } from "@/src/components/admin/IntegrationHealth";
import { AcbrCreditos } from "@/src/components/admin/AcbrCreditos";
import { IaSaldoCard } from "@/src/components/admin/IaSaldoCard";
import { MeetingsCalendar } from "@/src/components/admin/MeetingsCalendar";
import { waDigits } from "@/src/utils/whatsapp";

const money = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const CFILTERS = [
  { k: "todos", l: "Todos" }, { k: "atraso", l: "Em atraso" }, { k: "sem_plano", l: "Sem plano" }, { k: "sem_pedido", l: "Sem pedido" },
  { k: "em_preparacao", l: "Preparando" }, { k: "protocolado", l: "Protocolado" }, { k: "em_analise", l: "Em análise" }, { k: "exigencia", l: "Exigência" }, { k: "pericia_agendada", l: "Perícia" }, { k: "avaliacao_social_agendada", l: "Avaliação social" },
  { k: "deferido", l: "Aprovado" }, { k: "indeferido", l: "Negado" }, { k: "recurso", l: "Recurso" }, { k: "judicial", l: "Na Justiça" }, { k: "rescindido", l: "Rescindido" },
];
type Tab = "tarefas" | "pedidos" | "clientes" | "cnis" | "ppp" | "assinaturas" | "depoimentos" | "financeiro" | "cupons" | "duvidas" | "suporte" | "creditos" | "estudio" | "ajustes" | "usuarios";
const TABS: { key: Tab; label: string; icon: any }[] = [
  { key: "tarefas", label: "Tarefas pendentes", icon: "clipboard-check-multiple" },
  { key: "duvidas", label: "Dúvidas sobre o app", icon: "chat-question" },
  { key: "suporte", label: "Pedidos de suporte", icon: "email-alert-outline" },
  { key: "creditos", label: "Créditos", icon: "wallet" },
  { key: "clientes", label: "Clientes", icon: "account-group" },
  { key: "usuarios", label: "Usuários e assinaturas", icon: "account-cog" },
  { key: "cnis", label: "Pedidos CNIS", icon: "file-search" },
  { key: "ppp", label: "Pareceres PPP", icon: "file-certificate" },
  { key: "assinaturas", label: "Assinaturas", icon: "draw-pen" },
  { key: "depoimentos", label: "Depoimentos", icon: "star-circle" },
  { key: "financeiro", label: "Financeiro", icon: "cash-multiple" },
  { key: "cupons", label: "Códigos de desconto", icon: "ticket-percent" },
  { key: "campanhas", label: "Campanhas grátis", icon: "bullhorn-outline" },
  { key: "estudio", label: "Estúdio IA", icon: "robot" },
  { key: "ajustes", label: "Ajustes do app", icon: "cog" },
];
// Abas agrupadas: menos botões no topo; cada grupo mostra suas sub-abas.
const GROUPS: { key: string; label: string; icon: any; tabs: Tab[] }[] = [
  { key: "tarefas", label: "Tarefas", icon: "clipboard-check-multiple", tabs: ["tarefas", "suporte", "duvidas", "creditos"] },
  { key: "clientes", label: "Clientes", icon: "account-group", tabs: ["usuarios", "clientes", "assinaturas"] },
  { key: "servicos", label: "Serviços", icon: "briefcase-check", tabs: ["cnis", "ppp", "depoimentos"] },
  { key: "financeiro", label: "Financeiro", icon: "cash-multiple", tabs: ["financeiro", "cupons", "campanhas"] },
  { key: "mais", label: "Mais", icon: "dots-horizontal-circle", tabs: ["estudio", "ajustes"] },
];
const groupOf = (t: Tab) => GROUPS.find((g) => g.tabs.includes(t)) || GROUPS[0];
const STATUS: Record<string, { label: string; color: string }> = {
  aguardando_advogado: { label: "Aguardando advogado", color: colors.warning },
  confirmado: { label: "Confirmado", color: colors.success },
  concluido: { label: "Concluído", color: colors.info },
  cancelado: { label: "Cancelado", color: colors.error },
};



const signMessage = (item: any) => {
  const docs: string[] = item.documents || [];
  return `Olá, ${(item.name || "").split(" ")[0] || "tudo bem"}! Aqui é da equipe Aposentei!\n\n` +
    `${docs.length === 1 ? "Falta você assinar 1 documento:" : `Falta você assinar ${docs.length} documentos:`}\n` +
    docs.map((d) => `• ${d}`).join("\n") +
    "\n\nSem a sua assinatura, não podemos enviar o pedido ao INSS.\n\nÉ fácil:\n1. Abra o aplicativo.\n2. Toque em “Meu pedido”.\n3. Toque em “Assinar os documentos”.\n4. Tire uma foto do seu rosto e confirme.\n\nLeva 2 minutos. Precisa de ajuda? Responda esta mensagem.";
};

export default function AdminHome() {
  const insets = useSafeAreaInsets();
  const wide = useWindowDimensions().width >= 768;
  const router = useRouter();
  const { signOut, user } = useAuth();
  const { tab: tabParam } = useLocalSearchParams<{ tab?: string }>();
  const [tab, setTab] = useState<Tab>((tabParam as Tab) || "tarefas");
  const [data, setData] = useState<any[]>([]);
  const [cfilter, setCfilter] = useState("todos");
  const [loading, setLoading] = useState(true);
  const [late, setLate] = useState(0);
  const [view, setView] = useState<"calendario" | "lista">("calendario");

  const reqId = useRef(0);
  const load = useCallback(async (t: Tab) => {
    const my = ++reqId.current; // ignora respostas atrasadas de uma aba anterior
    setLoading(true); setData([]);
    try {
      const path = t === "tarefas" ? "/admin/tasks" : t === "pedidos" ? "/admin/requests" : t === "clientes" ? "/admin/clients" : t === "cnis" ? "/admin/cnis-support" : t === "ppp" ? "/admin/ppp" : t === "assinaturas" ? "/admin/signatures" : t === "depoimentos" ? "/admin/testimonials" : null;
      const rows = path ? await api<any[]>(path) : [];
      if (my === reqId.current) setData(rows);
      api<any>("/admin/finance").then((f) => setLate(f.delinquent_count || 0)).catch(() => {});
    } catch { if (my === reqId.current) setData([]); } finally { if (my === reqId.current) setLoading(false); }
  }, []);
  useFocusEffect(useCallback(() => { load(tab); }, [tab, load]));
  // Limpa os dados no mesmo render da troca de aba, para a lista nova nunca receber linhas da aba anterior.
  const selectTab = (t: Tab) => { if (t !== tab) { setData([]); setLoading(true); } setTab(t); };

  const exportCsv = async (kind: "tasks" | "clients") => {
    try { const r = await api<any>(`/admin/${kind}/export-link`, { method: "POST" }); Linking.openURL(`${API_URL}${r.url}`); } catch {}
  };
  const exportTasks = () => exportCsv("tasks");
  const finishTask = async (id: string) => {
    try { await api(`/admin/tasks/${encodeURIComponent(id)}/done`, { method: "POST" }); setData((d) => d.filter((x) => x.task_id !== id)); } catch {}
  };

  const reviewTestimonial = async (id: string, status: "aprovado" | "recusado") => {
    try {
      await api(`/admin/testimonials/${encodeURIComponent(id)}/status`, { method: "POST", body: JSON.stringify({ status }) });
      setData((d) => d.map((x) => x.testimonial_id === id ? { ...x, status, status_label: status === "aprovado" ? "Publicado" : "Não publicado" } : x));
    } catch {
      if (Platform.OS === "web") window.alert("Não foi possível salvar. Tente de novo em instantes.");
      else Alert.alert("Não foi possível salvar", "Tente de novo em instantes.");
    }
  };

  const renderItem = ({ item, index }: any) => {
    if (tab === "depoimentos") {
      const c = item.status === "aprovado" ? colors.success : item.status === "recusado" ? colors.error : colors.warning;
      return (
        <View testID={`admin-testimonial-${index}`} style={styles.card}>
          <View style={styles.cardHead}>
            <Text style={styles.cardTitle}>{item.name}</Text>
            <View style={[styles.pill, { backgroundColor: c }]}><Text style={styles.pillText}>{item.status_label}</Text></View>
          </View>
          <Text style={styles.cardSub}>{[item.city, item.benefit].filter(Boolean).join(" · ") || "-"}</Text>
          <Text style={[styles.cardLine, { color: colors.warning }]}>{"★".repeat(item.rating)}{"☆".repeat(5 - item.rating)}</Text>
          <Text style={styles.cardLine}>“{item.text}”</Text>
          <View style={{ flexDirection: "row", gap: spacing.md }}>
            {item.status !== "aprovado" ? (
              <Pressable testID={`admin-testimonial-approve-${index}`} onPress={() => reviewTestimonial(item.testimonial_id, "aprovado")} style={styles.doneBtn} accessibilityRole="button">
                <MaterialCommunityIcons name="check-circle" size={22} color={colors.success} /><Text style={styles.doneBtnText}>Publicar</Text>
              </Pressable>
            ) : null}
            {item.status !== "recusado" ? (
              <Pressable testID={`admin-testimonial-reject-${index}`} onPress={() => reviewTestimonial(item.testimonial_id, "recusado")} style={styles.doneBtn} accessibilityRole="button">
                <MaterialCommunityIcons name="close-circle" size={22} color={colors.error} /><Text style={[styles.doneBtnText, { color: colors.error }]}>{item.status === "aprovado" ? "Retirar da página" : "Não publicar"}</Text>
              </Pressable>
            ) : null}
          </View>
        </View>
      );
    }
    if (tab === "tarefas") {
      return (
        <View testID={`admin-task-${index}`} style={styles.card}>
          <Pressable onPress={() => router.push(`/admin/client/${item.user_id}`)} accessibilityRole="button">
            <View style={styles.cardHead}>
              <Text style={styles.cardTitle}>{index + 1}. {item.label}</Text>
            </View>
            <Text style={styles.cardLine}>{item.name} · desde {item.at ? new Date(item.at).toLocaleDateString("pt-BR") : "-"}</Text>
            <Text style={styles.cardSub}>{item.detail}</Text>
          </Pressable>
          {item.type === "protocolo_srv" ? <ProtocoloTaskActions userId={item.user_id} /> : null}
          {item.type === "followup" && item.wa ? (
            <Pressable testID={`admin-task-wa-${index}`} style={styles.waBtn} accessibilityRole="button"
              onPress={() => Linking.openURL(item.wa)}>
              <MaterialCommunityIcons name="whatsapp" size={24} color={colors.surface} />
              <Text style={styles.waText}>Enviar mensagem no WhatsApp</Text>
            </Pressable>
          ) : null}
          <Pressable testID={`admin-task-done-${index}`} onPress={() => finishTask(item.task_id)} style={styles.doneBtn} accessibilityRole="button">
            <MaterialCommunityIcons name="check-circle" size={22} color={colors.success} /><Text style={styles.doneBtnText}>Marcar como feita</Text>
          </Pressable>
        </View>
      );
    }
    if (tab === "pedidos") {
      const st = STATUS[item.status] || { label: item.status, color: colors.muted };
      return (
        <Pressable testID={`admin-request-${item.appointment_id}`} style={styles.card}>
          <View style={styles.cardHead}>
            <Text style={styles.cardTitle}>{item.client?.name || "Cliente"}</Text>
            <View style={[styles.pill, { backgroundColor: st.color }]}><Text style={styles.pillText}>{st.label}</Text></View>
          </View>
          <Text style={styles.cardLine}>{fmtDate(item.scheduled_at)} · {item.step || item.topic}</Text>
          <Text style={styles.cardSub}>Advogado: {item.lawyer_name} · {item.documents?.length || 0} documento(s)</Text>
          {item.summary ? <Text style={styles.cardSub} numberOfLines={3}>{item.summary}</Text> : null}
        </Pressable>
      );
    }
    if (tab === "cnis") {
      const c = item.status === "pago" ? colors.error : item.status === "aguardando_pagamento" ? colors.warning : colors.success;
      return (
        <Pressable testID={`admin-cnis-${item.user_id}`} style={styles.card} onPress={() => router.push(`/admin/client/${item.user_id}`)}>
          <View style={styles.cardHead}>
            <Text style={styles.cardTitle}>{item.name || "Cliente"}</Text>
            <View style={[styles.pill, { backgroundColor: c }]}><Text style={styles.pillText}>{item.status_label}</Text></View>
          </View>
          <Text style={styles.cardLine}>Pedido em {fmtDate(item.created_at)} · R$ {Number(item.value || 0).toFixed(2).replace(".", ",")}</Text>
          <Text style={styles.cardSub}>{item.status === "pago" ? "Emitir o CNIS no Meu INSS e anexar na ficha do cliente." : item.status === "aguardando_pagamento" ? "Aguardando o cliente pagar." : "Concluído."}</Text>
        </Pressable>
      );
    }
    if (tab === "assinaturas") {
      const c = item.days > 7 ? colors.error : item.days >= 3 ? colors.warning : colors.success;
      return (
        <Pressable testID={`admin-sign-${item.user_id}`} style={styles.card} onPress={() => router.push(`/admin/client/${item.user_id}`)}>
          <View style={styles.cardHead}>
            <Text style={styles.cardTitle}>{item.name || "Cliente"}</Text>
            <View style={[styles.pill, { backgroundColor: c }]}><Text style={styles.pillText}>{item.days === 0 ? "hoje" : item.days === 1 ? "há 1 dia" : `há ${item.days} dias`}</Text></View>
          </View>
          <Text style={styles.cardLine}>{item.count} documento(s) sem assinar{item.phone ? ` · ${item.phone}` : ""}</Text>
          <Text style={styles.cardSub} numberOfLines={3}>{item.documents.join(" · ")}</Text>
          <Text style={styles.cardSub}>{item.active ? `Lembretes enviados: ${item.reminders} de 3` : "Sem plano ativo (não recebe lembrete)"}</Text>
          {waDigits(item.phone) ? (
            <Pressable testID={`admin-sign-whatsapp-${item.user_id}`} style={styles.waBtn} accessibilityRole="button"
              onPress={() => Linking.openURL(`https://wa.me/${waDigits(item.phone)}?text=${encodeURIComponent(signMessage(item))}`)}>
              <MaterialCommunityIcons name="whatsapp" size={24} color={colors.surface} />
              <Text style={styles.waText}>Chamar no WhatsApp</Text>
            </Pressable>
          ) : <Text style={styles.cardSub} testID={`admin-sign-nophone-${item.user_id}`}>Sem WhatsApp cadastrado.</Text>}
        </Pressable>
      );
    }
    if (tab === "ppp") {
      const c = item.status === "pago" ? colors.error : item.status === "aguardando_pagamento" ? colors.warning : colors.success;
      return (
        <Pressable testID={`admin-ppp-${item.ppp_id}`} style={styles.card} onPress={() => router.push(`/admin/client/${item.user_id}`)}>
          <View style={styles.cardHead}>
            <Text style={styles.cardTitle}>{item.name || "Cliente"}</Text>
            <View style={[styles.pill, { backgroundColor: c }]}><Text style={styles.pillText}>{item.status_label}</Text></View>
          </View>
          <Text style={styles.cardLine}>Pedido em {fmtDate(item.created_at)} · R$ {Number(item.value || 0).toFixed(2).replace(".", ",")}</Text>
          <Text style={styles.cardSub}>{item.status === "pago" ? "Revisar o rascunho da IA e liberar o parecer na ficha do cliente." : item.status === "aguardando_pagamento" ? "Aguardando o cliente pagar." : "Parecer liberado."}</Text>
        </Pressable>
      );
    }
    if (tab === "clientes") {
      return (
        <Pressable testID={`admin-client-${item.user_id}`} style={styles.card} onPress={() => router.push(`/admin/client/${item.user_id}`)}>
          <Text style={styles.cardTitle}>{item.name}</Text>
          <Text style={styles.cardLine}>{item.email}</Text>
          <Text style={styles.cardSub}>{item.benefit_name || "Sem triagem"} · {item.documents} doc(s) · {item.adhesion ? (item.adhesion.with_lawyer ? "Apoio jurídico" : "Equipe de Suporte Administrativo") : "sem plano"}</Text>
          <Text style={styles.cardLine} testID={`admin-client-status-${item.user_id}`}>{item.rescinded ? "Rescindido" : item.case_label}</Text>
          {item.docs_missing?.length ? (
            <Text style={[styles.cardLine, { color: colors.warning, fontWeight: "800" }]} testID={`admin-client-docs-missing-${item.user_id}`}>Falta enviar: {item.docs_missing.join(", ")}</Text>
          ) : (
            <Text style={[styles.cardLine, { color: colors.success, fontWeight: "700" }]} testID={`admin-client-docs-ok-${item.user_id}`}>Documentos pessoais enviados</Text>
          )}
          <Text style={styles.cardLine}>Pago: <Text style={{ color: colors.success, fontWeight: "800" }}>{money(item.paid)}</Text> · Em atraso: <Text style={{ color: item.overdue > 0 ? colors.error : colors.muted, fontWeight: "800" }}>{money(item.overdue)}</Text></Text>
        </Pressable>
      );
    }
    return (
      <Pressable testID={`admin-lawyer-${item.lawyer_id}`} style={styles.card}>
        <Text style={styles.cardTitle}>{item.name}</Text>
        <Text style={styles.cardLine}>{item.specialty} · {item.oab}</Text>
        <Text style={styles.cardSub}>{item.email || "sem e-mail (não recebe convite do Google Agenda)"}</Text>
        <Text style={styles.cardSub}>Reunião: R$ {Number(item.meeting_fee || 0).toFixed(2).replace(".", ",")} • Boletos pagos: {String(Number(item.success_pct || 0)).replace(".", ",")}% • PIX: {item.pix_key ? `cadastrado (…${String(item.pix_key).slice(-4)})` : "não cadastrado"}</Text>
      </Pressable>
    );
  };

  return (
    <View style={styles.root} testID="admin-home">
      <View style={[styles.header, { paddingTop: insets.top + spacing.sm }]}>
        <Logo size={44} showText={false} />
        <View style={{ flex: 1 }}>
          <Text style={styles.title}>Painel da equipe</Text>
          <Text style={styles.sub}>{user?.email}</Text>
        </View>
        <Pressable testID="admin-switch-profile" onPress={() => router.push("/choose-profile" as any)} style={styles.iconBtn} accessibilityLabel="Trocar perfil"><MaterialCommunityIcons name="account-switch" size={26} color={colors.brandPrimary} /></Pressable>
        <Pressable testID="admin-logout" onPress={signOut} style={styles.iconBtn}><MaterialCommunityIcons name="logout" size={26} color={colors.error} /></Pressable>
      </View>
      <View style={styles.tabsRow}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm, paddingHorizontal: spacing.md, alignItems: "center", flexGrow: wide ? 1 : 0 }}>
          {GROUPS.map((g) => {
            const on = groupOf(tab).key === g.key;
            return (
              <Pressable key={g.key} testID={`admin-group-${g.key}`} onPress={() => selectTab(on ? tab : g.tabs[0])} style={[styles.chip, on && styles.chipOn]}>
                <MaterialCommunityIcons name={g.icon} size={18} color={on ? colors.onBrandPrimary : colors.onSurface} />
                <Text style={[styles.chipText, on && { color: colors.onBrandPrimary }]}>{g.label}</Text>
                {g.key === "financeiro" && late ? <View style={styles.badge} testID="admin-late-badge"><Text style={styles.badgeText}>{late}</Text></View> : null}
              </Pressable>
            );
          })}
        </ScrollView>
        {groupOf(tab).tabs.length > 1 ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm, paddingHorizontal: spacing.md, paddingTop: spacing.xs, alignItems: "center" }}>
            {groupOf(tab).tabs.map((k) => {
              const t = TABS.find((x) => x.key === k)!;
              const on = tab === k;
              return (
                <Pressable key={k} testID={`admin-tab-${k}`} onPress={() => selectTab(k)} style={[styles.subChip, on && styles.subChipOn]}>
                  <MaterialCommunityIcons name={t.icon} size={16} color={on ? colors.brandPrimary : colors.muted} />
                  <Text style={[styles.subChipText, on && { color: colors.brandPrimary }]}>{t.label}</Text>
                </Pressable>
              );
            })}
          </ScrollView>
        ) : null}
      </View>
      {late && tab !== "financeiro" ? (
        <Pressable testID="admin-late-banner" style={styles.lateBanner} onPress={() => selectTab("financeiro")}>
          <MaterialCommunityIcons name="alert-octagon" size={24} color={colors.error} />
          <Text style={styles.lateText}>{late} cliente(s) com pagamento em atraso. Ver financeiro</Text>
        </Pressable>
      ) : null}

      {tab === "financeiro" ? (
        <FinancePanel bottom={insets.bottom} />
      ) : tab === "duvidas" ? (
        <SupportChatsPanel bottom={insets.bottom} />
      ) : tab === "usuarios" ? (
        <UsuariosCrmPanel bottom={insets.bottom} />
      ) : tab === "suporte" ? (
        <SuportePedidosPanel bottom={insets.bottom} />
      ) : tab === "creditos" ? (
        <CreditsPanel bottom={insets.bottom} />
      ) : tab === "cupons" ? (
        <PromoCodesPanel bottom={insets.bottom} />
      ) : tab === "campanhas" ? (
        <CampanhasPanel bottom={insets.bottom} />
      ) : tab === "estudio" ? (
        <AiStudioPanel bottom={insets.bottom} />

      ) : tab === "ajustes" ? (
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }}>
          <Text style={styles.secao}>Integrações e chaves</Text>
          <Item testID="admin-open-integrations" icon="key-variant" label="Chaves de integração: Gemini, Asaas e Google Agenda" onPress={() => router.push({ pathname: "/admin/settings", params: { section: "integracoes" } })} />
          <IntegrationHealth />
          <AcbrCreditos />
          <IaSaldoCard />
          <Text style={styles.secao}>Assinaturas e cobrança</Text>
          <Item testID="admin-open-canais" icon="chart-box-outline" label="Cadastros e pagamentos por canal (site, web, Android, iPhone)" onPress={() => router.push("/admin/canais" as any)} />
          <Item testID="admin-open-custos-ia" icon="chart-line" label="Custo de IA por perfil e margem das assinaturas" onPress={() => router.push("/admin/custos-ia" as any)} />
          <Item testID="admin-open-teste-links" icon="ticket-confirmation-outline" label="Links de teste grátis (24 horas)" onPress={() => router.push("/admin/teste-links" as any)} />
          <Item testID="admin-open-estornos" icon="cash-refund" label="Cancelamentos e estornos (estado, prazo e decisão)" onPress={() => router.push("/admin/estornos" as any)} />
          <Text style={styles.secao}>Serviços, textos e relatórios</Text>
          <Item testID="admin-open-textos-servicos" icon="text-box-edit-outline" label="Textos dos serviços (editar e aprovar)" onPress={() => router.push("/admin/textos-servicos" as any)} />
          <Item testID="admin-open-qualidade-ia" icon="robot-outline" label="Qualidade da IA (quem escreveu cada relatório e peça)" onPress={() => router.push("/admin/qualidade-ia" as any)} />
          <Item testID="admin-open-settings" icon="tune" label="Valores, textos, imagens do site e tutorial" onPress={() => router.push("/admin/settings")} />
          <Text style={styles.secao}>Base normativa e acervo</Text>
          <Item testID="admin-open-normas" icon="scale-balance" label="Base normativa (carga oficial)" onPress={() => router.push("/admin/normas" as any)} />
          <Item testID="admin-open-calibracao" icon="target" label="Calibrar leitura de documento (CNIS e PPP)" onPress={() => router.push("/admin/calibracao" as any)} />
          <Item testID="admin-open-saude-base" icon="heart-pulse" label="Saúde da base (o que falta e divergências)" onPress={() => router.push("/admin/base-curada" as any)} />
          <Item testID="admin-open-integrity" icon="shield-alert" label="Avisos de integridade do acervo" onPress={() => router.push("/admin/integrity" as any)} />
          <Text style={styles.secao}>Ver como cliente</Text>
          <Item testID="admin-open-client-app" icon="cellphone" label="Ver o app como cliente" onPress={() => router.push("/(tabs)")} />
        </ScrollView>
      ) : loading ? (
        <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View>
      ) : (
        <FlatList
          data={tab === "pedidos" && view === "calendario" ? [] : tab === "clientes" ? data.filter((c) => cfilter === "todos" || (cfilter === "atraso" ? c.overdue > 0 : cfilter === "sem_plano" ? !c.adhesion : cfilter === "rescindido" ? c.rescinded : (c.case_status || "sem_pedido") === cfilter)) : data}
          keyExtractor={(i) => i.testimonial_id || i.task_id || i.appointment_id || i.asaas_payment_id || i.user_id || i.lawyer_id}
          renderItem={renderItem}
          refreshControl={<RefreshControl refreshing={false} onRefresh={() => load(tab)} />}
          contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xxl, flexGrow: 1 }}
          ListHeaderComponent={tab === "tarefas" ? (
            <Pressable testID="admin-tasks-export" style={styles.addBtn} onPress={exportTasks} accessibilityRole="button">
              <MaterialCommunityIcons name="microsoft-excel" size={26} color={colors.onBrandSecondary} /><Text style={styles.addText}>Exportar planilha</Text>
            </Pressable>
          ) : tab === "clientes" ? (
            <View style={{ gap: spacing.sm }}>
              <Pressable testID="admin-clients-export" style={styles.addBtn} onPress={() => exportCsv("clients")} accessibilityRole="button">
                <MaterialCommunityIcons name="microsoft-excel" size={26} color={colors.onBrandSecondary} /><Text style={styles.addText}>Exportar planilha de clientes</Text>
              </Pressable>
              <Text style={styles.sub} testID="admin-clients-count">{data.length} clientes ativos · pago {money(data.reduce((a, c) => a + (c.paid || 0), 0))} · em atraso {money(data.reduce((a, c) => a + (c.overdue || 0), 0))}</Text>
              <ScrollView horizontal={!wide} scrollEnabled={!wide} showsHorizontalScrollIndicator={false} contentContainerStyle={[{ gap: spacing.sm }, wide && { flexDirection: "row", flexWrap: "wrap" }]}>
                {CFILTERS.map((f) => (
                  <Pressable key={f.k} testID={`admin-cfilter-${f.k}`} onPress={() => setCfilter(f.k)} style={[styles.chip, cfilter === f.k && styles.chipOn]}>
                    <Text style={[styles.chipText, cfilter === f.k && { color: colors.onBrandPrimary }]}>{f.l}</Text>
                  </Pressable>
                ))}
              </ScrollView>
            </View>

          ) : tab === "pedidos" ? (
            <View>
              <View style={styles.viewToggle}>
                {(["calendario", "lista"] as const).map((v) => (
                  <Pressable key={v} testID={`admin-view-${v}`} onPress={() => setView(v)} style={[styles.chip, view === v && styles.chipOn]}>
                    <MaterialCommunityIcons name={v === "calendario" ? "calendar-month" : "format-list-bulleted"} size={20} color={view === v ? colors.onBrandPrimary : colors.brandPrimary} />
                    <Text style={[styles.chipText, view === v && { color: colors.onBrandPrimary }]}>{v === "calendario" ? "Calendário" : "Lista"}</Text>
                  </Pressable>
                ))}
              </View>
              {view === "calendario" ? <MeetingsCalendar items={data} /> : null}
            </View>
          ) : null}
          ListEmptyComponent={tab === "pedidos" && view === "calendario" ? null : <Text style={styles.empty} testID="admin-empty">Nada por aqui ainda.</Text>}
        />
      )}
    </View>
  );
}

function Item({ icon, label, onPress, testID }: { icon: any; label: string; onPress: () => void; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={styles.item}>
      <MaterialCommunityIcons name={icon} size={28} color={colors.brandPrimary} />
      <Text style={styles.itemText}>{label}</Text>
      <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  secao: { fontSize: 13, fontWeight: "800", color: colors.muted, textTransform: "uppercase", marginTop: spacing.md },
  subChip: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 999, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  subChipOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  subChipText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  waBtn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.success, marginTop: spacing.xs },
  waText: { color: colors.surface, fontSize: fontSize.base, fontWeight: "800" },
  doneBtn: { flexDirection: "row", gap: 6, alignItems: "center", minHeight: 44, alignSelf: "flex-start" },
  doneBtnText: { fontSize: fontSize.base, fontWeight: "700", color: colors.success },
  root: { flex: 1, backgroundColor: colors.surface },
  header: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.sm },
  title: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted },
  iconBtn: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  tabsRow: { minHeight: 56, justifyContent: "center", borderBottomWidth: 1, borderBottomColor: colors.border },
  chip: { height: 44, flexShrink: 0, flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { fontSize: 15, fontWeight: "700", color: colors.onSurface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: 4, borderWidth: 1, borderColor: colors.border },
  cardHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  cardTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  cardLine: { fontSize: fontSize.base, color: colors.onSurface },
  cardSub: { fontSize: fontSize.sm, color: colors.muted },
  pill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.pill },
  pillText: { color: colors.onSuccess, fontSize: 13, fontWeight: "700" },
  addBtn: { flexDirection: "row", gap: spacing.sm, alignItems: "center", justifyContent: "center", minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandSecondary, marginBottom: spacing.sm },
  addText: { color: colors.onBrandSecondary, fontSize: fontSize.lg, fontWeight: "800" },
  empty: { textAlign: "center", color: colors.muted, fontSize: fontSize.base, marginTop: spacing.xl },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 68, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  itemText: { flex: 1, fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  badge: { minWidth: 22, height: 22, borderRadius: 11, paddingHorizontal: 6, backgroundColor: colors.error, alignItems: "center", justifyContent: "center" },
  badgeText: { color: colors.onBrandPrimary, fontSize: 12, fontWeight: "800" },
  lateBanner: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginHorizontal: spacing.md, marginTop: spacing.sm, padding: spacing.sm, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error },
  lateText: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.error },
  viewToggle: { flexDirection: "row", gap: spacing.sm, marginBottom: spacing.sm },
});
