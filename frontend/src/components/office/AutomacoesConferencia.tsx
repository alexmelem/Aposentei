import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

/** Dono: envio mensal da conferência ao contador e nota fiscal automática quando a cobrança é paga. */
export function AutomacoesConferencia({ mes }: { mes: string }) {
  const [env, setEnv] = useState<any>(null);
  const [nf, setNf] = useState<any>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string; onde: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => {
    api<any>("/office/conferencia-nf/envio").then(setEnv).catch(() => setEnv(null));
    api<any>("/office/nf-automatica").then((r) => setNf(!r.cnpj && r.emitentes?.length === 1 ? { ...r, cnpj: r.emitentes[0].cnpj } : r)).catch(() => setNf(null));  // uma empresa só: já vem escolhida
  }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (onde: string, f: () => Promise<string>) => { setBusy(true); setMsg(null); try { setMsg({ ok: true, t: await f(), onde }); load(); } catch (e) { setMsg({ ok: false, t: msgErro(e), onde }); } finally { setBusy(false); } };
  const aviso = (onde: string) => (msg && msg.onde === onde ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="auto-msg">{msg.t}</Text> : null);
  const salvarEnv = (ativo: boolean) => run("env", async () => { await api("/office/conferencia-nf/envio", { method: "PUT", body: JSON.stringify({ email: env.email, ativo }) }); return ativo ? "Envio mensal ligado: todo dia 5 o contador recebe a conferência do mês anterior." : "Envio mensal desligado."; });
  const enviarAgora = () => run("env", async () => { await api("/office/conferencia-nf/envio", { method: "PUT", body: JSON.stringify({ email: env.email, ativo: env.ativo }) }); await api(`/office/conferencia-nf/enviar?mes=${mes}`, { method: "POST" }); return "Conferência enviada ao contador."; });
  const salvarNf = (ativo: boolean) => run("nf", async () => {
    await api("/office/nf-automatica", { method: "PUT", body: JSON.stringify({ ativo, cnpj: nf.cnpj, codigo_servico: nf.codigo_servico || "", aliquota: nf.aliquota === "" || nf.aliquota == null ? null : Number(String(nf.aliquota).replace(",", ".")), descricao: nf.descricao || "" }) });
    return ativo ? "Nota automática ligada: a NFS-e sai sozinha quando a cobrança for paga." : "Nota automática desligada.";
  });
  if (!env && !nf) return null;
  return (
    <View style={{ gap: spacing.md }}>
      {env ? <View style={s.card} testID="conf-envio">
        <Text style={s.h}>Envio ao contador</Text>
        <Text style={s.p}>Todo dia 5, o contador recebe por e-mail o link do PDF com a conferência do mês anterior.{env.ultimo ? ` Último envio: ${env.ultimo.mes.slice(5)}/${env.ultimo.mes.slice(0, 4)} para ${env.ultimo.para}.` : ""}</Text>
        <TextInput testID="conf-envio-email" value={env.email} onChangeText={(v) => setEnv({ ...env, email: v })} placeholder="E-mail do contador" placeholderTextColor={colors.muted} autoCapitalize="none" keyboardType="email-address" style={s.input} />
        <View style={s.lin}><Text style={[s.p, { flex: 1 }]}>Enviar todo mês</Text><Switch testID="conf-envio-ativo" value={!!env.ativo} disabled={busy} onValueChange={salvarEnv} /></View>
        <View style={s.lin}><Text style={[s.p, { flex: 1 }]}>Resumo semanal para mim (toda segunda: recebidos, a pagar e pendências)</Text><Switch testID="resumo-semanal-ativo" value={!!env.resumo_semanal} disabled={busy}
          onValueChange={(v) => run("env", async () => { await api("/office/resumo-semanal", { method: "PUT", body: JSON.stringify({ ativo: v }) }); return v ? "Resumo semanal ligado." : "Resumo semanal desligado."; })} /></View>
        {env.resumo_semanal ? <View style={s.lin}><Text style={[s.p, { flex: 1 }]}>{env.whatsapp_conectado ? "Também pelo WhatsApp (do número do escritório para o seu celular)" : "Também pelo WhatsApp: conecte o WhatsApp do escritório e cadastre seu celular na Conta"}</Text>
          <Switch testID="resumo-semanal-whatsapp" value={!!env.resumo_whatsapp && !!env.whatsapp_conectado} disabled={busy || !env.whatsapp_conectado}
            onValueChange={(v) => run("env", async () => { await api("/office/resumo-semanal", { method: "PUT", body: JSON.stringify({ ativo: true, whatsapp: v }) }); return v ? "Resumo também pelo WhatsApp." : "Resumo só por e-mail e aviso no app."; })} /></View> : null}
        {env.resumo_semanal && env.whatsapp_conectado && env.resumo_whatsapp && !env.dono_tem_celular ? <Text testID="resumo-sem-celular" style={[s.p, { color: colors.warning, fontWeight: "700" }]}>Cadastre seu celular em Conta &gt; Dados pessoais para receber o resumo no WhatsApp.</Text> : null}
        <Pressable testID="conf-envio-agora" disabled={busy || !env.email.includes("@")} onPress={enviarAgora} style={[s.bt, !env.email.includes("@") && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.btT}>Enviar este mês agora</Text></Pressable>
        {aviso("env")}
      </View> : null}
      {nf ? <View style={s.card} testID="nf-auto">
        <Text style={s.h}>Nota fiscal automática</Text>
        <Text style={s.p}>Quando a cobrança de um cliente cadastrado é paga, a NFS-e sai sozinha e já fica ligada ao recebimento. O cliente precisa ter CPF ou CNPJ no cadastro.</Text>
        {!nf.emitentes?.length ? <Text style={[s.p, { color: colors.warning, fontWeight: "700" }]}>Cadastre a empresa emitente e o certificado A1 no Fiscal para usar.</Text> : (<>
          <Text style={s.lbl}>Empresa que emite</Text>
          <View style={s.row}>{nf.emitentes.map((e: any) => { const on = nf.cnpj === e.cnpj; return (
            <Pressable key={e.cnpj} testID={`nf-auto-emit-${e.cnpj}`} onPress={() => setNf({ ...nf, cnpj: e.cnpj })} style={[s.chip, on && s.chipOn]}><Text style={[s.chipT, on && { color: colors.onBrandPrimary }]}>{e.razao || e.cnpj}{e.certificado_ok ? "" : " (sem certificado)"}</Text></Pressable>); })}</View>
          <TextInput testID="nf-auto-codigo" value={nf.codigo_servico || ""} onChangeText={(v) => setNf({ ...nf, codigo_servico: v.replace(/\D/g, "").slice(0, 6) })} keyboardType="number-pad" placeholder="Código do serviço (6 dígitos, tributação nacional)" placeholderTextColor={colors.muted} style={s.input} />
          <TextInput testID="nf-auto-aliquota" value={nf.aliquota == null ? "" : String(nf.aliquota)} onChangeText={(v) => setNf({ ...nf, aliquota: v })} keyboardType="decimal-pad" placeholder="Alíquota do ISS em % (opcional)" placeholderTextColor={colors.muted} style={s.input} />
          <TextInput testID="nf-auto-descricao" value={nf.descricao || ""} onChangeText={(v) => setNf({ ...nf, descricao: v })} placeholder="Descrição da nota (vazio: usa a da cobrança)" placeholderTextColor={colors.muted} style={s.input} />
          <View style={s.lin}><Text style={[s.p, { flex: 1 }]}>Emitir sozinha quando pagar</Text><Switch testID="nf-auto-ativo" value={!!nf.ativo} disabled={busy || !nf.cnpj} onValueChange={salvarNf} /></View>
        </>)}
        {!nf.cnpj && nf.emitentes?.length ? <Text style={s.p}>Escolha a empresa que emite para ligar.</Text> : null}
        {aviso("nf")}
      </View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, maxWidth: "100%", justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
});
