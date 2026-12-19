import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { brl, erroTexto, ui } from "@/src/components/conta/ui";
import { api } from "@/src/utils/api";
import { colors, spacing } from "@/src/theme";

const MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const ST: Record<string, [string, string]> = { enviado: ["Enviado", colors.success], falhou: ["Falhou", colors.error], sem_saldo: ["Sem saldo", colors.muted] };
const mover = (m: string, n: number) => { const d = new Date(Number(m.slice(0, 4)), Number(m.slice(5)) - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
const hoje = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };

/** Equipe: saques automáticos do mês, com valores, falhas e dias sem saldo. */
export function SaquesAuto() {
  const [mes, setMes] = useState(hoje());
  const [d, setD] = useState<any>(null);
  useEffect(() => { setD(null); api<any>(`/admin/baas/saques?mes=${mes}`).then(setD).catch((e) => setD({ erro: erroTexto(e) })); }, [mes]);
  return (
    <View style={ui.card} testID="admin-saques">
      <Text style={ui.h}>Saques automáticos</Text>
      <View style={[ui.lin, { justifyContent: "space-between" }]}>
        <Pressable testID="admin-saques-ant" onPress={() => setMes(mover(mes, -1))} hitSlop={12} style={{ padding: spacing.sm }}><Text style={ui.t}>‹</Text></Pressable>
        <Text style={ui.t} testID="admin-saques-mes">{MES[Number(mes.slice(5)) - 1]} de {mes.slice(0, 4)}</Text>
        <Pressable testID="admin-saques-prox" disabled={mes >= hoje()} onPress={() => setMes(mover(mes, 1))} hitSlop={12} style={{ padding: spacing.sm, opacity: mes >= hoje() ? 0.3 : 1 }}><Text style={ui.t}>›</Text></Pressable>
      </View>
      {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={ui.err}>{d.erro}</Text> : (<>
        <Text style={ui.saldo} testID="admin-saques-total">{brl(d.total_enviado)}</Text>
        <Text style={ui.p}>{d.enviados} enviado(s) · <Text style={{ color: d.falhas ? colors.error : colors.muted }}>{d.falhas} falha(s)</Text> · {d.sem_saldo} dia(s) sem saldo</Text>
        {!d.itens.length ? <Text style={ui.p}>Nenhum saque automático neste mês.</Text> : (<>
          <Text style={ui.label}>Por escritório</Text>
          {d.por_escritorio.map((p: any, i: number) => (
            <View key={i} style={ui.lin} testID={`admin-saques-of-${i}`}>
              <Text style={[ui.t, { flex: 1 }]}>{p.escritorio}</Text>
              <Text style={ui.p}>{p.enviados} · {brl(p.valor)}{p.falhas ? ` · ${p.falhas} falha(s)` : ""}</Text>
            </View>
          ))}
          <Text style={ui.label}>Todos os saques</Text>
          {d.itens.map((x: any, i: number) => { const [rot, cor] = ST[x.status] || ST.sem_saldo; return (
            <View key={i} style={{ gap: 2, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.xs }} testID={`admin-saque-${i}`}>
              <View style={ui.lin}>
                <Text style={[ui.t, { flex: 1 }]}>{x.dia.slice(8, 10)}/{x.dia.slice(5, 7)} · {x.escritorio}</Text>
                <Text style={[ui.t, { color: cor }]}>{x.status === "sem_saldo" ? rot : `${rot} ${brl(x.valor)}`}</Text>
              </View>
              {x.motivo ? <Text style={[ui.p, x.status === "falhou" ? { color: colors.error } : null]}>{x.motivo}</Text> : null}
              {x.status === "enviado" && x.chave ? <Text style={ui.p}>Pix para {x.chave}{x.situacao_asaas ? ` · Asaas: ${x.situacao_asaas}` : ""}</Text> : null}
            </View>); })}
        </>)}
      </>)}
    </View>
  );
}
