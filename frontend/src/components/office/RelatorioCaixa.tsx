import { useEffect, useState } from "react";
import { Linking, Platform, Pressable, Share, Switch, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { API_URL, api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs } from "./crm/estilo";

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

/** Relatório do caixa do mês em PDF (resumo, lançamentos, atrasos e notas de fornecedor): envia ao e-mail do contador ou compartilha pelo celular. */
export function RelatorioCaixa({ mes }: { mes: string }) {
  const [email, setEmail] = useState("");
  const [salvo, setSalvo] = useState("");
  const [auto, setAuto] = useState(false);
  const [busy, setBusy] = useState<"" | "email" | "share" | "salvar">("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useEffect(() => { api<any>("/office/gestao/impostos").then((r) => { setEmail(r.cfg?.contador_email || ""); setSalvo(r.cfg?.contador_email || ""); setAuto(!!r.cfg?.contador_auto); }).catch(() => {}); }, []);
  const mudarAuto = (v: boolean) => run("salvar", async () => {
    await api("/office/gestao/contador", { method: "PUT", body: JSON.stringify({ email: email.trim(), auto: v }) });
    setAuto(v); setSalvo(email.trim().toLowerCase());
    return v ? `Ligado: todo dia 1 o relatório do mês que fechou vai sozinho para ${email.trim()}. Você recebe um aviso no app.` : "Envio automático desligado.";
  });
  const nomeMes = `${MESES[Number(mes.slice(5)) - 1]} de ${mes.slice(0, 4)}`;
  const valido = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());

  const run = async (k: "email" | "share" | "salvar", f: () => Promise<string | void>) => {
    setBusy(k); setMsg(null);
    try { const t = await f(); if (t) setMsg({ ok: true, t }); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(""); }
  };
  const gravar = async () => { await api("/office/gestao/contador", { method: "PUT", body: JSON.stringify({ email: email.trim() }) }); setSalvo(email.trim().toLowerCase()); };
  const enviar = () => run("email", async () => {
    if (email.trim().toLowerCase() !== salvo) await gravar();
    const r = await api<any>("/office/gestao/caixa-pdf/enviar", { method: "POST", body: JSON.stringify({ mes }) });
    return `Relatório de ${nomeMes} enviado para ${r.para}.`;
  });
  const compartilhar = () => run("share", async () => {
    const r = await api<any>("/office/gestao/caixa-pdf/link", { method: "POST", body: JSON.stringify({ mes }) });
    const url = `${API_URL}${r.url}`;
    const texto = `Relatório do caixa de ${nomeMes} (PDF): ${url}`;
    if (Platform.OS === "web" && !(globalThis as any).navigator?.share) { await Linking.openURL(url); return "PDF aberto em outra aba. O link vale 7 dias."; }
    await Share.share(Platform.OS === "ios" ? { message: `Relatório do caixa de ${nomeMes}`, url } : { message: texto, title: "Relatório do caixa" });
  });

  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="caixa-pdf">
      <View style={cs.row}>
        <MaterialCommunityIcons name="file-chart-outline" size={24} color={colors.brandPrimary} />
        <Text style={[cs.nome, { flex: 1 }]}>Relatório do caixa — {nomeMes}</Text>
      </View>
      <Text style={cs.p}>PDF com resumo do mês, todos os lançamentos, contas em atraso e notas de fornecedor lançadas, pronto para o contador. Envie por e-mail ou compartilhe pelo WhatsApp e outros apps.</Text>
      <Text style={cs.label}>E-mail do contador</Text>
      <TextInput testID="caixa-pdf-email" value={email} onChangeText={setEmail} placeholder="contador@escritorio.com.br" placeholderTextColor={colors.muted}
        autoCapitalize="none" keyboardType="email-address" autoCorrect={false} style={cs.input}
        onBlur={() => { if (auto && valido && email.trim().toLowerCase() !== salvo) mudarAuto(true); }} />
      <BotaoAcao testID="caixa-pdf-enviar" icon="email-fast-outline" title="Enviar ao contador" disabled={!valido} loading={busy === "email"} onPress={enviar} />
      <View style={[cs.row, { justifyContent: "space-between", minHeight: 48 }]}>
        <Text style={[cs.p, { flex: 1 }]}>Enviar sozinho no dia 1 de cada mês (relatório do mês que fechou)</Text>
        <Switch testID="caixa-pdf-auto" value={auto} disabled={!valido || busy === "salvar"} onValueChange={mudarAuto}
          trackColor={{ true: colors.brandPrimary, false: colors.border }} accessibilityLabel="Envio automático no dia 1" />
      </View>
      <View style={{ alignItems: "center" }}>
        <Pressable testID="caixa-pdf-compartilhar" onPress={compartilhar} disabled={!!busy} accessibilityRole="button"
          style={({ pressed }) => [cs.chip, { flexDirection: "row", alignItems: "center", gap: spacing.xs, minWidth: 220, width: "100%", justifyContent: "center", borderColor: colors.brandPrimary, borderWidth: 2, minHeight: 52 }, (pressed || busy === "share") && { opacity: 0.6 }]}>
          <MaterialCommunityIcons name="share-variant-outline" size={20} color={colors.brandPrimary} />
          <Text style={[cs.chipT, { color: colors.brandPrimary }]} numberOfLines={1}>{busy === "share" ? "Preparando…" : "Compartilhar PDF"}</Text>
        </Pressable>
      </View>
      {msg ? <Text testID="caixa-pdf-msg" style={[cs.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700", textAlign: "center" }]}>{msg.t}</Text> : null}
    </View>
  );
}
