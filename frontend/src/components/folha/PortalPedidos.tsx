import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

/** Pedidos do Portal do Funcionário cujos dados não conferem com o cadastro: o dono corrige o cadastro ou avalia (libera ou recusa). */
export function PortalPedidos({ eid }: { eid?: string }) {
  const [ps, setPs] = useState<any[]>([]);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any[]>("/folha/portal-pedidos").then((r) => setPs(eid ? r.filter((p) => p.empresa_id === eid) : r)).catch(() => setPs([])); }, [eid]);
  useEffect(() => { load(); }, [load]);
  const decidir = async (id: string, aprovar: boolean) => {
    setMsg(null);
    try { await api(`/folha/portal-pedidos/${id}`, { method: "POST", body: JSON.stringify({ aprovar }) }); setMsg({ ok: true, t: aprovar ? "Acesso liberado." : "Pedido recusado." }); load(); }
    catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
  };
  if (!ps.length && !msg) return null;
  return (
    <View style={s.card} testID="portal-pedidos">
      <Text style={s.h}>Portal do funcionário: confirme o acesso</Text>
      <Text style={s.p}>Estas pessoas entraram com o CPF de um funcionário, mas nome, e-mail ou celular não conferem com o cadastro. Corrija o cadastro do funcionário ou avalie.</Text>
      {ps.map((p) => (
        <View key={p.pedido_id} style={s.item} testID={`portal-pedido-${p.pedido_id}`}>
          <Text style={s.t}>Funcionário: {p.func_nome}</Text>
          <Text style={s.p}>Conta que pediu: {p.conta_nome || "—"}{p.conta_email ? ` · ${p.conta_email}` : ""}</Text>
          {p.ja_ligado ? <Text style={[s.p, { color: colors.error, fontWeight: "700" }]}>Este funcionário já está ligado a outra conta. Confira o cadastro antes de liberar.</Text> : null}
          <View style={s.row}>
            <Pressable testID={`portal-pedido-${p.pedido_id}-liberar`} onPress={() => decidir(p.pedido_id, true)} style={[s.bt, { backgroundColor: colors.brandPrimary }]}><Text style={s.btT}>Liberar</Text></Pressable>
            <Pressable testID={`portal-pedido-${p.pedido_id}-recusar`} onPress={() => decidir(p.pedido_id, false)} style={[s.bt, { borderWidth: 1, borderColor: colors.error }]}><Text style={[s.btT, { color: colors.error }]}>Recusar</Text></Pressable>
          </View>
        </View>
      ))}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.surface },
  item: { gap: 4, paddingTop: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  row: { flexDirection: "row", gap: spacing.xs },
  bt: { flex: 1, minHeight: 44, justifyContent: "center", alignItems: "center", borderRadius: radius.sm },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
});
