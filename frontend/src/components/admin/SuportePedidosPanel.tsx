import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const FILTROS: [string, string][] = [["aberto", "Em aberto"], ["em_atendimento", "Em atendimento"], ["respondido", "Respondidos"], ["concluido", "Concluídos"], ["", "Todos"]];
const STATUS: Record<string, string> = { aberto: "Em aberto", em_atendimento: "Em atendimento", respondido: "Respondido", concluido: "Concluído" };

/** Equipe: pedidos de suporte enviados pela tela de apoio, com resposta e conclusão. */
export function SuportePedidosPanel({ bottom }: { bottom: number }) {
  const [filtro, setFiltro] = useState("aberto");
  const [rows, setRows] = useState<any[] | null>(null);
  const [resp, setResp] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setRows(await api<any[]>(`/admin/suporte/pedidos${filtro ? `?status=${filtro}` : ""}`)); } catch { setRows([]); }
  }, [filtro]);
  useEffect(() => { setRows(null); load(); }, [load]);
  const acao = async (id: string, concluir: boolean) => {
    setBusy(id); setErr(null);
    try { await api(`/admin/suporte/pedidos/${id}`, { method: "POST", body: JSON.stringify({ resposta: resp[id] || "", concluir }) }); setResp({ ...resp, [id]: "" }); load(); }
    catch { setErr("Não foi possível salvar a resposta."); } finally { setBusy(null); }
  };
  const etapa = async (id: string, status: string) => {
    setBusy(id); setErr(null);
    try { await api(`/admin/suporte/pedidos/${id}/etapa`, { method: "POST", body: JSON.stringify({ status }) }); load(); }
    catch { setErr("Não foi possível mudar a etapa."); } finally { setBusy(null); }
  };
  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl }} keyboardShouldPersistTaps="handled"
      refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={colors.brandPrimary} />} testID="admin-suporte-pedidos">
      <View style={s.chips}>
        {FILTROS.map(([k, t]) => (
          <Pressable key={k || "todos"} testID={`admin-suporte-filtro-${k || "todos"}`} onPress={() => setFiltro(k)} style={[s.chip, filtro === k && s.chipOn]}>
            <Text style={[s.chipT, filtro === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      {err ? <Text style={[s.p, { color: colors.error }]}>{err}</Text> : null}
      {!rows ? <ActivityIndicator color={colors.brandPrimary} /> : !rows.length ? <Text style={s.p}>Nenhum pedido aqui.</Text> : rows.map((p) => (
        <View key={p.pedido_id} style={s.card} testID={`admin-suporte-${p.pedido_id}`}>
          <Text style={s.t}>{p.nome || p.email || "Usuário"} · {p.assunto_nome}</Text>
          <Text style={s.small}>{STATUS[p.status]}{p.responsavel_nome && p.status !== "aberto" ? ` com ${p.responsavel_nome}` : ""} · {new Date(p.criado_em).toLocaleString("pt-BR")}{p.email ? ` · ${p.email}` : ""}</Text>
          {p.status === "aberto" ? <PrimaryButton testID={`admin-suporte-assumir-${p.pedido_id}`} title="Assumir atendimento" variant="outline" loading={busy === p.pedido_id} onPress={() => etapa(p.pedido_id, "em_atendimento")} /> : null}
          {p.status === "concluido" ? <PrimaryButton testID={`admin-suporte-reabrir-${p.pedido_id}`} title="Reabrir" variant="outline" loading={busy === p.pedido_id} onPress={() => etapa(p.pedido_id, "em_atendimento")} /> : null}
          <Text style={s.p}>{p.mensagem}</Text>
          {(p.respostas || []).map((r: any, i: number) => <Text key={i} style={s.resp}>Equipe ({r.por}): {r.texto}</Text>)}
          {p.status !== "concluido" ? <>
            <TextInput testID={`admin-suporte-resp-${p.pedido_id}`} style={s.input} multiline maxLength={3000} value={resp[p.pedido_id] || ""} onChangeText={(t) => setResp({ ...resp, [p.pedido_id]: t })}
              placeholder="Responder ao usuário" placeholderTextColor={colors.muted} />
            <View style={s.row}>
              <View style={{ flex: 1 }}><PrimaryButton testID={`admin-suporte-enviar-${p.pedido_id}`} title="Responder" loading={busy === p.pedido_id} disabled={!(resp[p.pedido_id] || "").trim()} onPress={() => acao(p.pedido_id, false)} /></View>
              <View style={{ flex: 1 }}><PrimaryButton testID={`admin-suporte-concluir-${p.pedido_id}`} title="Concluir" variant="outline" onPress={() => acao(p.pedido_id, true)} /></View>
            </View>
          </> : null}
        </View>
      ))}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 999, borderWidth: 1, borderColor: colors.border },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  card: { gap: 6, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  p: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  resp: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  input: { minHeight: 80, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary, textAlignVertical: "top" },
  row: { flexDirection: "row", gap: spacing.sm },
});
