import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

type Props = { rid: string; office: boolean; testID: string };

/** Planejamento: lado a lado com o anterior e (no escritório) envio da proposta ao e-mail do empresário. */
export function PlanejamentoExtras({ rid, office, testID }: Props) {
  const [cmp, setCmp] = useState<any>(null);
  const [emails, setEmails] = useState("");
  const [busy, setBusy] = useState<"" | "cmp" | "env">("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);

  const comparar = async () => {
    setBusy("cmp");
    try { setCmp(await api<any>(office ? `/office/motores/planejamento-empresario/comparar?rid=${rid}` : "/motores/planejamento-empresario/comparar")); }
    catch (e: any) { setCmp({ erro: msgErro(e, "Não foi possível comparar agora.") }); } finally { setBusy(""); }
  };

  const enviar = async () => {
    const lista = emails.split(/[\s,;]+/).map((x) => x.trim()).filter(Boolean);
    if (!lista.length) return;
    setBusy("env"); setMsg(null);
    try {
      const r = await api<any>("/office/motores/propostas/enviar", { method: "POST", body: JSON.stringify({ envios: lista.map((email) => ({ rid, email })) }) });
      const falhas = r.resultados.filter((x: any) => !x.ok);
      setMsg({ ok: !falhas.length, t: `${r.enviados} de ${lista.length} enviada(s).` + (falhas.length ? ` Não enviadas: ${falhas.map((x: any) => `${x.email} (${x.erro})`).join(", ")}.` : " O registro fica em Envios da proposta.") });
      setEmails(falhas.map((x: any) => x.email).join("\n"));  // ficam só os que falharam, para corrigir
    } catch (e: any) { setMsg({ ok: false, t: msgErro(e, "Não foi possível enviar agora.") }); } finally { setBusy(""); }
  };

  return (
    <View style={s.root}>
      <Pressable testID={`${testID}-comparar`} onPress={comparar} disabled={!!busy} style={s.btn2} accessibilityRole="button">
        {busy === "cmp" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btn2T}>Comparar com o planejamento anterior</Text>}
      </Pressable>
      {cmp?.vazio ? <Text style={s.small} testID={`${testID}-comparar-vazio`}>{cmp.sem_cliente ? "Informe o nome do empresário no planejamento para comparar com o anterior dele." : `Ainda não há planejamento anterior${office ? " deste empresário" : ""} para comparar.`}</Text> : null}
      {cmp?.erro ? <Text style={[s.small, { color: colors.error }]}>{cmp.erro}</Text> : null}
      {cmp?.linhas ? (
        <View style={s.card} testID={`${testID}-comparacao`}>
          <View style={s.row}><Text style={[s.c0, s.h]}> </Text><Text style={[s.c, s.h]}>Antes ({cmp.antes_em?.slice(0, 10).split("-").reverse().join("/")})</Text><Text style={[s.c, s.h]}>Agora</Text></View>
          {cmp.linhas.map((l: any) => (
            <View key={l.rotulo} style={[s.row, l.mudou && s.mudou]}>
              <Text style={[s.c0, s.small, { fontWeight: "700", color: colors.onSurface }]}>{l.rotulo}{l.mudou ? " •" : ""}</Text>
              <Text style={[s.c, s.small]}>{l.antes}</Text><Text style={[s.c, s.small, { color: colors.onSurface, fontWeight: l.mudou ? "700" : "400" }]}>{l.agora}</Text>
            </View>
          ))}
          {cmp.entradas_mudaram?.length ? <Text style={s.small}>Dados que mudaram: {cmp.entradas_mudaram.map((e: any) => `${e.rotulo} (${e.antes} → ${e.agora})`).join("; ")}.</Text> : null}
          {cmp.tabela_antes !== cmp.tabela_agora ? <Text style={s.small}>Tabela do INSS: {cmp.tabela_antes || "-"} → {cmp.tabela_agora || "-"}.</Text> : null}
          <Text style={s.small}>• marca o que mudou.</Text>
        </View>
      ) : null}
      {office ? (
        <View style={s.card} testID={`${testID}-envio`}>
          <Text style={s.t}>Enviar a proposta ao empresário</Text>
          <Text style={s.small}>Um ou vários e-mails, separados por vírgula ou linha. Cada envio fica registrado, com a data em que a proposta foi aberta.</Text>
          <TextInput testID={`${testID}-emails`} value={emails} onChangeText={setEmails} multiline autoCapitalize="none" keyboardType="email-address" placeholder="empresario@exemplo.com" placeholderTextColor={colors.muted} style={s.inp} />
          <Pressable testID={`${testID}-enviar`} onPress={enviar} disabled={!!busy || !emails.trim()} style={[s.btn, (!!busy || !emails.trim()) && { opacity: 0.5 }]} accessibilityRole="button">
            {busy === "env" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Enviar proposta</Text>}
          </Pressable>
          {msg ? <Text testID={`${testID}-envio-msg`} style={[s.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  root: { gap: spacing.sm },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, gap: spacing.xs },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  h: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  row: { flexDirection: "row", gap: spacing.xs, paddingVertical: 6, borderTopWidth: 1, borderTopColor: colors.divider },
  mudou: { backgroundColor: colors.surface },
  c0: { flex: 1.2 }, c: { flex: 1 },
  inp: { minHeight: 72, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface, textAlignVertical: "top" },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btn2: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btn2T: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
