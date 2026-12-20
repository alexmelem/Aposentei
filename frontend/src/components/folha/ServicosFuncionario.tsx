import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { Dica } from "@/src/components/ui/Dica";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { ps } from "./estiloPonto";
import { enfileirar, semRede } from "@/src/utils/filaOffline";

/** Serviços indicados para o funcionário: ele dá o ok quando terminar; a empresa confere antes de cobrar. */
export function ServicosFuncionario({ fid }: { fid: string }) {
  const [d, setD] = useState<any[] | null>(null);
  const [obs, setObs] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>(`/portal-funcionario/${fid}/os`).then((r) => setD(r.os)).catch((e) => setMsg({ ok: false, t: msgErro(e) })); }, [fid]);
  useEffect(load, [load]);
  const ok = async (o: any) => {
    setMsg(null);
    try { await api(`/portal-funcionario/${fid}/os/${o.os_id}/ok`, { method: "POST", body: JSON.stringify({ obs: obs[o.os_id] || "" }) }); setMsg({ ok: true, t: `OS nº ${o.numero} marcada como realizada. A empresa vai conferir.` }); load(); }
    catch (e) {
      if (semRede(e)) { await enfileirar("ok da OS", `/portal-funcionario/${fid}/os/${o.os_id}/ok`, { client_uuid: `ok_${o.os_id}`, obs: obs[o.os_id] || "" }); setD((x) => (x || []).map((y) => (y.os_id === o.os_id ? { ...y, status: "realizada" } : y))); setMsg({ ok: true, t: "Sem internet: o ok foi guardado e vai sozinho quando a conexão voltar." }); }
      else setMsg({ ok: false, t: msgErro(e) });
    }
  };
  if (!d) return msg ? <Text style={ps.err}>{msg.t}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const abertas = d.filter((o) => o.status === "aberta");
  return (
    <View style={{ gap: spacing.sm }} testID="portal-servicos">
      <Dica rotulo="Como dar o ok no serviço" testID="portal-os-dica" t="Quando terminar o serviço, toque em Concluído. A empresa confere e só então libera a cobrança ao cliente." />
      {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="portal-os-msg">{msg.t}</Text> : null}
      {!d.length ? <Text style={ps.p}>Nenhum serviço indicado para você.</Text> : null}
      {abertas.map((o) => (
        <View key={o.os_id} style={ps.card} testID={`portal-os-${o.os_id}`}>
          <Text style={ps.h}>OS nº {o.numero} · {o.cliente}</Text>
          <Text style={ps.p}>{o.descricao}</Text>
          <TextInput testID={`portal-os-obs-${o.os_id}`} style={ps.input} value={obs[o.os_id] || ""} onChangeText={(v) => setObs({ ...obs, [o.os_id]: v })} placeholder="Observação (opcional)" placeholderTextColor={colors.muted} />
          <Pressable testID={`portal-os-ok-${o.os_id}`} onPress={() => ok(o)} style={ps.btn} accessibilityRole="button"><Text style={ps.btnT}>Realizado: dar o ok</Text></Pressable>
        </View>
      ))}
      {d.filter((o) => o.status !== "aberta").slice(0, 20).map((o) => (
        <View key={o.os_id} style={ps.item}>
          <Text style={[ps.t, { flex: 1 }]}>Nº {o.numero} · {o.cliente}</Text>
          <Text style={ps.p}>{["liberada", "faturada"].includes(o.status) ? "Conferida" : "Aguardando conferência"}</Text>
        </View>
      ))}
    </View>
  );
}
