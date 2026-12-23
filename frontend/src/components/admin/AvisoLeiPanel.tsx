import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return "Não foi possível enviar agora."; } };
const dataBr = (s: string) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");

/** Equipe: a lei mudou -> avisa todos os escritórios com planejamento para refazer (com confirmação e histórico). */
export function AvisoLeiPanel() {
  const [d, setD] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const [conf, setConf] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = () => api<any>("/admin/planejamento/lei-mudou").then(setD).catch(() => setD({ planejamentos: 0, escritorios: 0, historico: [] }));
  useEffect(() => { load(); }, []);
  const enviar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<{ avisados: number }>("/admin/planejamento/lei-mudou", { method: "POST", body: JSON.stringify({ motivo: motivo.trim() }) });
      setMsg({ ok: true, t: `Aviso enviado para ${r.avisados} planejamento(s).` }); setMotivo(""); setConf(false); load();
    } catch (e) { setMsg({ ok: false, t: erroTxt(e) }); setConf(false); } finally { setBusy(false); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const ok = motivo.trim().length >= 5;
  return (
    <View style={s.card} testID="aviso-lei">
      <Text style={s.h}>A lei mudou? Avisar os escritórios</Text>
      <Text style={s.p}>Manda um aviso no app para quem fez planejamento previdenciário refazer o cálculo. Hoje: {d.planejamentos} planejamento(s) em {d.escritorios} escritório(s) ou conta(s).</Text>
      <TextInput value={motivo} onChangeText={(t) => { setMotivo(t); setConf(false); }} placeholder="O que mudou? Ex.: Nova reforma da Previdência (EC 150/2027)" placeholderTextColor={colors.muted}
        style={s.in} maxLength={200} testID="aviso-lei-motivo" />
      {!conf ? (
        <Pressable disabled={!ok} onPress={() => setConf(true)} style={[s.bt, !ok && { opacity: 0.5 }]} testID="aviso-lei-enviar" accessibilityRole="button">
          <Text style={s.btT}>Avisar todos os escritórios</Text>
        </Pressable>
      ) : (
        <View style={{ gap: spacing.xs }}>
          <Text style={[s.p, { color: colors.warning, fontWeight: "700" }]}>Confirma o envio para {d.planejamentos} planejamento(s)? Não dá para desfazer.</Text>
          <View style={s.linha}>
            <Pressable onPress={enviar} disabled={busy} style={[s.bt, { flex: 1 }]} testID="aviso-lei-confirmar" accessibilityRole="button">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Sim, enviar</Text>}
            </Pressable>
            <Pressable onPress={() => setConf(false)} style={[s.bt2, { flex: 1 }]} testID="aviso-lei-cancelar" accessibilityRole="button"><Text style={s.bt2T}>Cancelar</Text></Pressable>
          </View>
        </View>
      )}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="aviso-lei-msg">{msg.t}</Text> : null}
      {d.historico?.length ? (
        <View style={{ gap: 4 }} testID="aviso-lei-historico">
          <Text style={s.lab}>Avisos já enviados</Text>
          {d.historico.map((h: any, i: number) => <Text key={i} style={s.p}>{dataBr(h.at)} · {h.motivo} · {h.avisados} aviso(s)</Text>)}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface },
  linha: { flexDirection: "row", gap: spacing.sm },
  bt: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  bt2: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  bt2T: { color: colors.onSurface, fontWeight: "700", fontSize: fontSize.sm },
});
