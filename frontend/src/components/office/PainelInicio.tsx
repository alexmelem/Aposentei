import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { Esqueleto } from "@/src/components/ui/Esqueleto";
import { Inadimplencia } from "./Inadimplencia";

type Props = { nome?: string; escritorio?: string; clients: any[]; cases: any[]; wide: boolean; podeRelatorio: boolean; onVerClientes: () => void; onVerAgenda: () => void };
type Pend = { ag_id: string; titulo: string; data: string; hora: string; tipo: string; cliente: string; faltam?: number; urgencia?: "alta" | "media" | "baixa" };
const ICONE: Record<string, string> = { prazo: "clock-alert-outline", pericia: "stethoscope", audiencia: "gavel", reuniao: "account-group-outline", tarefa: "checkbox-marked-outline", atendimento: "account-voice", outro: "calendar-blank-outline" };

const quando = (iso?: string) => {
  if (!iso) return "";
  const dias = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  return dias <= 0 ? "hoje" : dias === 1 ? "ontem" : dias < 30 ? `${dias} dias atrás` : new Date(iso).toLocaleDateString("pt-BR");
};

function Secao({ t }: { t: string }) {
  return <Text style={s.secao} accessibilityRole="header">{t}</Text>;
}

/** Início do escritório em seções: resumo geral (com relatório do panorama), pendências de hoje e amanhã e atualizações recentes. */
// atalhos do perfil na página inicial: [rótulo, ícone, aba, serviço fiscal]
const ATALHOS: Record<string, [string, string, string, string?][]> = {
  escritorio: [["Novo atendimento", "account-plus-outline", "Clientes"], ["Serviços", "toolbox-outline", "Serviços"], ["Tempo de contribuição", "timer-sand", "Tempo"], ["Calendário", "calendar-month-outline", "Agenda"], ["Administrador", "shield-account-outline", "CRM"]],
  contabil: [["Nova empresa cliente", "domain-plus", "Clientes"], ["Gerar DAS", "barcode", "Fiscal", "integra"], ["Emitir nota", "file-document-edit-outline", "Fiscal", "nfse"], ["Calendário", "calendar-month-outline", "Agenda"], ["Administrador", "shield-account-outline", "CRM"]],
};
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

export function PainelInicio({ nome, escritorio, clients, cases, wide, podeRelatorio, onVerClientes, onVerAgenda, kind = "escritorio", onIr, onAbrirCliente, permitida }: Props & { kind?: string; onIr?: (aba: string, fiscal?: string) => void; onAbrirCliente?: (id: string) => void; permitida?: (aba: string) => boolean }) {
  const [pend, setPend] = useState<{ hoje: Pend[]; amanha: Pend[]; semana?: Pend[] } | null>(null);
  const [erro, setErro] = useState("");
  const [gerando, setGerando] = useState(false);
  useFocusEffect(useCallback(() => { api<{ hoje: Pend[]; amanha: Pend[] }>("/office/pendencias").then(setPend).catch(() => setPend({ hoje: [], amanha: [] })); }, []));
  const abertos = cases.filter((c) => !["encerrado", "arquivado"].includes(c.status)).length;
  const versoes = cases.reduce((t, c) => t + (Number(c.versions) || 0), 0);
  const kpis = [
    { k: "clientes", rot: "Clientes", n: clients.length, icon: "account-group-outline", onPress: onVerClientes },
    { k: "casos", rot: kind === "contabil" ? "Demandas em andamento" : "Casos em andamento", n: abertos, icon: "folder-account-outline", onPress: onVerClientes },
    { k: "analises", rot: "Análises feitas", n: versoes, icon: "check-decagram-outline", onPress: onVerClientes },
    { k: "pendencias", rot: "Pendências hoje", n: pend?.hoje.length ?? 0, icon: "calendar-alert", onPress: onVerAgenda },
  ];
  const recentes = [
    ...cases.map((c) => ({ id: `c-${c.case_id}`, icon: "folder-outline", t: c.title, s: `${c.versions || 0} versão(ões) da análise`, at: c.created_at })),
    ...clients.map((c) => ({ id: `p-${c.client_id}`, icon: "account-plus-outline", t: `Cliente cadastrado · ${c.name}`, s: c.contact || "sem contato", at: c.created_at })),
  ].sort((a, b) => String(b.at || "").localeCompare(String(a.at || ""))).slice(0, 5);
  const primeiro = (nome || "").trim().split(/\s+/)[0];
  const hoje = new Date();
  const meses = Array.from({ length: 6 }, (_, i) => { const d = new Date(hoje.getFullYear(), hoje.getMonth() - 5 + i, 1); return { k: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`, rot: MESES[d.getMonth()] }; });
  const porMes = meses.map((m) => ({ ...m, casos: cases.filter((c) => String(c.created_at || "").startsWith(m.k)).length, clientes: clients.filter((c) => String(c.created_at || "").startsWith(m.k)).length }));
  const maxMes = Math.max(1, ...porMes.map((m) => Math.max(m.casos, m.clientes)));
  const relatorio = async () => {
    setGerando(true); setErro("");
    try {
      const u = `${API_URL}${(await api<{ url: string }>("/office/panorama/relatorio-link", { method: "POST" })).url}`;
      if (Platform.OS === "web") (globalThis as any).open(u, "_blank"); else await Linking.openURL(u);
    } catch { setErro("Não foi possível gerar o relatório agora."); } finally { setGerando(false); }
  };
  const lista = (t: string, xs: Pend[], id: string) => (
    <View style={[{ gap: spacing.xs, minWidth: 260 }, wide && { flex: 1 }]} testID={`office-pend-${id}`}>
      <Text style={s.sub2}>{t} · {xs.length}</Text>
      {xs.length ? xs.map((x) => (
        <Pressable key={x.ag_id} onPress={onVerAgenda} style={s.item} testID={`office-pend-item-${x.ag_id}`} accessibilityRole="button">
          <MaterialCommunityIcons name={(ICONE[x.tipo] || "calendar-blank-outline") as any} size={20} color={x.tipo === "prazo" || x.tipo === "pericia" ? colors.error : colors.brandPrimary} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.iT} numberOfLines={2}>{x.hora} · {x.titulo}</Text>
            {x.cliente && !x.titulo.includes(x.cliente) ? <Text style={s.iS} numberOfLines={1}>{x.cliente}</Text> : null}
          </View>
        </Pressable>
      )) : <Text style={s.iS}>Nada marcado.</Text>}
    </View>
  );

  if (!pend) return <Esqueleto wide={wide} testID="inicio-carregando" />;  // a página inicial aparece inteira, não por partes
  return (
    <View style={{ gap: spacing.md }} testID="office-inicio">
      <View>
        <Text style={s.ola} testID="office-ola">Olá{primeiro ? `, ${primeiro}` : ""}</Text>
        <Text style={s.sub}>{escritorio || "Gestão previdenciária"}</Text>
      </View>
      {onIr && ATALHOS[kind] ? (
        <View style={s.atalhos} testID="office-atalhos">
          {ATALHOS[kind].filter(([, , aba]) => !permitida || permitida(aba)).map(([rot, ic, aba, f]) => (
            <Pressable key={rot} onPress={() => onIr(aba, f)} style={({ pressed }) => [s.atalho, pressed && { opacity: 0.8 }]} testID={`office-atalho-${aba}${f ? `-${f}` : ""}`} accessibilityRole="button">
              <MaterialCommunityIcons name={ic as any} size={22} color={colors.brandPrimary} />
              <Text style={s.atalhoT} numberOfLines={2}>{rot}</Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      <Secao t="Pendências de hoje e amanhã" />
      <View style={s.card} testID="office-pendencias">
        {!pend ? <ActivityIndicator color={colors.brandPrimary} /> : (
          <View style={[{ gap: spacing.md }, wide && { flexDirection: "row" }]}>{lista("Hoje", pend.hoje, "hoje")}{lista("Amanhã", pend.amanha, "amanha")}</View>
        )}
        <Pressable onPress={onVerAgenda} style={s.link} testID="office-pend-agenda" accessibilityRole="button"><Text style={s.linkT}>Abrir o calendário ›</Text></Pressable>
      </View>
      {podeRelatorio && onAbrirCliente && onIr ? <><Secao t="Recebimentos e inadimplência" /><Inadimplencia onAbrirCliente={onAbrirCliente} onVerFinanceiro={() => onIr("Gestão")} /></> : null}
      <Secao t="Prazos dos próximos 7 dias" />
      <View style={s.card} testID="office-semana">
        {!pend ? <ActivityIndicator color={colors.brandPrimary} /> : (pend.semana || []).length ? (pend.semana || []).map((x) => (
          <Pressable key={x.ag_id} onPress={onVerAgenda} style={[s.item, { borderLeftWidth: 5, borderLeftColor: x.urgencia === "alta" ? colors.error : x.urgencia === "media" ? colors.warning : colors.success }]} testID={`office-semana-${x.ag_id}`} accessibilityRole="button">
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={s.iT} numberOfLines={2}>{x.titulo}</Text>
              <Text style={s.iS} numberOfLines={1}>{x.data.split("-").reverse().join("/")} {x.hora} · {x.faltam === 0 ? "hoje" : x.faltam === 1 ? "amanhã" : `em ${x.faltam} dias`}{x.cliente && !x.titulo.includes(x.cliente) ? ` · ${x.cliente}` : ""}</Text>
            </View>
            <Text style={[s.urg, { color: x.urgencia === "alta" ? colors.error : x.urgencia === "media" ? colors.warning : colors.success }]}>{x.urgencia === "alta" ? "Urgente" : x.urgencia === "media" ? "Atenção" : "No prazo"}</Text>
          </Pressable>
        )) : <Text style={s.iS}>{kind === "contabil" ? "Nenhum prazo ou vencimento nos próximos 7 dias." : "Nenhum prazo, perícia ou audiência nos próximos 7 dias."}</Text>}
      </View>
      <Secao t={kind === "contabil" ? "Resumo da contabilidade" : "Resumo do escritório"} />
      <View style={s.kpis}>
        {kpis.map((x) => (
          <Pressable key={x.k} testID={`office-kpi-${x.k}`} onPress={x.onPress} style={({ pressed }) => [s.kpi, pressed && { opacity: 0.8 }]} accessibilityRole="button" accessibilityLabel={`${x.rot}: ${x.n}`}>
            <MaterialCommunityIcons name={x.icon as any} size={20} color={colors.brandPrimary} />
            <Text style={s.kRot} numberOfLines={2}>{x.rot}</Text>
            <Text style={s.kN}>{x.n}</Text>
          </Pressable>
        ))}
      </View>
      <View style={s.card} testID="office-grafico">
        <Text style={s.sub2}>Últimos 6 meses: novos clientes e {kind === "contabil" ? "demandas" : "casos"}</Text>
        <View style={s.graf}>
          {porMes.map((m) => (
            <View key={m.k} style={s.gCol} testID={`office-grafico-${m.k}`} accessibilityLabel={`${m.rot}: ${m.clientes} clientes, ${m.casos} casos`}>
              <View style={s.gBarras}>
                <View style={[s.gBar, { height: `${(m.clientes / maxMes) * 100}%`, backgroundColor: colors.warning }]} />
                <View style={[s.gBar, { height: `${(m.casos / maxMes) * 100}%`, backgroundColor: colors.brandPrimary }]} />
              </View>
              <Text style={s.iS}>{m.rot}</Text>
            </View>
          ))}
        </View>
        <View style={{ flexDirection: "row", gap: spacing.md }}>
          <Text style={s.iS}><Text style={{ color: colors.warning }}>■</Text> Clientes</Text>
          <Text style={s.iS}><Text style={{ color: colors.brandPrimary }}>■</Text> {kind === "contabil" ? "Demandas" : "Casos"}</Text>
        </View>
      </View>
      {podeRelatorio ? (
        <Pressable onPress={relatorio} disabled={gerando} style={s.relat} testID="office-panorama-relatorio" accessibilityRole="button">
          {gerando ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.relatT}>📄 Relatório do panorama geral (PDF)</Text>}
        </Pressable>
      ) : null}
      {erro ? <Text style={[s.iS, { color: colors.error }]}>{erro}</Text> : null}
      <Secao t="Atualizações recentes" />
      <View style={{ gap: spacing.xs }} testID="office-clients">
        {recentes.length ? recentes.map((r) => (
          <Pressable key={r.id} testID={`office-recente-${r.id}`} onPress={onVerClientes} style={({ pressed }) => [s.item, pressed && { opacity: 0.85 }]} accessibilityRole="button">
            <MaterialCommunityIcons name={r.icon as any} size={20} color={colors.brandPrimary} />
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={s.iT} numberOfLines={2}>{r.t}</Text>
              <Text style={s.iS} numberOfLines={1}>{r.s}{r.at ? ` · ${quando(r.at)}` : ""}</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={20} color={colors.muted} />
          </Pressable>
        )) : <Text style={s.iS}>Nada por aqui ainda. Cadastre um cliente em Clientes para começar.</Text>}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  ola: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted, marginTop: 2 },
  secao: { marginTop: spacing.sm, paddingBottom: 4, borderBottomWidth: 2, borderBottomColor: colors.brandPrimary, fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase", letterSpacing: 0.5 },
  sub2: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  kpis: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  atalhos: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  atalho: { flexGrow: 1, flexBasis: 120, minHeight: 64, alignItems: "center", justifyContent: "center", gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  atalhoT: { fontSize: 13, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  graf: { flexDirection: "row", alignItems: "flex-end", gap: spacing.sm, height: 120 },
  gCol: { flex: 1, alignItems: "center", gap: 4, height: "100%" },
  gBarras: { flex: 1, width: "100%", flexDirection: "row", alignItems: "flex-end", justifyContent: "center", gap: 3 },
  gBar: { width: 12, minHeight: 2, borderTopLeftRadius: 3, borderTopRightRadius: 3 },
  kpi: { flexGrow: 1, flexBasis: 140, minWidth: 0, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 2 },
  kRot: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600" },
  kN: { fontSize: 22, fontWeight: "800", color: colors.brandPrimary },
  relat: { minHeight: 44, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignSelf: "flex-start" },
  relatT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  iT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  iS: { fontSize: 13, color: colors.muted, marginTop: 1 },
  urg: { fontSize: 12, fontWeight: "800" },
  link: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  linkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
