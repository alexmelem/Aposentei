import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";

const brl = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }).replace(/\s/g, "\u00a0").replace("-", "\u2011");

/** Equipe: repasses aos indicadores. O PIX só sai depois que o indicador envia a nota fiscal do mês. */
export function RepassesPainel() {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => { api<any>("/admin/parceiros/repasses").then(setD).catch(() => setD({ repasses: [], acumulando: {}, erro: true })); }, []);
  useFocusEffect(load);
  const acao = async (k: string, fn: () => Promise<any>, ok: string | ((r: any) => string)) => {
    setBusy(k); setMsg(null);
    try { const r = await fn(); setMsg(typeof ok === "function" ? ok(r) : ok); load(); } catch (e: any) { setMsg(String(e?.message || "").includes("RP-05") ? "O pagamento só sai depois que o indicador envia a nota fiscal." : "Não foi possível agora. Tente de novo."); }
    finally { setBusy(null); }
  };
  const verNf = async (rid: string) => {
    const url = `${API_URL}/api/admin/parceiros/repasses/${rid}/nf`;
    if (Platform.OS === "web") {
      const r = await fetch(url, { headers: { Authorization: `Bearer ${await getToken()}` } });
      if (r.ok) window.open(URL.createObjectURL(await r.blob()), "_blank");
      else setMsg("Nota não encontrada.");
    } else Linking.openURL(url).catch(() => {});
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const acum = Object.entries(d.acumulando || {}) as [string, number][];
  return (
    <View style={s.card} testID="repasses-painel">
      <Text style={s.title}>Repasses aos indicadores</Text>
      <Text style={s.hint}>A parte de cada indicador fica guardada. No último dia do mês o app soma, avisa o indicador por e-mail e no app com o link para enviar a NF; com a NF enviada, o PIX sai sozinho para a chave cadastrada no código.</Text>
      {acum.length ? <Text style={s.line} testID="repasses-acumulando">Acumulando: {acum.map(([c, v]) => `${c} ${brl(v)}`).join(" · ")}</Text> : <Text style={s.line}>Nada acumulando neste mês.</Text>}
      {d.erro ? <Text style={[s.line, { color: colors.error }]} testID="repasses-erro">Não foi possível carregar os repasses e a reserva agora. Puxe para atualizar.</Text> : null}
      <View style={[s.reserva, d.saldo_livre != null && d.saldo_livre < 0 && { borderColor: colors.error }]} testID="repasses-reserva">
        <Text style={[s.line, { color: colors.onSurface, fontWeight: "800" }]}>Reservado para os indicadores: {brl(d.reservado || 0)}</Text>
        <Text style={s.line}>{d.saldo_asaas == null ? "Saldo do Asaas indisponível agora." : `Saldo no Asaas: ${brl(d.saldo_asaas)} · livre para o app: ${brl(d.saldo_livre)}`}</Text>
        {d.saldo_livre != null && d.saldo_livre < 0 ? <Text style={[s.line, { color: colors.error, fontWeight: "700" }]}>O saldo não cobre a reserva: deposite a diferença para os PIX saírem.</Text> : <Text style={s.line}>Não use o valor reservado: ele é dos indicadores e sai por PIX quando a NF chega.</Text>}
      </View>
      <Pressable testID="repasses-fechar" onPress={() => acao("fechar", () => api("/admin/parceiros/repasses/fechar", { method: "POST" }), "Mês fechado: indicadores avisados para enviar a NF.")} disabled={!!busy} style={s.link} accessibilityRole="button">
        {busy === "fechar" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.linkText}>Fechar agora e pedir as notas fiscais</Text>}
      </Pressable>
      {(d.repasses || []).map((r: any) => (
        <View key={r.repasse_id} style={s.row} testID={`repasse-adm-${r.repasse_id}`}>
          <View style={{ flex: 1, minWidth: 200 }}>
            <Text style={[s.line, { color: colors.onSurface, fontWeight: "700" }]}>{r.code} · {r.mes.split("-").reverse().join("/")} · {brl(r.valor)}</Text>
            <Text style={[s.line, { color: r.status === "pago" ? colors.success : r.status === "erro_pix" || r.status === "sem_pix" ? colors.error : colors.muted }]}>{r.status_texto}{r.erro ? ` (${r.erro})` : ""}</Text>
          </View>
          {r.nf_em ? <Pressable testID={`repasse-adm-nf-${r.repasse_id}`} onPress={() => verNf(r.repasse_id)} style={s.link}><Text style={s.linkText}>Ver NF</Text></Pressable> : null}
          {r.status === "erro_pix" || r.status === "sem_pix" ? (
            <Pressable testID={`repasse-adm-pagar-${r.repasse_id}`} onPress={() => acao(r.repasse_id, () => api(`/admin/parceiros/repasses/${r.repasse_id}/pagar`, { method: "POST" }), (x: any) => x?.status === "pago" ? "PIX enviado." : `O PIX não saiu: ${x?.status_texto || "tente de novo"}${x?.erro ? ` (${x.erro})` : ""}`)} disabled={!!busy} style={s.link}>
              {busy === r.repasse_id ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.linkText}>Tentar o PIX de novo</Text>}
            </Pressable>
          ) : null}
        </View>
      ))}
      {msg ? <Text style={s.line} testID="repasses-msg">{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.md, gap: spacing.sm, borderWidth: 1, borderColor: colors.border },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  hint: { fontSize: fontSize.sm, color: colors.muted },
  line: { fontSize: fontSize.sm, color: colors.muted },
  row: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.xs },
  link: { minHeight: 44, justifyContent: "center" },
  reserva: { gap: 2, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  linkText: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.base },
});
