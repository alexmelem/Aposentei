import { useCallback, useState } from "react";
import { FlatList, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect } from "expo-router";
import * as Clipboard from "expo-clipboard";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const STEPS = [
  "Entre em developers.facebook.com com o Facebook do escritório e toque em 'Meus apps' → 'Criar app'.",
  "Escolha os casos de uso 'Login do Facebook' e 'Capturar e gerenciar leads de anúncios'.",
  "Em Login do Facebook → Configurações, cole o endereço de retorno abaixo.",
  "Em Webhooks → Página, cole o endereço do webhook e o código de verificação abaixo e assine o campo 'leadgen'.",
  "Gere um token de acesso da Página do escritório (com leads_retrieval e pages_manage_metadata).",
  "Envie para nós: ID do app, chave secreta do app e token da Página. Nós ativamos tudo.",
];

export default function AdminLeads() {
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<any>(null);
  const [m, setM] = useState<any>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const load = useCallback(() => {
    api("/admin/leads").then(setD).catch(() => {});
    api("/admin/marketing").then(setM).catch(() => {});
  }, []);
  useFocusEffect(load);
  const copy = async (k: string, v: string) => { await Clipboard.setStringAsync(v); setCopied(k); };
  const setStatus = async (id: string, s: string) => { try { await api(`/admin/leads/${id}`, { method: "PUT", body: JSON.stringify({ status: s }) }); load(); } catch {} };

  const header = (
    <View style={{ gap: spacing.md }}>
      <View style={styles.card} testID="marketing-links">
        <Text style={styles.h}>Links de divulgação</Text>
        <Text style={styles.muted}>Use um link para cada rede. O painel mostra de onde veio cada cliente.</Text>
        {(m?.links || []).map((l: any) => (
          <Pressable key={l.source} testID={`marketing-link-${l.source}`} style={styles.copy} onPress={() => copy(l.source, l.url)}>
            <View style={{ flex: 1 }}>
              <Text style={styles.line}>{l.label} · {d?.clients_by_source?.[l.source] || 0} cliente(s)</Text>
              <Text style={styles.small} selectable>{l.url}</Text>
            </View>
            <MaterialCommunityIcons name={copied === l.source ? "check" : "content-copy"} size={22} color={colors.brandPrimary} />
          </Pressable>
        ))}
        <Text style={styles.muted}>Sem link (direto): {d?.clients_by_source?.direto || 0} · Facebook login: {d?.clients_by_source?.facebook || 0}</Text>
      </View>

      <View style={styles.card} testID="meta-setup">
        <Text style={styles.h}>Facebook e Instagram</Text>
        <Status ok={m?.facebook_login} text={m?.facebook_login ? "Login com Facebook ativo" : "Login com Facebook aguardando as chaves"} />
        <Status ok={m?.lead_ads} text={m?.lead_ads ? "Recebendo contatos dos anúncios" : "Anúncios aguardando o token da Página"} />
        {STEPS.map((s, i) => <Text key={i} style={styles.line}>{i + 1}. {s}</Text>)}
        {m ? [["Endereço de retorno", m.oauth_redirect], ["Endereço do webhook", m.webhook_url], ["Código de verificação", m.verify_token]].map(([k, v]) => (
          <Pressable key={k} testID={`meta-copy-${k}`} style={styles.copy} onPress={() => copy(k, v)}>
            <View style={{ flex: 1 }}><Text style={styles.label}>{k}</Text><Text style={styles.small} selectable>{v}</Text></View>
            <MaterialCommunityIcons name={copied === k ? "check" : "content-copy"} size={22} color={colors.brandPrimary} />
          </Pressable>
        )) : null}
        <Pressable testID="meta-open-dev" onPress={() => Linking.openURL("https://developers.facebook.com/apps")} style={styles.linkBtn}><Text style={styles.link}>Abrir Meta for Developers</Text></Pressable>
      </View>
      <Text style={styles.h}>Contatos dos anúncios ({d?.leads?.length || 0})</Text>
    </View>
  );

  return (
    <View style={styles.root}>
      <ScreenHeader title="Captação de clientes" />
      <FlatList
        data={d?.leads || []}
        keyExtractor={(x) => x.lead_id}
        ListHeaderComponent={header}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }}
        ListEmptyComponent={<Text style={styles.muted} testID="leads-empty">Nenhum contato de anúncio ainda.</Text>}
        renderItem={({ item }) => (
          <View style={styles.card} testID={`lead-${item.lead_id}`}>
            <Text style={styles.line}>{item.name || "Sem nome"} · {item.source === "instagram_anuncio" ? "Instagram" : "Facebook"}</Text>
            <Text style={styles.muted}>{item.phone || "-"} · {item.email || "-"} · {new Date(item.created_at).toLocaleDateString("pt-BR")}{item.ad_name ? ` · ${item.ad_name}` : ""}</Text>
            {item.phone ? <Pressable testID={`lead-whatsapp-${item.lead_id}`} style={styles.linkBtn} onPress={() => Linking.openURL(`https://wa.me/55${item.phone.replace(/^55/, "")}`)}><Text style={styles.link}>Chamar no WhatsApp</Text></Pressable> : null}
            <View style={styles.chips}>
              {Object.entries(d?.statuses || {}).map(([k, v]: any) => (
                <Pressable key={k} testID={`lead-status-${item.lead_id}-${k}`} onPress={() => setStatus(item.lead_id, k)} style={[styles.chip, item.status === k && styles.chipOn]}>
                  <Text style={[styles.chipText, item.status === k && { color: colors.onBrandPrimary }]}>{v}</Text>
                </Pressable>
              ))}
            </View>
          </View>
        )}
      />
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
  root: { flex: 1, backgroundColor: colors.surface },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  line: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24, flexShrink: 1 },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: 13, color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  copy: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, minHeight: 48 },
  status: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { minHeight: 44, maxWidth: "100%", paddingHorizontal: 12, justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  linkBtn: { minHeight: 44, justifyContent: "center" },
  link: { color: colors.brandSecondary, fontSize: fontSize.base, fontWeight: "700", textDecorationLine: "underline" },
});
