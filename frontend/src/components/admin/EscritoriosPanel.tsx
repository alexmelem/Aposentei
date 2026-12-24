import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const PAPEL: Record<string, string> = { proprietario: "Dono", membro: "Membro", apoio: "Apoio", financeiro: "Financeiro", admin: "Administrador" };
const dt = (v?: string | null) => (v ? new Date(v).toLocaleDateString("pt-BR") : "—");
const ERR = (e: any, p: string) => { const m = String(e?.message || ""); const f = m.match(/"texto":\s*"([^"]+)"/); return f ? f[1] : p; };

function Ficha({ oid, voltar }: { oid: string; voltar: () => void }) {
  const [d, setD] = useState<any>(null);
  const [qtd, setQtd] = useState("");
  const [motivo, setMotivo] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState("");
  const [conf, setConf] = useState(false);
  const [motSusp, setMotSusp] = useState("");
  useEffect(() => { api<any>(`/admin/escritorios/${oid}`).then(setD).catch(() => setD({ erro: true })); }, [oid]);
  const acao = async (k: string, path: string, body: any, ok: string) => {
    setBusy(k); setMsg(null);
    try { setD(await api<any>(path, { method: "POST", body: JSON.stringify(body) })); setMsg({ ok: true, t: ok }); }
    catch (e) { setMsg({ ok: false, t: ERR(e, "Não foi possível concluir agora.") }); } finally { setBusy(""); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} style={{ marginTop: spacing.xl }} />;
  if (d.erro) return <Text style={s.p}>Não foi possível abrir a ficha.</Text>;
  const sb = d.assinatura;
  return (
    <View style={{ gap: spacing.md }} testID="admin-ficha">
      <Pressable onPress={voltar} testID="admin-ficha-voltar" style={s.voltar}><MaterialCommunityIcons name="arrow-left" size={20} color={colors.brandPrimary} /><Text style={s.voltarT}>Espaços</Text></Pressable>
      <View style={s.card}>
        <View style={s.lin}><Text style={[s.h, { flex: 1 }]}>{d.nome}</Text><Text style={[s.selo, { color: d.ativo ? colors.success : colors.error, borderColor: d.ativo ? colors.success : colors.error }]}>{d.ativo ? "Ativo" : "Suspenso"}</Text></View>
        <Text style={s.p}>{d.perfil} · desde {dt(d.criado_em)} · WhatsApp {d.whatsapp ? "conectado" : "não conectado"}</Text>
      </View>
      <View style={s.grid}>
        <View style={s.box}><Text style={s.rot}>Plano</Text><Text style={s.v}>{sb?.plano || "Sem plano"}</Text><Text style={s.p}>{sb ? `${sb.status || ""} · pago até ${dt(sb.pago_ate)}${sb.marca_propria ? " · White Label" : ""}` : "—"}</Text></View>
        <View style={s.box}><Text style={s.rot}>Créditos</Text><Text style={s.v} testID="admin-ficha-saldo">{d.creditos.saldo}</Text><Text style={s.p}>{d.creditos.vence_em_7_dias ? `${d.creditos.vence_em_7_dias} vencem em 7 dias` : "nenhum vence nesta semana"}</Text></View>
        <View style={s.box}><Text style={s.rot}>Conta Digital</Text><Text style={s.v}>{d.conta_digital ? d.conta_digital.status : "Não aberta"}</Text></View>
      </View>
      <View style={s.card}>
        <Text style={s.t}>Uso nos últimos 30 dias</Text>
        {!d.uso_30_dias.length ? <Text style={s.p}>Nenhum crédito usado.</Text> : d.uso_30_dias.map((u: any) => (
          <View key={u.servico} style={s.row}><Text style={[s.p, { flex: 1 }]}>{u.servico}</Text><Text style={s.t}>{u.creditos} créd. · {u.vezes}x</Text></View>
        ))}
      </View>
      <View style={s.card}>
        <Text style={s.t}>Equipe ({d.equipe.length})</Text>
        {d.equipe.map((m: any) => <View key={m.user_id} style={s.row}><Text style={[s.p, { flex: 1 }]}>{m.nome || m.email} · {m.email}</Text><Text style={s.t}>{PAPEL[m.role] || m.role}{m.status !== "ativo" ? ` (${m.status})` : ""}</Text></View>)}
      </View>
      <View style={s.card}>
        <Text style={s.t}>Pagamentos recentes</Text>
        {!d.pagamentos.length ? <Text style={s.p}>Nenhum pagamento.</Text> : d.pagamentos.map((p: any) => (
          <View key={p.order_id} style={s.row}><Text style={[s.p, { flex: 1 }]}>{dt(p.paid_at || p.created_at)}</Text><Text style={s.t}>{brl(p.total)} · {p.status === "pago" ? "pago" : "aguardando"}</Text></View>
        ))}
      </View>
      <View style={s.card} testID="admin-ficha-acoes">
        <Text style={s.t}>Dar créditos de cortesia (valem 12 meses)</Text>
        <View style={s.lin}>
          <TextInput testID="admin-ficha-qtd" value={qtd} onChangeText={(v) => setQtd(v.replace(/\D/g, ""))} keyboardType="number-pad" placeholder="Qtd." placeholderTextColor={colors.muted} style={[s.in, { width: 90 }]} />
          <TextInput testID="admin-ficha-motivo" value={motivo} onChangeText={setMotivo} placeholder="Motivo (fica registrado)" placeholderTextColor={colors.muted} style={[s.in, { flex: 1 }]} />
        </View>
        <Pressable testID="admin-ficha-dar" disabled={!!busy || !Number(qtd) || motivo.trim().length < 3} onPress={() => acao("cred", `/admin/escritorios/${oid}/creditos`, { quantidade: Number(qtd), motivo }, `${qtd} crédito(s) concedido(s).`)}
          style={[s.btn, (!Number(qtd) || motivo.trim().length < 3) && { opacity: 0.5 }]}><Text style={s.btnT}>{busy === "cred" ? "Concedendo…" : "Dar créditos"}</Text></Pressable>
        {!d.ativo && d.suspenso_motivo ? <Text style={s.p}>Motivo da suspensão: {d.suspenso_motivo}</Text> : null}
        {d.ativo && conf ? (
          <View style={{ gap: 6 }} testID="admin-ficha-conf">
            <Text style={[s.t, { color: colors.error }]}>Suspender {d.nome}? Ninguém da equipe do espaço consegue entrar até reativar.</Text>
            <TextInput testID="admin-ficha-motivo-susp" value={motSusp} onChangeText={setMotSusp} placeholder="Motivo da suspensão" placeholderTextColor={colors.muted} style={s.in} />
            <View style={s.lin}>
              <Pressable testID="admin-ficha-suspender-confirmar" disabled={!!busy || motSusp.trim().length < 3} onPress={async () => { await acao("ativo", `/admin/escritorios/${oid}/ativo`, { ativo: false, motivo: motSusp }, "Espaço suspenso."); setConf(false); }}
                style={[s.btn, { flex: 1, backgroundColor: colors.error }, motSusp.trim().length < 3 && { opacity: 0.5 }]}><Text style={s.btnT}>{busy === "ativo" ? "Salvando…" : "Confirmar suspensão"}</Text></Pressable>
              <Pressable testID="admin-ficha-suspender-cancelar" onPress={() => setConf(false)} style={[s.btn, { flex: 1, backgroundColor: colors.surfaceTertiary }]}><Text style={[s.btnT, { color: colors.onSurface }]}>Cancelar</Text></Pressable>
            </View>
          </View>
        ) : (
          <Pressable testID="admin-ficha-suspender" disabled={!!busy} onPress={() => (d.ativo ? setConf(true) : acao("ativo", `/admin/escritorios/${oid}/ativo`, { ativo: true }, "Espaço reativado."))}
            style={[s.btn, { backgroundColor: d.ativo ? colors.error : colors.success }]}><Text style={s.btnT}>{busy === "ativo" ? "Salvando…" : d.ativo ? "Suspender o espaço" : "Reativar o espaço"}</Text></Pressable>
        )}
        {msg ? <Text style={{ color: msg.ok ? colors.success : colors.error, fontWeight: "700" }} testID="admin-ficha-msg">{msg.t}</Text> : null}
      </View>
    </View>
  );
}

/** Lista de espaços (escritórios, contabilidades e empresas) com busca e a ficha completa de cada um. */
export function EscritoriosPanel({ bottom }: { bottom: number }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<any[] | null>(null);
  const [aberto, setAberto] = useState<string | null>(null);
  const load = useCallback(async (t: string) => { try { setRows(await api<any[]>(`/admin/escritorios?q=${encodeURIComponent(t.trim())}`)); } catch { setRows([]); } }, []);
  useEffect(() => { const h = setTimeout(() => load(q), 300); return () => clearTimeout(h); }, [q, load]);
  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl, width: "100%", maxWidth: "100%", alignSelf: "center" }} keyboardShouldPersistTaps="handled" testID="admin-escritorios">
      {aberto ? <Ficha oid={aberto} voltar={() => { setAberto(null); load(q); }} /> : (<>
        <TextInput testID="admin-esc-busca" value={q} onChangeText={setQ} placeholder="Buscar pelo nome do espaço ou e-mail da equipe" placeholderTextColor={colors.muted} style={s.in} />
        {rows === null ? <ActivityIndicator color={colors.brandPrimary} /> : !rows.length ? <Text style={s.p}>Nenhum espaço encontrado.</Text> : rows.map((r) => (
          <Pressable key={r.office_id} testID={`admin-esc-${r.office_id}`} onPress={() => setAberto(r.office_id)} style={s.card}>
            <View style={s.lin}><Text style={[s.t, { flex: 1 }]}>{r.nome}</Text>{!r.ativo ? <Text style={[s.selo, { color: colors.error, borderColor: colors.error }]}>Suspenso</Text> : null}</View>
            <Text style={s.p}>{r.perfil} · {r.plano ? `plano ${r.plano}${r.pago_ate ? ` até ${dt(r.pago_ate)}` : ""}` : "sem plano"} · desde {dt(r.criado_em)}</Text>
          </Pressable>
        ))}
      </>)}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  card: { gap: 6, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  box: { flexGrow: 1, flexBasis: 200, gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  rot: { fontSize: 13, fontWeight: "700", color: colors.muted },
  v: { fontSize: 20, fontWeight: "900", color: colors.onSurface },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: 4, borderTopWidth: 1, borderTopColor: colors.divider },
  selo: { fontSize: 12, fontWeight: "800", borderWidth: 1, borderRadius: 12, paddingHorizontal: 8, paddingVertical: 2 },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800" },
  voltar: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44 },
  voltarT: { color: colors.brandPrimary, fontWeight: "700" },
});
