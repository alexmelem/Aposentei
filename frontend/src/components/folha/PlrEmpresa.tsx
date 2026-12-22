import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { Dica } from "@/src/components/ui/Dica";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "@/src/components/office/crm/estilo";
import { ps } from "./estiloPonto";
import { parseNum } from "@/src/utils/numero";
import { Linking } from "react-native";
import { API_URL, getToken } from "@/src/utils/api";
import { SaldoMotor } from "@/src/components/servico/SaldoMotor";

const num = (t: string) => parseNum(t);
const MODOS: [string, string][] = [["percentual", "% do lucro"], ["total", "Valor total"], ["igual", "Valor igual"], ["individual", "Valor por pessoa"]];
const hojeBr = () => new Date().toLocaleDateString("pt-BR");
const ymd = (br: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(br) ? br.split("/").reverse().join("-") : "");

/** PLR: a empresa escolhe o percentual do lucro, um valor total (rateado pelo salário), valor igual ou por pessoa, e a data. IR pela tabela própria da PLR. */
export function PlrEmpresa({ eid }: { eid: string }) {
  const [aberto, setAberto] = useState(false);
  const [hist, setHist] = useState<any>(null);
  const [modo, setModo] = useState("percentual");
  const [f, setF] = useState({ lucro: "", percentual: "", valor: "", data: hojeBr() });
  const [ind, setInd] = useState<Record<string, string>>({});
  const [funcs, setFuncs] = useState<any[]>([]);
  const [prev, setPrev] = useState<any>(null);
  const [busy, setBusy] = useState(false);  // também trava o "Lançar PLR" contra toque duplo
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const carregar = useCallback(() => { api<any>(`/folha/empresas/${eid}/plr`).then(setHist).catch(() => {}); }, [eid]);
  useEffect(() => { if (aberto) { carregar(); api<any>(`/folha/empresas/${eid}/funcionarios`).then((r) => setFuncs((r.funcionarios || r || []).filter((x: any) => x.ativo !== false && !x.demissao))).catch(() => {}); } }, [aberto, carregar, eid]);
  const corpo = (confirmar: boolean) => JSON.stringify({ modo, lucro: num(f.lucro), percentual: num(f.percentual), valor: num(f.valor), data_pagamento: ymd(f.data),
    valores: Object.fromEntries(Object.entries(ind).map(([k, v]) => [k, num(v)])), confirmar });
  const enviar = async (confirmar: boolean) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/folha/empresas/${eid}/plr`, { method: "POST", body: corpo(confirmar) });
      if (confirmar) { setPrev(null); setMsg({ ok: true, t: `PLR lançada: ${money(r.total.liquido)} líquido a pagar${r.total.ir ? ` e ${money(r.total.ir)} de IR (DARF 3562)` : ""} no Financeiro.` }); carregar(); }
      else setPrev(r);
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
    finally { setBusy(false); }
  };
  if (!aberto) {
    return <Pressable testID="plr-abrir" onPress={() => setAberto(true)} style={ps.card}><Text style={ps.h}>PLR — Participação nos Lucros ›</Text><Text style={ps.p}>Por % do lucro, valor total, igual ou por pessoa, com o IR da tabela da PLR.</Text></Pressable>;
  }
  const ok = !!ymd(f.data) && (modo === "individual" ? Object.values(ind).some((v) => num(v) > 0) : modo === "percentual" ? num(f.lucro) > 0 && num(f.percentual) > 0 : num(f.valor) > 0);
  return (
    <View style={ps.card} testID="plr-card">
      <SaldoMotor funcao="plr" />
      <View style={ps.between}><Text style={ps.h}>PLR — Participação nos Lucros</Text><Pressable testID="plr-fechar" onPress={() => setAberto(false)} style={{ minHeight: 44, minWidth: 64, alignItems: "center", justifyContent: "center" }}><Text style={ps.ghostT}>Fechar</Text></Pressable></View>
      <Dica rotulo="Como a PLR é calculada" testID="plr-dica" t="Por percentual: a empresa escolhe quanto do lucro vai para a PLR e o valor é dividido proporcionalmente ao salário de cada um. Por valor fixo: todos recebem o mesmo valor. O IR segue a tabela exclusiva da PLR e sai no recibo em PDF, que pode ser assinado e enviado pelo WhatsApp." />
      <Text style={ps.p}>Sem INSS e sem FGTS. Até 2 pagamentos por ano, com pelo menos 1 trimestre entre eles (Lei 10.101). {hist ? `Em ${hist.ano}: ${hist.pagamentos.length} pago(s), ${hist.restantes} restante(s).` : ""}</Text>
      <View style={ps.row}>
        {MODOS.map(([k, t]) => (
          <Pressable key={k} testID={`plr-modo-${k}`} onPress={() => { setModo(k); setPrev(null); }} style={[ps.chip, modo === k && ps.chipOn]}><Text style={[ps.chipT, modo === k && ps.chipTOn]}>{t}</Text></Pressable>
        ))}
      </View>
      {modo === "percentual" ? (
        <View style={ps.row}>
          <TextInput testID="plr-lucro" style={[ps.input, { flex: 1, minWidth: 140 }]} value={f.lucro} onChangeText={(v) => setF({ ...f, lucro: v })} placeholder="Lucro do período (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
          <TextInput testID="plr-percentual" style={[ps.input, { width: 110 }]} value={f.percentual} onChangeText={(v) => setF({ ...f, percentual: v })} placeholder="%" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
        </View>
      ) : modo !== "individual" ? (
        <TextInput testID="plr-valor" style={ps.input} value={f.valor} onChangeText={(v) => setF({ ...f, valor: v })} placeholder={modo === "igual" ? "Valor para cada funcionário (R$)" : "Valor total a dividir pelo salário (R$)"} keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
      ) : funcs.map((x) => (
        <View key={x.func_id} style={ps.row}>
          <Text style={[ps.t, { flex: 1 }]}>{x.nome}</Text>
          <TextInput testID={`plr-ind-${x.func_id}`} style={[ps.input, { width: 130 }]} value={ind[x.func_id] || ""} onChangeText={(v) => setInd({ ...ind, [x.func_id]: v })} placeholder="R$" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
        </View>
      ))}
      <Text style={ps.lbl}>Data do pagamento (dd/mm/aaaa)</Text>
      <TextInput testID="plr-data" style={ps.input} value={f.data} onChangeText={(v) => setF({ ...f, data: v })} placeholderTextColor={colors.muted} />
      <Pressable testID="plr-calcular" disabled={!ok || busy} onPress={() => enviar(false)} style={[ps.btn, (!ok || busy) && { opacity: 0.5 }]}>{busy && !prev ? <ActivityIndicator color={colors.onBrand} /> : <Text style={ps.btnT}>Calcular prévia</Text>}</Pressable>
      {prev ? (
        <View style={{ gap: spacing.xs }} testID="plr-previa">
          <Text style={ps.t}>{prev.pagamento_n}º pagamento do ano · base {money(prev.base)}</Text>
          {prev.linhas.map((l: any) => <Text key={l.func_id} style={ps.p}>{l.nome}: {money(l.valor)} − IR {money(l.ir)} = {money(l.liquido)}</Text>)}
          <Text style={ps.t} testID="plr-total">Total {money(prev.total.valor)} · IR {money(prev.total.ir)} · líquido {money(prev.total.liquido)}</Text>
          {prev.avisos.map((a: string) => <Text key={a} style={[ps.p, { color: colors.warning }]}>{a}</Text>)}
          <Pressable testID="plr-confirmar" disabled={busy} onPress={() => enviar(true)} style={[ps.btn, busy && { opacity: 0.5 }]}><Text style={ps.btnT}>Lançar PLR</Text></Pressable>
        </View>
      ) : null}
      {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="plr-msg">{msg.t}</Text> : null}
      {hist?.pagamentos?.map((p: any) => (
        <View key={p.data} style={{ gap: 4 }} testID="plr-hist">
          <Text style={ps.p}>{p.data.split("-").reverse().join("/")}: {money(p.valor)} para {p.linhas.length} funcionário(s) · IR {money(p.ir)}</Text>
          <View style={ps.row}>
            <Pressable testID={`plr-recibo-${p.data}`} onPress={async () => Linking.openURL(`${API_URL}/api/folha/empresas/${eid}/plr/${p.data}/recibo?token=${encodeURIComponent((await getToken()) || "")}`)} style={ps.chip}><Text style={ps.chipT}>Recibos em PDF</Text></Pressable>
            <Pressable testID={`plr-enviar-${p.data}`} disabled={busy} onPress={async () => {
              setBusy(true); setMsg(null);
              try { const r = await api<any>(`/folha/empresas/${eid}/plr/${p.data}/enviar`, { method: "POST" }); setMsg({ ok: !r.falhou.length, t: `${r.enviados} recibo(s) enviado(s) pelo WhatsApp.${r.sem_telefone.length ? ` Sem WhatsApp no cadastro: ${r.sem_telefone.join(", ")}.` : ""}${r.falhou.length ? ` Não saiu para: ${r.falhou.join(", ")}.` : ""}` }); }
              catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
            }} style={ps.chip}><Text style={ps.chipT}>Enviar pelo WhatsApp</Text></Pressable>
          </View>
        </View>
      ))}
    </View>
  );
}
