import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { ps } from "./estiloPonto";

// situação de cada funcionário agora: rótulo, ícone e cor
const ST: Record<string, [string, string, string]> = {
  trabalhando: ["Trabalhando", "briefcase-check-outline", colors.success],
  almoco: ["No almoço", "silverware-fork-knife", colors.warning],
  faltou: ["Faltou / atrasado", "account-alert-outline", colors.error],
  aguardando: ["Ainda não começou", "clock-outline", colors.muted],
  saiu: ["Já saiu", "logout", colors.brandPrimary],
  sem_saida: ["Não bateu a saída", "clock-alert-outline", colors.warning],
  folga: ["De folga", "sleep", colors.muted],
  feriado: ["Feriado", "calendar-star", colors.muted],
  abonado: ["Férias ou abonado", "beach", colors.muted],
};
const ORDEM = ["faltou", "sem_saida", "trabalhando", "almoco", "aguardando", "saiu", "abonado", "feriado", "folga"];

/** Painel de Presença: quem já entrou, quem está no almoço, quem saiu e quem faltou hoje. Atualiza sozinho a cada 30 segundos. */
export function PresencaPainel({ eid }: { eid: string }) {
  const [d, setD] = useState<any>(null);
  const [filtro, setFiltro] = useState<string | null>(null);
  const load = useCallback(() => api<any>(`/folha/empresas/${eid}/ponto/presenca`).then(setD).catch((e) => setD((x: any) => x || { erro: msgErro(e) })), [eid]);
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [load]);
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={ps.err}>{d.erro}</Text>;
  if (d.atraso_regra !== "falta") ST.faltou = ["Atrasado, sem batida", "account-alert-outline", colors.error];  // regra da empresa: atraso só desconta os minutos
  else ST.faltou = ["Faltou / atrasado", "account-alert-outline", colors.error];
  const lista = d.funcionarios.filter((f: any) => !filtro || f.status === filtro).sort((a: any, b: any) => ORDEM.indexOf(a.status) - ORDEM.indexOf(b.status));
  return (
    <View style={ps.card} testID="presenca-painel">
      <View style={ps.between}>
        <Text style={ps.h}>Presença agora · {d.agora}</Text>
        <Pressable testID="presenca-atualizar" onPress={load} style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center" }} accessibilityLabel="Atualizar"><MaterialCommunityIcons name="refresh" size={22} color={colors.muted} /></Pressable>
      </View>
      <Text style={ps.p}>Faltou = passou da entrada + {d.tolerancia_min} min de tolerância sem bater o ponto.{d.feriado ? ` Hoje é feriado: ${d.feriado}.` : ""} Atualiza sozinho a cada 30 s.</Text>
      <View style={ps.tiles}>
        {["trabalhando", "almoco", "faltou", "saiu"].map((k) => (
          <Pressable key={k} testID={`presenca-cont-${k}`} onPress={() => setFiltro(filtro === k ? null : k)} accessibilityRole="button" accessibilityState={{ selected: filtro === k }}
            style={[ps.tile, { flexBasis: "45%", borderWidth: 2, borderColor: filtro === k ? ST[k][2] : "transparent" }]}>
            <MaterialCommunityIcons name={ST[k][1] as any} size={22} color={ST[k][2]} />
            <Text style={[ps.tileV, { fontSize: 22, color: ST[k][2] }]}>{d.contagem[k]}</Text>
            <Text style={ps.tileL}>{ST[k][0]}</Text>
          </Pressable>
        ))}
      </View>
      {!lista.length ? <Text style={ps.p}>{filtro ? "Ninguém nessa situação agora." : "Cadastre os funcionários para ver a presença."}</Text> : lista.map((f: any) => (
        <View key={f.func_id} style={ps.item} testID={`presenca-func-${f.func_id}`}>
          <MaterialCommunityIcons name={ST[f.status][1] as any} size={24} color={ST[f.status][2]} />
          <View style={{ flex: 1 }}>
            <Text style={ps.t}>{f.nome}</Text>
            <Text style={ps.p}>{f.entrada ? `Jornada ${f.entrada}–${f.saida}` : "Sem turno hoje"}{f.batidas.length ? ` · batidas ${f.batidas.join(" ")}` : ""}{f.portal ? "" : " · ainda não entrou no app"}</Text>
          </View>
          <Text style={[ps.t, { color: ST[f.status][2] }]} testID={`presenca-status-${f.func_id}`}>{ST[f.status][0]}</Text>
        </View>
      ))}
      {filtro ? <Pressable onPress={() => setFiltro(null)} style={[ps.chip, { alignSelf: "flex-start", marginTop: spacing.xs }]} testID="presenca-todos"><Text style={ps.chipT}>Ver todos</Text></Pressable> : null}
    </View>
  );
}
