import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { brl, dmyToIso, ps } from "./estiloPonto";
import { numBR } from "./estiloPonto";
import { SaldoMotor } from "@/src/components/servico/SaldoMotor";

const tipoPix = (c: string) => { const t = c.trim(); if (!t) return null; if (t.includes("@")) return "EMAIL"; const d = t.replace(/\D/g, ""); if (/^[0-9a-f-]{32,36}$/i.test(t) && t.includes("-")) return "EVP"; if (d.length === 14) return "CNPJ"; if (d.length === 11 && !/^\(?\d{2}\)?\s?9/.test(t)) return "CPF"; if (d.length >= 10) return "PHONE"; return "EVP"; };
const VAZIO = { nome: "", cpf: "", nit: "", servico: "", valor: "", data: "", iss_pct: "", iss_retido: false, municipio: "", email: "", pix_chave: "" };

/** RPA: recibo de pagamento a autônomo com INSS 11%, IRRF e ISS; PDF, baixa manual ou Pix pela Conta Digital com confirmação. */
export function RpaEmpresa({ eid, comp, abrir }: { eid: string; comp: string; abrir: (p: string) => void }) {
  const [d, setD] = useState<any>(null);
  const [f, setF] = useState<any>(null);
  const [calc, setCalc] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [pix, setPix] = useState<any>(null);
  const load = useCallback(() => { api<any>(`/folha/empresas/${eid}/rpa?mes=${comp}`).then(setD).catch((e) => setD({ erro: msgErro(e) })); }, [eid, comp]);
  useEffect(() => { setD(null); load(); }, [load]);
  const corpo = () => ({ ...f, valor: numBR(f.valor), iss_pct: numBR(f.iss_pct || "0") || 0, data: dmyToIso(f.data) || "", nit: f.nit || null, municipio: f.municipio || null,
    email: f.email?.trim() || null, pix_chave: f.pix_chave?.trim() || null, pix_tipo: tipoPix(f.pix_chave || "") });
  useEffect(() => {
    if (!f) return;
    const v = numBR(f.valor);
    if (!(v > 0)) { setCalc(null); return; }
    const t = setTimeout(() => api<any>(`/folha/empresas/${eid}/rpa/calcular`, { method: "POST", body: JSON.stringify({ ...corpo(), nome: f.nome || "xx", cpf: f.cpf || "00000000000", servico: f.servico || "xxx", data: dmyToIso(f.data) || "2026-01-01" }) })
      .then(setCalc).catch(() => setCalc(null)), 400);
    return () => clearTimeout(t);
  }, [f?.valor, f?.iss_pct, f?.iss_retido]); // eslint-disable-line react-hooks/exhaustive-deps
  const run = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg({ ok: true, t: ok }); load(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const emitir = () => {
    if (!dmyToIso(f.data)) { setMsg({ ok: false, t: "Informe a data do serviço como dd/mm/aaaa." }); return; }
    if (!(numBR(f.valor) > 0)) { setMsg({ ok: false, t: "Informe o valor do serviço." }); return; }
    run(() => api(`/folha/empresas/${eid}/rpa`, { method: "POST", body: JSON.stringify(corpo()) }).then(() => { setF(null); setCalc(null); }), "RPA emitido.");
  };
  const previa = (rid: string) => run(async () => setPix({ rid, ...(await api<any>(`/folha/empresas/${eid}/rpa/${rid}/previa`, { method: "POST" })) }), "Confira e confirme o Pix.");
  const pagar = () => run(async () => { const r: any = await api(`/folha/empresas/${eid}/rpa/${pix.rid}/pagar`, { method: "POST", body: JSON.stringify({ codigo: pix.codigo }) }); setPix(null); setMsg({ ok: true, t: `Pix enviado${r.recibo_enviado ? " e recibo mandado por e-mail" : ""}.` }); }, "Pix enviado.");
  const baixa = (rid: string) => run(async () => { const r: any = await api(`/folha/empresas/${eid}/rpa/${rid}/baixa`, { method: "POST" }); setMsg({ ok: true, t: `Marcado como pago${r.recibo_enviado ? " e recibo enviado por e-mail" : ""}.` }); }, "Marcado como pago.");
  const cancelar = (rid: string) => run(() => api(`/folha/empresas/${eid}/rpa/${rid}/cancelar`, { method: "POST" }), "RPA cancelado.");
  return (
    <View style={ps.card} testID="rpa-empresa">
      <SaldoMotor funcao="rpa" />
      <View style={ps.between}>
        <Text style={ps.h}>RPA · autônomos do mês</Text>
        {!f ? <Pressable testID="rpa-novo" onPress={() => { setF({ ...VAZIO, data: new Date().toLocaleDateString("pt-BR") }); setMsg(null); }} style={ps.chip}><Text style={ps.chipT}>+ RPA</Text></Pressable> : null}
      </View>
      {f ? (
        <View style={{ gap: spacing.xs }} testID="rpa-form">
          {[["nome", "Nome do autônomo"], ["cpf", "CPF"], ["nit", "NIT/PIS (opcional)"], ["servico", "Serviço prestado"], ["valor", "Valor bruto (R$)"], ["data", "Data (dd/mm/aaaa)"],
            ["iss_pct", "ISS do município (%)"], ["municipio", "Município (opcional)"], ["email", "E-mail (recebe o recibo)"], ["pix_chave", "Chave Pix (para pagar pela Conta Digital)"]].map(([k, l]) => (
            <View key={k}><Text style={ps.lbl}>{l}</Text><TextInput testID={`rpa-${k}`} value={f[k]} onChangeText={(v) => setF({ ...f, [k]: v })} style={ps.input}
              keyboardType={["valor", "iss_pct"].includes(k) ? "decimal-pad" : k === "cpf" ? "number-pad" : k === "email" ? "email-address" : "default"} autoCapitalize={["email", "pix_chave"].includes(k) ? "none" : "sentences"} /></View>
          ))}
          <Pressable testID="rpa-iss-retido" onPress={() => setF({ ...f, iss_retido: !f.iss_retido })} style={[ps.chip, f.iss_retido && ps.chipOn, { alignSelf: "flex-start" }]} accessibilityRole="checkbox" accessibilityState={{ checked: f.iss_retido }}>
            <Text style={[ps.chipT, f.iss_retido && ps.chipTOn]}>Reter o ISS no pagamento</Text>
          </Pressable>
          {calc ? (
            <View style={ps.tiles} testID="rpa-calculo">
              {[["INSS 11%", calc.inss], ["IRRF", calc.irrf], [calc.iss_retido ? "ISS retido" : "ISS (não retido)", calc.iss], ["Líquido", calc.liquido], ["INSS patronal 20%", calc.patronal]].map(([k, v]) => (
                <View key={k as string} style={ps.tile}><Text style={ps.tileL}>{k}</Text><Text style={ps.tileV}>{brl(v as number)}</Text></View>
              ))}
            </View>
          ) : null}
          <View style={ps.row}>
            <Pressable testID="rpa-emitir" onPress={emitir} disabled={busy} style={ps.btn}><Text style={ps.btnT}>Emitir RPA</Text></Pressable>
            <Pressable testID="rpa-form-cancelar" onPress={() => { setF(null); setCalc(null); }} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
          </View>
        </View>
      ) : null}
      {pix ? (
        <View style={[ps.card, { borderColor: colors.warning }]} testID="rpa-pix-confirma">
          <Text style={ps.t}>Confirme o Pix</Text>
          <Text style={ps.p}>{pix.resumo}. O dinheiro sai da Conta Digital agora.</Text>
          <View style={ps.row}>
            <Pressable testID="rpa-pix-confirmar" onPress={pagar} disabled={busy} style={ps.btn}><Text style={ps.btnT}>Confirmar Pix</Text></Pressable>
            <Pressable testID="rpa-pix-cancelar" onPress={() => setPix(null)} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
          </View>
        </View>
      ) : null}
      {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={ps.err}>{d.erro}</Text> : !d.rpas.length ? <Text style={ps.p}>Nenhum RPA neste mês. Use para pagar quem presta serviço sem carteira: o app calcula INSS, IR e ISS e gera o recibo.</Text> : (<>
        <Text style={ps.p}>Total bruto {brl(d.totais.bruto)} · INSS retido {brl(d.totais.inss)} · IRRF {brl(d.totais.irrf)} · patronal {brl(d.totais.patronal)}</Text>
        {d.rpas.map((r: any) => (
          <View key={r.rpa_id} style={[ps.item, { flexWrap: "wrap" }]} testID={`rpa-${r.rpa_id}`}>
            <View style={{ flex: 1, minWidth: 180 }}>
              <Text style={ps.t}>Nº {r.numero} · {r.nome}</Text>
              <Text style={ps.p}>{r.servico} · bruto {brl(r.calculo.bruto)} · líquido {brl(r.calculo.liquido)}</Text>
              <Text style={[ps.p, { color: r.status === "pago" ? colors.success : colors.warning, fontWeight: "700" }]}>{r.status === "pago" ? `pago em ${r.pago_em.split("-").reverse().join("/")}${r.forma === "PIX" ? " por Pix" : ""}` : "a pagar"}</Text>
            </View>
            <View style={ps.row}>
              <Pressable testID={`rpa-pdf-${r.rpa_id}`} onPress={() => abrir(`/folha/empresas/${eid}/rpa/${r.rpa_id}/pdf`)} style={ps.chip}><Text style={ps.chipT}>Recibo</Text></Pressable>
              {r.status === "emitido" ? (<>
                {r.pix_chave ? <Pressable testID={`rpa-pix-${r.rpa_id}`} onPress={() => previa(r.rpa_id)} disabled={busy} style={ps.chip}><Text style={ps.chipT}>Pagar por Pix</Text></Pressable> : null}
                <Pressable testID={`rpa-baixa-${r.rpa_id}`} onPress={() => baixa(r.rpa_id)} disabled={busy} style={ps.chip}><Text style={ps.chipT}>Já paguei</Text></Pressable>
                <Pressable testID={`rpa-cancelar-${r.rpa_id}`} onPress={() => cancelar(r.rpa_id)} disabled={busy} style={ps.chip}><Text style={[ps.chipT, { color: colors.error }]}>Cancelar</Text></Pressable>
              </>) : null}
            </View>
          </View>
        ))}
      </>)}
      {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="rpa-msg">{msg.t}</Text> : null}
    </View>
  );
}
