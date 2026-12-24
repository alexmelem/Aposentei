import { useCallback, useState } from "react";
import { FeriadosPanel } from "@/src/components/admin/FeriadosPanel";
import { PortariaPanel } from "@/src/components/admin/PortariaPanel";
import { AvisoLeiPanel } from "@/src/components/admin/AvisoLeiPanel";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const SERIE: Record<string, string> = {
  salario_minimo: "Salário mínimo", teto_contribuicao: "Teto de contribuição", maior_teto_beneficio: "Maior teto de benefício",
  reajuste: "Reajuste anual dos benefícios", juros_mora: "Juros de mora (SELIC mensal)", indice_correcao: "Índice de correção",
};

/** Se algo falhar ao desenhar a tela, mostra o erro aqui (em vez de fechar a tela e voltar ao início). */
export function ErrorBoundary({ error, retry }: { error: Error; retry: () => Promise<void> }) {
  return (
    <View style={[styles.root, { padding: spacing.lg, gap: spacing.md }]} testID="normas-erro">
      <ScreenHeader title="Base normativa" />
      <Text style={styles.h}>Não foi possível abrir esta tela</Text>
      <Text style={styles.small} selectable>{String(error?.message || error)}</Text>
      <Pressable onPress={retry} style={styles.btn} testID="normas-erro-tentar"><Text style={styles.btnText}>Tentar de novo</Text></Pressable>
    </View>
  );
}

/** Base normativa: carga oficial em quarentena, aprovação pela equipe e o que já vale. */
export default function NormasAdmin() {
  const insets = useSafeAreaInsets();
  const [q, setQ] = useState<any[] | null>(null);
  const [v, setV] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [confirmAll, setConfirmAll] = useState(false);

  const load = useCallback(async () => {
    try {
      const [a, b] = await Promise.all([api<any[]>("/admin/normas/quarentena"), api<any>("/admin/normas/vigentes")]);
      setQ(a); setV(b);
    } catch { setMsg({ ok: false, t: "Não foi possível carregar. Puxe para atualizar." }); setQ([]); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const approve = async (key: string, ids: string[]) => {
    setBusy(key); setMsg(null);
    try {
      const r = await api<any>("/admin/normas/aprovar-lote", { method: "POST", body: JSON.stringify({ item_ids: ids }) });
      setMsg({ ok: true, t: `${r.aprovados} item(ns) aprovados. Base agora na versão ${r.versao}.` }); await load();
    } catch { setMsg({ ok: false, t: "Não foi possível aprovar. Tente de novo." }); }
    finally { setBusy(null); }
  };

  const grupos: Record<string, any[]> = {};
  (q || []).forEach((i) => { (grupos[i.serie] = grupos[i.serie] || []).push(i); });
  const vig: Record<string, number> = {};
  (v?.itens || []).forEach((i: any) => { vig[i.serie] = (vig[i.serie] || 0) + 1; });

  return (
    <View style={styles.root}>
      <ScreenHeader title="Base normativa" />
      {!q ? <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View> : (
        <ScrollView testID="normas-screen" contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}>
          <Text style={styles.small}>Cada valor vem da publicação oficial citada. Nada vale nos cálculos enquanto estiver em quarentena.</Text>
          <AvisoLeiPanel />
          <PortariaPanel />
          {msg ? <Text testID="normas-msg" style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
          <Text style={styles.h}>Em quarentena ({q.length})</Text>
          {!q.length ? <Text style={styles.small}>Nada aguardando aprovação.</Text> : (
            <Pressable testID="normas-approve-all" disabled={!!busy} onPress={() => (confirmAll ? approve("all", q.map((i) => i.item_id)).then(() => setConfirmAll(false)) : setConfirmAll(true))}
              style={[styles.btn, busy && { opacity: 0.5 }]}>
              {busy === "all" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={styles.btnText}>{confirmAll ? `Confirmar: aprovar os ${q.length} itens` : "Aprovar tudo"}</Text>}
            </Pressable>
          )}
          {Object.entries(grupos).map(([serie, itens]) => (
            <View key={serie} style={styles.card} testID={`normas-serie-${serie}`}>
              <Text style={styles.t}>{SERIE[serie] || serie} · {itens.length} item(ns)</Text>
              {itens.slice(0, 4).map((i) => (
                <Text key={i.item_id} style={styles.small}>{i.inicio}{i.fim && i.fim !== i.inicio ? ` a ${i.fim}` : i.fim ? "" : " em diante"}: {i.valor} — {i.norma}</Text>
              ))}
              {itens.length > 4 ? <Text style={styles.small}>… e mais {itens.length - 4} (fonte: {itens[4].norma})</Text> : null}
              <Pressable testID={`normas-approve-${serie}`} disabled={!!busy} onPress={() => approve(serie, itens.map((i) => i.item_id))} style={[styles.outline, busy && { opacity: 0.5 }]}>
                {busy === serie ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={styles.outlineText}>Aprovar esta série</Text>}
              </Pressable>
            </View>
          ))}
          <Text style={styles.h}>Valendo nos cálculos</Text>
          <View style={styles.card} testID="normas-vigentes">
            {Object.keys(vig).length ? Object.entries(vig).map(([s, n]) => <Text key={s} style={styles.small}>{SERIE[s] || s}: {n} faixa(s)</Text>) : <Text style={styles.small}>Nenhuma série aprovada ainda.</Text>}
            <Text style={styles.small}>Prazos carregados: {(v?.prazos || []).map((p: any) => `${p.especie.replace(/_/g, " ")} (${p.dias} dias)`).join(", ") || "nenhum"}</Text>
            <Text style={styles.small}>Calendário carregado: {(v?.calendario_anos || []).join(", ") || "nenhum ano"}.</Text>
          </View>
          <FeriadosPanel />
        </ScrollView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnText: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.xs },
  outlineText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
