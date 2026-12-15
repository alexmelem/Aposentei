import { useCallback, useState } from "react";
import { ActivityIndicator, Switch, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs, money } from "@/src/components/office/crm/estilo";

const num = (t: string) => Number(t.replace(/\./g, "").replace(",", ".")) || 0;

/** Apoio: custos fixos reais do negócio e ponto de equilíbrio (quantos assinantes pagam a conta), pelo mix real de planos. */
export function CustosFixos() {
  const [d, setD] = useState<any>(null);
  const [v, setV] = useState<Record<string, { valor: string; confirmado: boolean }>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const aplicar = (x: any) => { setD(x); setV(Object.fromEntries(x.itens.map((i: any) => [i.chave, { valor: i.valor ? String(i.valor).replace(".", ",") : "", confirmado: i.confirmado }]))); };
  const load = useCallback(() => api<any>("/admin/custos-fixos").then(aplicar).catch((e) => setMsg({ ok: false, t: msgErro(e) })), []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const salvar = async () => {
    setBusy(true); setMsg(null);
    try {
      aplicar(await api<any>("/admin/custos-fixos", { method: "PUT", body: JSON.stringify({ itens: Object.entries(v).map(([chave, x]) => ({ chave, valor: num(x.valor), confirmado: x.confirmado })) }) }));
      setMsg({ ok: true, t: "Custos salvos e ponto de equilíbrio recalculado." });
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  if (!d) return msg ? <Text style={cs.err}>{msg.t}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="custos-fixos">
      <View style={cs.row}>
        <MaterialCommunityIcons name="scale-balance" size={24} color={colors.brandPrimary} />
        <Text style={[cs.nome, { flex: 1 }]}>Custos fixos e ponto de equilíbrio</Text>
      </View>
      <Text style={cs.p}>Preencha o valor mensal de cada custo (o anual dividido por 12) e ligue “confirmado” quando for o valor da fatura. Só os confirmados entram na conta.</Text>
      {d.itens.map((i: any) => (
        <View key={i.chave} style={{ gap: 4 }}>
          <Text style={cs.label}>{i.rotulo}{i.obs ? ` · ${i.obs}` : ""}</Text>
          <View style={[cs.row, { flexWrap: "wrap" }]}>
            <TextInput testID={`custo-${i.chave}`} value={v[i.chave]?.valor ?? ""} onChangeText={(t) => setV({ ...v, [i.chave]: { ...v[i.chave], valor: t.replace(/[^\d,]/g, "") } })}
              placeholder="0,00" keyboardType="decimal-pad" placeholderTextColor={colors.muted} style={[cs.input, { flexGrow: 1, flexBasis: 160, minWidth: 0 }]} />
            <View style={[cs.row, { minHeight: 48 }]}><Text style={cs.p}>Confirmado</Text>
            <Switch testID={`custo-${i.chave}-ok`} value={!!v[i.chave]?.confirmado} onValueChange={(c) => setV({ ...v, [i.chave]: { ...v[i.chave], confirmado: c } })}
              trackColor={{ true: colors.brandPrimary, false: colors.border }} style={{ minHeight: 44 }} /></View>
          </View>
        </View>
      ))}
      <BotaoAcao testID="custos-salvar" icon="content-save-outline" title="Salvar e recalcular" loading={busy} onPress={salvar} />
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700", textAlign: "center" }]}>{msg.t}</Text> : null}
      <View style={[cs.card, { gap: 4 }]} testID="custos-equilibrio">
        <Text style={cs.nome}>Para empatar: {d.clientes_para_empatar} assinante(s)</Text>
        <Text style={cs.p}>Custos fixos confirmados: {money(d.fixo_confirmado)} por mês · receita no equilíbrio: {money(d.receita_no_equilibrio)}</Text>
        <Text style={cs.p}>Ticket médio {money(d.ticket_medio)} − custo variável médio {money(d.custo_medio)} = margem de {money(d.margem_contribuicao)} por assinante</Text>
        <Text style={cs.label}>{d.mix_real ? `Mix real de ${d.assinantes} assinatura(s) ativa(s).` : "Sem assinaturas profissionais ativas: a conta usa o Básico do escritório como exemplo."}{d.pendentes.length ? ` Faltam confirmar ${d.pendentes.length} custo(s).` : ""}</Text>
      </View>
    </View>
  );
}
