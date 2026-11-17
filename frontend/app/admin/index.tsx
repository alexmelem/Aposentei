import { useCallback, useRef, useState } from "react";
import { ActivityIndicator, FlatList, Linking, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter, useLocalSearchParams } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { fmtDate } from "@/src/utils/format";
import { FinancePanel } from "@/src/components/admin/FinancePanel";
import { AiStudioPanel } from "@/src/components/admin/AiStudioPanel";
import { MeetingsCalendar } from "@/src/components/admin/MeetingsCalendar";

const money = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const CFILTERS = [
  { k: "todos", l: "Todos" }, { k: "atraso", l: "Em atraso" }, { k: "sem_plano", l: "Sem plano" }, { k: "sem_pedido", l: "Sem pedido" },
  { k: "em_preparacao", l: "Preparando" }, { k: "protocolado", l: "Protocolado" }, { k: "em_analise", l: "Em análise" }, { k: "exigencia", l: "Exigência" }, { k: "pericia_agendada", l: "Perícia" }, { k: "avaliacao_social_agendada", l: "Avaliação social" },
  { k: "deferido", l: "Aprovado" }, { k: "indeferido", l: "Negado" }, { k: "recurso", l: "Recurso" }, { k: "judicial", l: "Na Justiça" }, { k: "rescindido", l: "Rescindido" },
];
type Tab = "tarefas" | "pedidos" | "clientes" | "cnis" | "financeiro" | "estudio" | "advogados" | "ajustes";
const TABS: { key: Tab; label: string; icon: any }[] = [
  { key: "tarefas", label: "Tarefas pendentes", icon: "clipboard-check-multiple" },
  { key: "pedidos", label: "Reuniões agendadas", icon: "calendar-account" },
  { key: "clientes", label: "Clientes", icon: "account-group" },
  { key: "cnis", label: "Pedidos CNIS", icon: "file-search" },
  { key: "financeiro", label: "Financeiro", icon: "cash-multiple" },
  { key: "estudio", label: "Estúdio IA", icon: "robot" },
  { key: "advogados", label: "Advogados", icon: "scale-balance" },
  { key: "ajustes", label: "Ajustes do app", icon: "cog" },
];
const STATUS: Record<string, { label: string; color: string }> = {
  aguardando_advogado: { label: "Aguardando advogado", color: colors.warning },
  confirmado: { label: "Confirmado", color: colors.success },
  concluido: { label: "Concluído", color: colors.info },
  cancelado: { label: "Cancelado", color: colors.error },
};



export default function AdminHome() {
  const insets = useSafeAreaInsets();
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
      const path = t === "tarefas" ? "/admin/tasks" : t === "pedidos" ? "/admin/requests" : t === "clientes" ? "/admin/clients" : t === "advogados" ? "/admin/lawyers" : t === "cnis" ? "/admin/cnis-support" : null;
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

  const renderItem = ({ item, index }: any) => {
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
          <Pressable testID={`admin-task-done-${index}`} onPress={() => finishTask(item.task_id)} style={styles.doneBtn} accessibilityRole="button">
            <MaterialCommunityIcons name="check-circle" size={22} color={colors.success} /><Text style={styles.doneBtnText}>Marcar como feita</Text>
          </Pressable>
        </View>
      );
    }
    if (tab === "pedidos") {
      const st = STATUS[item.status] || { label: item.status, color: colors.muted };
      return (
        <Pressable testID={`admin-request-${item.appointment_id}`} style={styles.card} onPress={() => router.push(`/admin/request/${item.appointment_id}`)}>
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
    if (tab === "clientes") {
      return (
        <Pressable testID={`admin-client-${item.user_id}`} style={styles.card} onPress={() => router.push(`/admin/client/${item.user_id}`)}>
          <Text style={styles.cardTitle}>{item.name}</Text>
          <Text style={styles.cardLine}>{item.email}</Text>
          <Text style={styles.cardSub}>{item.benefit_name || "Sem triagem"} · {item.documents} doc(s) · {item.adhesion ? (item.adhesion.with_lawyer ? "Apoio jurídico" : "Apoio do App") : "sem plano"}</Text>
          <Text style={styles.cardLine} testID={`admin-client-status-${item.user_id}`}>{item.rescinded ? "Rescindido" : item.case_label}</Text>
          <Text style={styles.cardLine}>Pago: <Text style={{ color: colors.success, fontWeight: "800" }}>{money(item.paid)}</Text> · Em atraso: <Text style={{ color: item.overdue > 0 ? colors.error : colors.muted, fontWeight: "800" }}>{money(item.overdue)}</Text></Text>
        </Pressable>
      );
    }
    return (
      <Pressable testID={`admin-lawyer-${item.lawyer_id}`} style={styles.card} onPress={() => router.push({ pathname: "/admin/lawyer", params: { id: item.lawyer_id } })}>
        <Text style={styles.cardTitle}>{item.name}</Text>
        <Text style={styles.cardLine}>{item.specialty} · {item.oab}</Text>
        <Text style={styles.cardSub}>{item.email || "sem e-mail (não recebe convite do Google Agenda)"}</Text>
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
        <Pressable testID="admin-logout" onPress={signOut} style={styles.iconBtn}><MaterialCommunityIcons name="logout" size={26} color={colors.error} /></Pressable>
      </View>
      <View style={styles.tabsRow}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm, paddingHorizontal: spacing.md, alignItems: "center" }}>
          {TABS.map((t) => (
            <Pressable key={t.key} testID={`admin-tab-${t.key}`} onPress={() => selectTab(t.key)} style={[styles.chip, tab === t.key && styles.chipOn]}>
              <MaterialCommunityIcons name={t.icon} size={18} color={tab === t.key ? colors.onBrandPrimary : colors.onSurface} />
              <Text style={[styles.chipText, tab === t.key && { color: colors.onBrandPrimary }]}>{t.label}</Text>
              {t.key === "financeiro" && late ? <View style={styles.badge} testID="admin-late-badge"><Text style={styles.badgeText}>{late}</Text></View> : null}
            </Pressable>
          ))}
        </ScrollView>
      </View>
      {late && tab !== "financeiro" ? (
        <Pressable testID="admin-late-banner" style={styles.lateBanner} onPress={() => selectTab("financeiro")}>
          <MaterialCommunityIcons name="alert-octagon" size={24} color={colors.error} />
          <Text style={styles.lateText}>{late} cliente(s) com pagamento em atraso. Ver financeiro</Text>
        </Pressable>
      ) : null}

      {tab === "financeiro" ? (
        <FinancePanel bottom={insets.bottom} />
      ) : tab === "estudio" ? (
        <AiStudioPanel bottom={insets.bottom} />
      ) : tab === "ajustes" ? (
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }}>
          <Item testID="admin-open-settings" icon="tune" label="Valores, textos e tutorial" onPress={() => router.push("/admin/settings")} />
          <Item testID="admin-open-integrations" icon="google" label="Google Agenda e Asaas" onPress={() => router.push({ pathname: "/admin/settings", params: { section: "integracoes" } })} />
          <Item testID="admin-open-leads" icon="account-multiple-plus" label="Captação: Instagram, Facebook e links" onPress={() => router.push("/admin/leads")} />
          <Item testID="admin-open-client-app" icon="cellphone" label="Ver o app como cliente" onPress={() => router.push("/(tabs)")} />
        </ScrollView>
      ) : loading ? (
        <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View>
      ) : (
        <FlatList
          data={tab === "pedidos" && view === "calendario" ? [] : tab === "clientes" ? data.filter((c) => cfilter === "todos" || (cfilter === "atraso" ? c.overdue > 0 : cfilter === "sem_plano" ? !c.adhesion : cfilter === "rescindido" ? c.rescinded : (c.case_status || "sem_pedido") === cfilter)) : data}
          keyExtractor={(i) => i.task_id || i.appointment_id || i.asaas_payment_id || i.user_id || i.lawyer_id}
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
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm }}>
                {CFILTERS.map((f) => (
                  <Pressable key={f.k} testID={`admin-cfilter-${f.k}`} onPress={() => setCfilter(f.k)} style={[styles.chip, cfilter === f.k && styles.chipOn]}>
                    <Text style={[styles.chipText, cfilter === f.k && { color: colors.onBrandPrimary }]}>{f.l}</Text>
                  </Pressable>
                ))}
              </ScrollView>
            </View>
          ) : tab === "advogados" ? (
            <Pressable testID="admin-add-lawyer" style={styles.addBtn} onPress={() => router.push("/admin/lawyer")}>
              <MaterialCommunityIcons name="plus-circle" size={26} color={colors.onBrandSecondary} /><Text style={styles.addText}>Cadastrar advogado</Text>
            </Pressable>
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
  doneBtn: { flexDirection: "row", gap: 6, alignItems: "center", minHeight: 44, alignSelf: "flex-start" },
  doneBtnText: { fontSize: fontSize.base, fontWeight: "700", color: colors.success },
  root: { flex: 1, backgroundColor: colors.surface },
  header: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.sm },
  title: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted },
  iconBtn: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  tabsRow: { height: 56, borderBottomWidth: 1, borderBottomColor: colors.border },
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
