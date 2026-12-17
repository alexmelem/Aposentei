import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Opcoes } from "./Folha";
import { cs, money } from "./estilo";

const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const rot = (k: string) => `${MES[Number(k.slice(5)) - 1]}/${k.slice(2, 4)}`;

function Numero({ titulo, valor, sub, testID }: { titulo: string; valor: string; sub?: string; testID: string }) {
  return (
    <View style={[cs.card, { flex: 1, minWidth: 150 }]} testID={testID}>
      <Text style={cs.p}>{titulo}</Text>
      <Text style={[cs.nome, { fontSize: 24 }]}>{valor}</Text>
      {sub ? <Text style={cs.p}>{sub}</Text> : null}
    </View>
  );
}

/** Painel do dono: entradas e contratações por mês, conversão e honorários. */
export function CrmPainel({ wide }: { wide: boolean }) {
  const [meses, setMeses] = useState("6");
  const [d, setD] = useState<any>(null);
  const [onde, setOnde] = useState(false);  // recolhido: abre só ao tocar
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setD(null); api<any>(`/office/crm/painel?meses=${meses}`).then(setD).catch((e) => setErr(msgErro(e))); }, [meses]);
  useEffect(() => { load(); }, [load]);
  if (!d) return err ? <Text style={cs.err}>{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const T = d.termos;
  const maxN = Math.max(1, ...d.meses.map((m: any) => Math.max(m.novos, m.contratados)));
  return (
    <View style={{ gap: spacing.md }} testID="crm-painel">
      <Opcoes itens={[["3", "3 meses"], ["6", "6 meses"], ["12", "12 meses"]]} valor={meses} onMudar={setMeses} prefixo="crm-painel-meses" />
      <View style={[cs.row, { flexWrap: "wrap", alignItems: "stretch" }]}>
        <Numero testID="crm-painel-novos" titulo={`${T.pessoas} novos`} valor={String(d.total_novos)} sub={`nos últimos ${meses} meses`} />
        <Numero testID="crm-painel-contratados" titulo={T.contratado === "Contratado" ? "Contratados" : T.contratado} valor={String(d.total_contratados)} sub={`${d.conversao}% dos que entraram`} />
        <Numero testID="crm-painel-honorarios" titulo={`${T.valor} no período`} valor={money(d.honorarios_periodo) || "R$ 0,00"} sub={`nos últimos ${meses} meses`} />
        <Numero testID="crm-painel-andamento" titulo={`${T.valor} em andamento`} valor={money(d.honorarios_em_andamento) || "R$ 0,00"} sub="em andamento, sem os finalizados" />
      </View>
      <View style={cs.card} testID="crm-painel-grafico">
        <Text style={cs.label}>Por mês</Text>
        <View style={cs.row}>
          <View style={[cs.row, { gap: 4 }]}><View style={{ width: 12, height: 12, borderRadius: 3, backgroundColor: colors.surfaceInverse }} /><Text style={cs.p}>Entraram</Text></View>
          <View style={[cs.row, { gap: 4 }]}><View style={{ width: 12, height: 12, borderRadius: 3, backgroundColor: colors.accent }} /><Text style={cs.p}>{T.contratado === "Contratado" ? "Contratados" : T.contratado}</Text></View>
        </View>
        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: wide ? spacing.md : 6, height: 160, paddingTop: spacing.sm }}>
          {d.meses.map((m: any) => (
            <View key={m.mes} style={{ flex: 1, alignItems: "center", gap: 4 }} testID={`crm-painel-mes-${m.mes}`}>
              <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 2, height: 120 }}>
                <View style={{ width: wide ? 18 : 8, height: Math.max(2, (m.novos / maxN) * 120), borderRadius: 3, backgroundColor: colors.surfaceInverse }} />
                <View style={{ width: wide ? 18 : 8, height: Math.max(2, (m.contratados / maxN) * 120), borderRadius: 3, backgroundColor: colors.accent }} />
              </View>
              <Text style={[cs.p, { fontSize: 12 }]} numberOfLines={1}>{!wide && d.meses.length > 6 ? MES[Number(m.mes.slice(5)) - 1].charAt(0).toUpperCase() : rot(m.mes)}</Text>
            </View>
          ))}
        </View>
        {d.meses.slice().reverse().filter((m: any) => m.novos || m.contratados).slice(0, 6).map((m: any) => (
          <Text key={m.mes} style={cs.p}>{rot(m.mes)}: {m.novos} entraram · {m.contratados} {m.contratados === 1 ? "contratação" : "contratações"}{m.honorarios ? ` · ${money(m.honorarios)}` : ""}</Text>
        ))}
      </View>
      <View style={cs.card}>
        <Pressable onPress={() => setOnde(!onde)} testID="crm-onde-abrir" accessibilityRole="button" accessibilityState={{ expanded: onde }} style={{ flexDirection: "row", alignItems: "center", minHeight: 44 }}>
          <Text style={[cs.label, { flex: 1 }]}>Onde estão agora</Text>
          <Text style={{ color: colors.brandPrimary, fontWeight: "800" }}>{onde ? "Ocultar ▲" : "Ver ▼"}</Text>
        </Pressable>
        {onde && d.etapas.map((e: any) => (
          <View key={e.key} style={cs.row}>
            <Text style={[cs.p, { flex: 1 }]} numberOfLines={1}>{e.funil} · {e.label}</Text>
            <Text style={cs.b}>{e.count}</Text>
          </View>
        ))}
      </View>
      {d.por_responsavel.length ? <View style={cs.card}>
        <Text style={cs.label}>Por responsável (contratados desde o início)</Text>
        {d.por_responsavel.map((r: any, i: number) => (
          <View key={i} style={cs.row}>
            <Text style={[cs.p, { flex: 1 }]} numberOfLines={1}>{r.nome}</Text>
            <Text style={cs.p}>{r.contratados} · <Text style={cs.b}>{money(r.honorarios) || "R$ 0,00"}</Text></Text>
          </View>
        ))}
      </View> : null}
    </View>
  );
}
