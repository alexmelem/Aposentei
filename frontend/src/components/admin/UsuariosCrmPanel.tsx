import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const FILTROS: [string, string][] = [["todos", "Todos"], ["assinantes", "Assinantes"], ["loja", "Pela loja"], ["bloqueados", "Bloqueados"]];

/** Equipe: usuários com plano, origem do pagamento, créditos (ajuste) e bloqueio/reativação da conta. */
export function UsuariosCrmPanel({ bottom }: { bottom: number }) {
  const [filtro, setFiltro] = useState("todos");
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<any[] | null>(null);
  const [aberto, setAberto] = useState<string | null>(null);
  const [det, setDet] = useState<any>(null);
  const [cred, setCred] = useState({ delta: "", motivo: "" });
  const [motivoB, setMotivoB] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(async () => {
    try { setRows(await api<any[]>(`/admin/crm/usuarios?filtro=${filtro}&q=${encodeURIComponent(q.trim())}`)); } catch { setRows([]); }
  }, [filtro, q]);
  useEffect(() => { const t = setTimeout(load, 300); return () => clearTimeout(t); }, [load]);
  const abrir = async (uid: string) => {
    if (aberto === uid) { setAberto(null); return; }
    setAberto(uid); setDet(null); setMsg(null); setCred({ delta: "", motivo: "" }); setMotivoB("");
    api<any>(`/admin/crm/usuarios/${uid}`).then(setDet).catch(() => setDet({}));
  };
  const acao = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg({ ok: true, t: ok }); setDet(await api<any>(`/admin/crm/usuarios/${aberto}`)); load(); }
    catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };

  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl }} keyboardShouldPersistTaps="handled"
      refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={colors.brandPrimary} />} testID="admin-usuarios-crm">
      <View style={s.search}>
        <MaterialCommunityIcons name="magnify" size={22} color={colors.muted} />
        <TextInput testID="admin-usuarios-busca" value={q} onChangeText={setQ} placeholder="Nome, e-mail ou CPF" placeholderTextColor={colors.muted} style={s.searchIn} autoCapitalize="none" />
      </View>
      <View style={s.chips}>
        {FILTROS.map(([k, t]) => (
          <Pressable key={k} testID={`admin-usuarios-filtro-${k}`} onPress={() => setFiltro(k)} style={[s.chip, filtro === k && s.chipOn]}>
            <Text style={[s.chipT, filtro === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      {!rows ? <ActivityIndicator color={colors.brandPrimary} /> : !rows.length ? <Text style={s.p}>Nenhum usuário encontrado.</Text> : rows.map((u) => (
        <View key={u.user_id} style={[s.card, u.bloqueado && { borderColor: colors.error }]} testID={`admin-usuario-${u.user_id}`}>
          <Pressable onPress={() => abrir(u.user_id)} style={s.row} testID={`admin-usuario-abrir-${u.user_id}`} accessibilityRole="button">
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={s.t} numberOfLines={1}>{u.name || "Sem nome"}</Text>
              <Text style={s.small} numberOfLines={1}>{u.email || "sem e-mail"}</Text>
              <View style={s.chips}>
                <View style={[s.tag, u.plano && { backgroundColor: colors.brandTertiary }]}><Text style={s.tagT}>{u.plano ? `${u.plano.nome} · ${u.plano.origem}` : "Sem plano"}</Text></View>
                <View style={s.tag}><Text style={s.tagT}>{u.ai_credits} crédito(s)</Text></View>
                {u.espacos ? <View style={s.tag}><Text style={s.tagT}>{u.espacos} espaço(s)</Text></View> : null}
                {u.bloqueado ? <View style={[s.tag, { backgroundColor: "#FDECEA" }]}><Text style={[s.tagT, { color: colors.error }]}>Bloqueado</Text></View> : null}
              </View>
            </View>
            <MaterialCommunityIcons name={aberto === u.user_id ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
          </Pressable>
          {aberto === u.user_id ? (!det ? <ActivityIndicator color={colors.brandPrimary} /> : <View style={{ gap: spacing.sm }}>
            {det.plano ? <Text style={s.small}>Plano válido até {new Date(det.plano.pago_ate).toLocaleDateString("pt-BR")}</Text> : null}
            {det.espacos?.length ? <Text style={s.small}>Espaços: {det.espacos.map((e: any) => `${e.nome} (${e.papel})`).join(", ")}</Text> : null}
            {det.pedidos?.length ? <Text style={s.small}>{det.pedidos.length} pedido(s) de suporte · último: {det.pedidos[0].assunto_nome}</Text> : null}
            <Text style={s.h}>Ajustar créditos</Text>
            <View style={s.row}>
              <TextInput testID="admin-usuario-cred-delta" style={[s.input, { width: 110 }]} value={cred.delta} onChangeText={(v) => setCred({ ...cred, delta: v.replace(/[^\d-]/g, "") })} keyboardType="numbers-and-punctuation" placeholder="+5 ou -2" placeholderTextColor={colors.muted} />
              <TextInput testID="admin-usuario-cred-motivo" style={[s.input, { flex: 1, minWidth: 0 }]} value={cred.motivo} onChangeText={(v) => setCred({ ...cred, motivo: v })} placeholder="Motivo" placeholderTextColor={colors.muted} />
            </View>
            <PrimaryButton testID="admin-usuario-cred-salvar" title="Aplicar ajuste" variant="outline" loading={busy} disabled={!Number(cred.delta) || cred.motivo.trim().length < 3}
              onPress={() => acao(() => api(`/admin/crm/usuarios/${u.user_id}/creditos`, { method: "POST", body: JSON.stringify({ delta: Number(cred.delta), motivo: cred.motivo }) }).then(() => setCred({ delta: "", motivo: "" })), "Créditos ajustados.")} />
            {det.movimentos?.length ? <View style={{ gap: 4 }}>
              <Text style={s.h}>Últimos movimentos</Text>
              {det.movimentos.slice(0, 6).map((m: any, i: number) => (
                <Text key={i} style={s.small}>{new Date(m.created_at).toLocaleDateString("pt-BR")} · {m.kind === "AJUSTE_EQUIPE" ? `Ajuste da equipe (${m.motivo})` : m.kind} · {m.qty > 0 ? `+${m.qty}` : m.qty}</Text>
              ))}
            </View> : null}
            <Text style={s.h}>{det.bloqueado ? "Conta bloqueada" : "Bloquear conta"}</Text>
            {det.bloqueado && det.bloqueado_motivo ? <Text style={s.small}>Motivo: {det.bloqueado_motivo}</Text> : null}
            {!det.bloqueado ? <TextInput testID="admin-usuario-bloq-motivo" style={s.input} value={motivoB} onChangeText={setMotivoB} placeholder="Motivo do bloqueio" placeholderTextColor={colors.muted} /> : null}
            <PrimaryButton testID="admin-usuario-bloquear" title={det.bloqueado ? "Reativar conta" : "Bloquear acesso"} variant={det.bloqueado ? "primary" : "danger"} loading={busy}
              disabled={!det.bloqueado && motivoB.trim().length < 3}
              onPress={() => acao(() => api(`/admin/crm/usuarios/${u.user_id}/bloqueio`, { method: "POST", body: JSON.stringify({ bloquear: !det.bloqueado, motivo: motivoB }) }),
                det.bloqueado ? "Conta reativada." : "Conta bloqueada.")} />
            {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="admin-usuario-msg">{msg.t}</Text> : null}
          </View>) : null}
        </View>
      ))}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  search: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  searchIn: { flex: 1, minHeight: 44, fontSize: fontSize.sm, color: colors.onSurface },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 999, borderWidth: 1, borderColor: colors.border },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  tag: { paddingHorizontal: spacing.xs, paddingVertical: 4, borderRadius: 6, backgroundColor: colors.surfaceTertiary },
  tagT: { fontSize: 14, fontWeight: "700", color: colors.onSurfaceTertiary },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.base, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.sm, color: colors.onSurface },
});
