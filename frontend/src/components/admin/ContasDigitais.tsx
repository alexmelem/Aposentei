import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Modal, Text, TextInput, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { Selo, brl, erroTexto, ui } from "@/src/components/conta/ui";
import { api } from "@/src/utils/api";
import { colors, spacing } from "@/src/theme";

/** Equipe: todas as Contas Digitais com situação, saldo e conferência; bloquear/desbloquear e pontos para conferir. */
export function ContasDigitais() {
  const [d, setD] = useState<any>(null);
  const [conc, setConc] = useState<any[]>([]);
  const [alvo, setAlvo] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => {
    api<any>("/admin/baas/contas").then(setD).catch((e) => setD({ erro: erroTexto(e) }));
    api<any[]>("/admin/baas/conciliacoes").then(setConc).catch(() => setConc([]));
  }, []);
  useEffect(() => { load(); }, [load]);
  const bloquear = async (c: any, bloq: boolean) => {
    setBusy(c.office_id); setMsg(null);
    try {
      await api(`/admin/baas/contas/${c.office_id}/bloqueio`, { method: "POST", body: JSON.stringify({ bloquear: bloq, motivo }) });
      setMsg({ ok: true, t: bloq ? `Conta de ${c.escritorio} bloqueada.` : `Conta de ${c.escritorio} desbloqueada.` }); setAlvo(null); setMotivo(""); load();
    } catch (e) { setMsg({ ok: false, t: erroTexto(e) }); } finally { setBusy(""); }
  };
  const conferir = async () => {
    setBusy("todas");
    try { const r = await api<any>("/admin/baas/conciliar", { method: "POST" }); setMsg({ ok: true, t: `Conferência iniciada em ${r.contas} conta(s). Atualize em instantes.` }); }
    catch (e) { setMsg({ ok: false, t: erroTexto(e) }); } finally { setBusy(""); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={ui.err}>{d.erro}</Text>;
  return (
    <View style={{ gap: spacing.md }} testID="admin-contas-digitais">
      <View style={ui.card}>
        <Text style={ui.h}>Contas Digitais</Text>
        <Text style={ui.p}>{d.contas.length} conta(s) · {d.aprovadas} aprovada(s) · {d.bloqueadas} bloqueada(s) · {d.com_divergencia} com ponto para conferir</Text>
        <Text style={ui.label}>Saldo somado</Text>
        <Text style={ui.saldo} testID="admin-cd-saldo-total">{brl(d.saldo_total)}</Text>
        {msg ? <Text style={msg.ok ? ui.ok : ui.err} testID="admin-cd-msg">{msg.t}</Text> : null}
        <PrimaryButton testID="admin-cd-conferir" title="Conferir todas agora" variant="outline" loading={busy === "todas"} onPress={conferir} />
      </View>
      <View style={ui.card} testID="admin-cd-lista">
        {!d.contas.length ? <Text style={ui.p}>Nenhum espaço abriu Conta Digital ainda.</Text> : d.contas.map((c: any) => (
          <View key={c.office_id} style={{ gap: 4, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.sm }} testID={`admin-cd-${c.office_id}`}>
            <View style={ui.lin}>
              <View style={{ flex: 1 }}><Text style={ui.t}>{c.escritorio}</Text><Text style={ui.p}>{c.titular || "—"} · {c.tipo || "—"}</Text></View>
              {c.bloqueada ? <Text style={[ui.selo, { color: colors.error, borderColor: colors.error }]}>Bloqueada</Text> : <Selo st={c.status} />}
            </View>
            <Text style={ui.p}>Saldo {c.saldo == null ? "—" : brl(c.saldo)} · {c.pendencias} pendência(s) de verificação · saque automático {c.saque_auto ? "ligado" : "desligado"}</Text>
            <Text style={[ui.p, c.divergencias ? { color: colors.warning } : null]}>
              {c.conciliada_em ? `Conferida em ${new Date(c.conciliada_em).toLocaleString("pt-BR")} · ${c.divergencias} ponto(s) para conferir` : "Ainda não conferida"}
            </Text>
            {c.bloqueada && c.bloqueio_motivo ? <Text style={ui.p}>Motivo: {c.bloqueio_motivo}</Text> : null}
            <PrimaryButton testID={`admin-cd-bloq-${c.office_id}`} title={c.bloqueada ? "Desbloquear" : "Bloquear"} variant={c.bloqueada ? "outline" : "danger"}
              loading={busy === c.office_id} onPress={() => (c.bloqueada ? bloquear(c, false) : setAlvo(c))} />
          </View>
        ))}
      </View>
      <View style={ui.card} testID="admin-cd-conciliacoes">
        <Text style={ui.h}>Pontos para conferir (30 dias)</Text>
        {!conc.length ? <Text style={ui.p}>Nada para conferir.</Text> : conc.map((r, i) => (
          <View key={i} style={{ gap: 2, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.xs }}>
            <Text style={ui.t}>{r.escritorio} · {new Date(r.em).toLocaleString("pt-BR")}</Text>
            {r.divergencias.map((x: any, j: number) => <Text key={`d${j}`} style={[ui.p, { color: x.tipo.startsWith("taxa_") ? colors.error : colors.warning }]}>! {x.texto}</Text>)}
            {r.corrigidos.map((x: any, j: number) => <Text key={`c${j}`} style={ui.p}>✓ {x.texto}</Text>)}
          </View>
        ))}
      </View>
      <Modal visible={!!alvo} transparent animationType="fade" onRequestClose={() => setAlvo(null)}>
        <View style={{ flex: 1, backgroundColor: "rgba(15,23,42,0.55)", justifyContent: "center", padding: spacing.lg }}>
          <View style={[ui.card, { maxWidth: 480, width: "100%", alignSelf: "center" }]} testID="admin-cd-bloq-modal">
            <Text style={ui.h}>Bloquear a Conta Digital de {alvo?.escritorio}?</Text>
            <Text style={ui.p}>Cobranças, transferências, chave Pix e saque automático param até você desbloquear. O dono recebe um aviso com o motivo.</Text>
            <Text style={ui.label}>Motivo</Text>
            <TextInput testID="admin-cd-motivo" value={motivo} onChangeText={setMotivo} style={ui.input} placeholder="Ex.: suspeita de fraude" placeholderTextColor={colors.muted} />
            {msg && !msg.ok ? <Text style={ui.err} testID="admin-cd-bloq-erro">{msg.t}</Text> : null}
            <PrimaryButton testID="admin-cd-bloq-confirmar" title="Bloquear" variant="danger" disabled={motivo.trim().length < 3} loading={busy === alvo?.office_id} onPress={() => bloquear(alvo, true)} />
            <PrimaryButton testID="admin-cd-bloq-cancelar" title="Cancelar" variant="outline" onPress={() => { setAlvo(null); setMotivo(""); }} />
          </View>
        </View>
      </Modal>
    </View>
  );
}
