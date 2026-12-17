import { useEffect, useState } from "react";
import { Pressable, Switch, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./estilo";

/** Envios automáticos pelo WhatsApp do escritório: desligados até o dono ou gestor ligar. */
export function CrmAutomacoes() {
  const [a, setA] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api<any>("/office/crm/automacoes").then(setA).catch((e) => setErr(msgErro(e))); }, []);
  const salvar = async (mud: any) => {
    const novo = { ...a, ...mud };
    setA(novo); setErr(null);
    try { await api("/office/crm/automacoes", { method: "PUT", body: JSON.stringify({ guia_das_wa: novo.guia_das_wa, guia_das_dias: novo.guia_das_dias, relatorio_wa: novo.relatorio_wa }) }); }
    catch (e) { setErr(msgErro(e)); setA(a); }
  };
  if (!a) return null;  // sem plano CRM ou fora da contabilidade: o envio automático não se aplica
  const Linha = ({ k, t, sub }: { k: string; t: string; sub: string }) => (
    <View style={cs.row}>
      <View style={{ flex: 1 }}><Text style={cs.t}>{t}</Text><Text style={cs.p}>{sub}</Text></View>
      <View style={{ minWidth: 52, minHeight: 44, alignItems: "center", justifyContent: "center" }}><Switch testID={`crm-auto-${k}`} value={!!a[k]} disabled={!a.pode} onValueChange={(v) => salvar({ [k]: v })} trackColor={{ true: colors.brandPrimary, false: colors.border }} /></View>
    </View>
  );
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="crm-auto">
      <Text style={cs.label}>Envios automáticos pelo WhatsApp</Text>
      <Linha k="relatorio_wa" t="Relatório mensal no dia 1" sub="Cada cliente com WhatsApp na ficha recebe o PDF do mês que fechou." />
      <Linha k="guia_das_wa" t="Guia do DAS antes do vencimento" sub={`Emite a guia no Integra Contador (usa créditos) e manda ${a.guia_das_dias} dia(s) antes, para quem tem procuração ativa.`} />
      {a.guia_das_wa ? (
        <View style={cs.chips}>
          {[3, 5, 7, 10].map((n) => (
            <Pressable key={n} testID={`crm-auto-dias-${n}`} disabled={!a.pode} onPress={() => salvar({ guia_das_dias: n })} style={[cs.chip, a.guia_das_dias === n && cs.chipOn]} accessibilityRole="button">
              <Text style={[cs.chipT, a.guia_das_dias === n && cs.chipTOn]}>{n} dias antes</Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      {!a.pode ? <Text style={cs.p}>Só o dono ou o gestor muda estes envios.</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
    </View>
  );
}
