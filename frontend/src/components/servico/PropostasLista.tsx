import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const dt = (s?: string) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");  // dia no fuso do aparelho, igual à hora
const hora = (s?: string) => (s ? new Date(s).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "");

/** Envio em lista: as propostas de planejamento do escritório, um e-mail por empresário, e o registro de cada envio. */
export function PropostasLista({ versao = 0 }: { versao?: number }) {
  const [d, setD] = useState<any>(null);
  const [emails, setEmails] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/office/motores/propostas").then(setD).catch(() => setD(false)); }, []);
  useEffect(load, [load, versao]);  // recarrega quando um planejamento novo é gerado

  const enviar = async () => {
    const envios = Object.entries(emails).filter(([, e]) => e.trim()).map(([rid, email]) => ({ rid, email: email.trim() }));
    if (!envios.length) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/motores/propostas/enviar", { method: "POST", body: JSON.stringify({ envios }) });
      const falhas = r.resultados.filter((x: any) => !x.ok);
      setMsg({ ok: !falhas.length, t: `${r.enviados} de ${envios.length} proposta(s) enviada(s).` + (falhas.length ? ` Não enviadas: ${falhas.map((x: any) => `${x.email} (${x.erro})`).join(", ")}.` : "") });
      const falhou = new Set(falhas.map((x: any) => x.rid));
      setEmails((x) => Object.fromEntries(Object.entries(x).filter(([rid]) => falhou.has(rid))));  // mantém só os que falharam, para corrigir
      load();
    } catch (e: any) { setMsg({ ok: false, t: msgErro(e, "Não foi possível enviar agora.") }); } finally { setBusy(false); }
  };

  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!d || !d.planejamentos.length) return null;
  const n = Object.values(emails).filter((e) => e.trim()).length;
  return (
    <View style={s.card} testID="propostas-lista">
      <Text style={s.h}>Enviar propostas em lista</Text>
      <Text style={s.small}>Digite o e-mail de cada empresário e envie todas de uma vez. O empresário pode aceitar pelo próprio e-mail; quem não abrir em 5 dias recebe um lembrete.</Text>
      <Pressable testID="propostas-atualizar" onPress={load} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Atualizar lista</Text></Pressable>
      {d.planejamentos.slice(0, 30).map((p: any) => (
        <View key={p.rid} style={s.item}>
          <Text style={s.t}>{p.cliente || "Sem nome"} <Text style={s.small}>· {dt(p.em)} {hora(p.em)}</Text></Text>
          <TextInput testID={`propostas-email-${p.rid}`} value={emails[p.rid] || ""} onChangeText={(v) => setEmails((x) => ({ ...x, [p.rid]: v }))} autoCapitalize="none"
            keyboardType="email-address" placeholder="e-mail do empresário" placeholderTextColor={colors.muted} style={s.inp} />
        </View>
      ))}
      <Pressable testID="propostas-enviar" onPress={enviar} disabled={busy || !n} style={[s.btn, (busy || !n) && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{n ? `Enviar ${n} proposta${n === 1 ? "" : "s"}` : "Enviar propostas"}</Text>}
      </Pressable>
      {msg ? <Text testID="propostas-msg" style={[s.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
      {d.envios.length ? (
        <View style={{ gap: spacing.xs }} testID="propostas-envios">
          <Text style={s.t}>Envios da proposta</Text>
          {d.envios.slice(0, 50).map((e: any) => (
            <Text key={e.envio_id} style={s.small}>
              {dt(e.enviado_em)} · {e.cliente || "-"} · {e.email} · <Text style={{ fontWeight: "700", color: e.status === "falhou" ? colors.error : e.aceite_em || e.aberto ? colors.success : colors.onSurface }}>
                {e.status === "falhou" ? "falhou" : e.aceite_em ? `aceita em ${dt(e.aceite_em)} ${hora(e.aceite_em)} por ${e.aceite_nome}` : e.aberto ? `aberta em ${dt(e.aberto_em)}` : e.lembrete_em ? `lembrete reenviado em ${dt(e.lembrete_em)}` : "enviada, ainda não aberta"}</Text>
            </Text>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  item: { gap: 4 },
  link: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  inp: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
