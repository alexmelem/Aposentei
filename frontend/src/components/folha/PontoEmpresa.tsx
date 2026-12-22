import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Image, Platform, Pressable, Text, TextInput, View } from "react-native";
import * as Location from "expo-location";
import { colors, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { dm, hhmm, MES, ps } from "./estiloPonto";
import { FeriadosPonto } from "./FeriadosPonto";
import { SaldoMotor } from "@/src/components/servico/SaldoMotor";

/** Ponto da empresa: local, tolerância e banco de horas; divergências valem como batidas salvo justificativa; extras (pagar) e negativas (descontar); relatório. */
export function PontoEmpresa({ eid, comp, abrir, onLancado }: { eid: string; comp: string; abrir: (p: string) => void; onLancado: () => void }) {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [cfg, setCfg] = useState<any>(null);
  const [det, setDet] = useState<any>(null);
  const [tok, setTok] = useState("");
  const [just, setJust] = useState<{ data: string; tipo: "justificar" | "incluir"; texto: string } | null>(null);
  const load = useCallback(() => { api<any>(`/folha/empresas/${eid}/ponto?mes=${comp}`).then(setD).catch((e) => setD({ erro: msgErro(e) })); }, [eid, comp]);
  useEffect(() => { setD(null); setDet(null); load(); getToken().then((t) => setTok(t || "")); }, [load]);
  const run = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setMsg(null);
    try { const r = await fn(); setMsg({ ok: true, t: typeof r === "string" ? r : ok }); load(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const usarAqui = async () => {
    const p = await Location.getForegroundPermissionsAsync();
    const r = p.granted ? p : p.canAskAgain ? await Location.requestForegroundPermissionsAsync() : p;
    if (!r.granted) { setMsg({ ok: false, t: "Sem a localização do aparelho. Digite a latitude e a longitude do local." }); return; }
    const l = await Location.getCurrentPositionAsync({});
    setCfg({ ...cfg, lat: String(l.coords.latitude.toFixed(6)), lng: String(l.coords.longitude.toFixed(6)) });
  };
  const salvarLocal = () => run(() => api(`/folha/empresas/${eid}/ponto/local`, { method: "PUT", body: JSON.stringify({
    lat: cfg.lat ? Number(String(cfg.lat).replace(",", ".")) : null, lng: cfg.lng ? Number(String(cfg.lng).replace(",", ".")) : null, raio_m: Number(cfg.raio_m) || 200,
    endereco: cfg.endereco || null, tolerancia_min: Math.min(60, Number(cfg.tolerancia_min) || 0), banco_horas: !!cfg.banco_horas,
    facultativos: !!d?.local?.facultativos, feriados_locais: d?.local?.feriados_locais || [], lembretes: d?.local?.lembretes ?? true, atraso_regra: cfg.atraso_regra || "desconto" }) }).then(() => setCfg(null)), "Local e tolerância salvos.");
  const recarregarDet = async (fid: string) => { const r = await api<any>(`/folha/empresas/${eid}/ponto/${fid}?mes=${comp}`); setDet({ ...r, fid }); };
  const decidirDia = (fid: string, data: string, decisao: string, motivo?: string) => run(async () => {
    await api(`/folha/empresas/${eid}/ponto/${fid}/dias/${data}`, { method: "POST", body: JSON.stringify({ decisao, motivo: motivo || null }) }); setJust(null); await recarregarDet(fid);
  }, decisao === "justificar" ? "Dia justificado: sem extra nem desconto." : "Decisão desfeita.");
  const incluir = (fid: string, data: string, hora: string) => run(async () => {
    await api(`/folha/empresas/${eid}/ponto/${fid}/abonar`, { method: "POST", body: JSON.stringify({ data, hora, motivo: "Horário incluído pela empresa" }) }); setJust(null); await recarregarDet(fid);
  }, "Horário incluído.");
  const lancar = () => run(async () => { const r: any = await api(`/folha/empresas/${eid}/ponto/${comp}/lancar`, { method: "POST" }); onLancado(); return `Ponto de ${r.funcionarios} funcionário(s) lançado${d?.banco_horas ? ": faltas na folha, extras e negativas no banco" : " na folha"}.`; }, "Ponto lançado na folha.");
  const verFunc = (fid: string) => (det?.fid === fid ? setDet(null) : api<any>(`/folha/empresas/${eid}/ponto/${fid}?mes=${comp}`).then((r) => setDet({ ...r, fid })).catch((e) => setMsg({ ok: false, t: msgErro(e) })));
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={ps.err}>{d.erro}</Text>;
  const l = d.local || {};
  return (
    <View style={ps.card} testID="ponto-empresa">
      <SaldoMotor funcao="ponto-lancar" />
      <Text style={ps.h}>Ponto eletrônico · {MES[Number(comp.slice(5)) - 1]}/{comp.slice(0, 4)}</Text>
      <Text style={ps.p}>Os funcionários batem o ponto pelo celular, na Área do Funcionário (entram com CPF e PIN). Cada batida guarda hora, localização e selfie, e gera comprovante.</Text>
      {!cfg ? (
        <View style={ps.between}>
          <Text style={[ps.p, { flex: 1 }]} testID="ponto-local-resumo">{l.lat != null ? `Local: ${l.endereco || `${l.lat}, ${l.lng}`} · raio ${l.raio_m} m` : "Local de trabalho não definido: as batidas ficam sem conferência de distância."} · tolerância {l.tolerancia_min ?? 10} min/dia{l.banco_horas ? " · banco de horas ativo" : ""} · atraso após a tolerância: {l.atraso_regra === "falta" ? (l.banco_horas ? "falta (dia inteiro debitado do banco)" : "conta falta do dia") : (l.banco_horas ? "minutos debitados do banco" : "desconta só o atraso")}</Text>
          <Pressable testID="ponto-local-editar" onPress={() => setCfg({ lat: l.lat ?? "", lng: l.lng ?? "", raio_m: String(l.raio_m || 200), endereco: l.endereco || "", tolerancia_min: String(l.tolerancia_min ?? 10), banco_horas: !!l.banco_horas, atraso_regra: l.atraso_regra || "desconto" })} style={ps.chip}><Text style={ps.chipT}>{l.lat != null ? "Alterar" : "Definir local"}</Text></Pressable>
        </View>
      ) : (
        <View style={{ gap: spacing.xs }} testID="ponto-local-form">
          <Text style={ps.lbl}>Endereço (aparece no comprovante)</Text>
          <TextInput testID="ponto-local-endereco" value={cfg.endereco} onChangeText={(v) => setCfg({ ...cfg, endereco: v })} style={ps.input} placeholder="Rua, número, cidade" placeholderTextColor={colors.muted} />
          <View style={ps.row}>
            <View style={{ flex: 1, minWidth: 120 }}><Text style={ps.lbl}>Latitude</Text><TextInput testID="ponto-local-lat" value={String(cfg.lat)} onChangeText={(v) => setCfg({ ...cfg, lat: v })} style={ps.input} keyboardType="numbers-and-punctuation" /></View>
            <View style={{ flex: 1, minWidth: 120 }}><Text style={ps.lbl}>Longitude</Text><TextInput testID="ponto-local-lng" value={String(cfg.lng)} onChangeText={(v) => setCfg({ ...cfg, lng: v })} style={ps.input} keyboardType="numbers-and-punctuation" /></View>
            <View style={{ width: 130 }}><Text style={ps.lbl}>Tolerância (min/dia)</Text><TextInput testID="ponto-local-tolerancia" value={cfg.tolerancia_min} onChangeText={(v) => setCfg({ ...cfg, tolerancia_min: v.replace(/\D/g, "").slice(0, 2) })} style={ps.input} keyboardType="number-pad" /></View>
            <View style={{ width: 110 }}><Text style={ps.lbl}>Raio (m)</Text><TextInput testID="ponto-local-raio" value={cfg.raio_m} onChangeText={(v) => setCfg({ ...cfg, raio_m: v.replace(/\D/g, "") })} style={ps.input} keyboardType="number-pad" /></View>
          </View>
          <View style={ps.row}>
            <Pressable testID="ponto-local-aqui" onPress={usarAqui} style={ps.chip}><Text style={ps.chipT}>Usar onde estou agora</Text></Pressable>

          </View>
          <Pressable testID="ponto-local-banco" onPress={() => setCfg({ ...cfg, banco_horas: !cfg.banco_horas })} style={[ps.chip, cfg.banco_horas && ps.chipOn, { alignSelf: "flex-start" }]} accessibilityRole="checkbox" accessibilityState={{ checked: !!cfg.banco_horas }}>
            <Text style={[ps.chipT, cfg.banco_horas && ps.chipTOn]}>Usar banco de horas</Text>
          </Pressable>
          <Text style={ps.lbl}>Quem chega depois da tolerância</Text>
          <View style={ps.row} accessibilityRole="radiogroup">
            {([["desconto", cfg.banco_horas ? "Debita só o atraso do banco" : "Desconta só o atraso na folha"], ["falta", cfg.banco_horas ? "Conta falta: debita o dia inteiro do banco" : "Conta como falta do dia"]] as const).map(([k, t]) => (
              <Pressable key={k} testID={`ponto-atraso-${k}`} onPress={() => setCfg({ ...cfg, atraso_regra: k })} style={[ps.chip, cfg.atraso_regra === k && ps.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: cfg.atraso_regra === k }}>
                <Text style={[ps.chipT, cfg.atraso_regra === k && ps.chipTOn]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          <Text style={ps.p}>{cfg.atraso_regra === "falta"
            ? (cfg.banco_horas ? "Com banco de horas: o dia do atraso inteiro sai do saldo do banco, sem desconto direto na folha." : "O dia em que a entrada passar da tolerância conta como falta e é descontado na folha (pode afetar o DSR). Confira se a convenção coletiva permite.")
            : (cfg.banco_horas ? "Com banco de horas: os minutos de atraso viram débito no banco." : "Só os minutos de atraso são descontados na folha.")} A empresa ainda pode justificar o dia no espelho.</Text>
          <Text style={ps.p}>Banco de horas: extras viram crédito e horas negativas viram débito, em vez de irem para a folha. Faltas continuam descontadas. Quando quiser, pague ou desconte o saldo na folha.</Text>
          <Text style={ps.p}>Tolerância: atrasos e extras até esse limite por dia não contam. A CLT prevê 10 min; acima disso, só com acordo ou convenção coletiva (até 60).</Text>
          <View style={ps.row}>
            <Pressable testID="ponto-local-salvar" onPress={salvarLocal} disabled={busy} style={ps.btn}><Text style={ps.btnT}>Salvar local</Text></Pressable>
            <Pressable onPress={() => setCfg(null)} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
          </View>
        </View>
      )}
      <FeriadosPonto eid={eid} local={l} onSalvo={load} />
      {d.divergencias ? <Text style={[ps.p, { color: colors.warning }]} testID="ponto-divergencias">{d.divergencias} dia(s) fora do horário regular valem como foram batidos. Para não contar algum, toque no funcionário e justifique.</Text> : null}
      <Pressable testID="ponto-relatorio" onPress={() => abrir(`/folha/empresas/${eid}/ponto-relatorio.pdf?mes=${comp}`)} style={[ps.chip, { alignSelf: "flex-start" }]}><Text style={ps.chipT}>Relatório do mês (PDF)</Text></Pressable>
      {d.funcionarios.map((f: any) => (
        <View key={f.func_id} style={{ gap: spacing.xs }}>
          <Pressable testID={`ponto-emp-func-${f.func_id}`} onPress={() => verFunc(f.func_id)} style={ps.item} accessibilityRole="button">
            <View style={{ flex: 1 }}>
              <Text style={ps.t}>{f.nome}{f.portal ? "" : " · ainda não entrou na Área do Funcionário"}</Text>
              <Text style={ps.p}>Trab. {hhmm(f.totais.trabalhado)} · extras {d.banco_horas ? "(banco)" : "a pagar"} {hhmm(f.totais.extra50 + f.totais.extra100)} · negativas {d.banco_horas ? "(banco)" : "a descontar"} {hhmm(f.totais.atraso)} · faltas {f.folha.faltas_dias}
                {f.totais.justificados ? ` · ${f.totais.justificados} justificado(s)` : ""}{d.banco_horas ? ` · banco ${f.banco.saldo_min < 0 ? "-" : ""}${hhmm(f.banco.saldo_min)}` : ""}{f.fora_do_local ? ` · ${f.fora_do_local} fora do local` : ""}</Text>
            </View>
            <View style={ps.chip}><Text style={ps.chipT}>{det?.fid === f.func_id ? "Fechar" : "Ver batidas"}</Text></View>
          </Pressable>
          {det?.fid === f.func_id ? (
            <View style={{ gap: spacing.xs, paddingLeft: spacing.sm }} testID={`ponto-emp-det-${f.func_id}`}>
              {d.banco_horas && f.banco.saldo_min && d.folha_status === "aberta" ? (
                <Pressable testID={`ponto-banco-acertar-${f.func_id}`} disabled={busy} onPress={() => run(() => api(`/folha/empresas/${eid}/ponto/${f.func_id}/banco/acertar`, { method: "POST", body: JSON.stringify({ comp }) }).then(onLancado), f.banco.saldo_min > 0 ? "Saldo pago como hora extra na folha." : "Saldo negativo descontado na folha.")} style={[ps.chip, { alignSelf: "flex-start" }]}>
                  <Text style={ps.chipT}>{f.banco.saldo_min > 0 ? `Pagar saldo de ${hhmm(f.banco.saldo_min)} na folha` : `Descontar saldo de ${hhmm(f.banco.saldo_min)} na folha`}</Text>
                </Pressable>
              ) : null}
              <Pressable testID={`ponto-emp-pdf-${f.func_id}`} onPress={() => abrir(`/folha/empresas/${eid}/ponto/${f.func_id}/espelho.pdf?mes=${comp}`)} style={[ps.chip, { alignSelf: "flex-start" }]}><Text style={ps.chipT}>Espelho em PDF</Text></Pressable>
              {det.espelho.dias.filter((x: any) => x.divergente).map((x: any) => (
                <View key={x.data} style={[ps.card, { backgroundColor: x.decisao ? colors.surface : colors.warningContainer }]} testID={`ponto-div-${x.data}`}>
                  <Text style={ps.t}>{dm(x.data)} {x.semana} · {x.situacao}{x.decisao ? ` · ${x.decisao}` : ""}</Text>
                  <Text style={ps.p}>Batidas: {x.batidas.join(" ") || "nenhuma"} · trabalhou {hhmm(x.trabalhado)} de {hhmm(x.previsto)}{x.motivo ? ` · motivo: ${x.motivo}` : ""}</Text>
                  {just?.data === x.data ? (<>
                    <TextInput testID="ponto-div-texto" value={just!.texto} onChangeText={(v) => setJust({ ...just!, texto: v })} style={ps.input} autoFocus
                      placeholder={just!.tipo === "incluir" ? "Horário (hh:mm)" : "Motivo (ex.: consulta médica, serviço externo)"} placeholderTextColor={colors.muted} keyboardType={just!.tipo === "incluir" ? "numbers-and-punctuation" : "default"} />
                    <View style={ps.row}>
                      <Pressable testID="ponto-div-confirmar" disabled={busy} onPress={() => (just!.tipo === "incluir" ? incluir(f.func_id, x.data, just!.texto.trim()) : decidirDia(f.func_id, x.data, "justificar", just!.texto))} style={ps.btn}><Text style={ps.btnT}>Confirmar</Text></Pressable>
                      <Pressable onPress={() => setJust(null)} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
                    </View>
                  </>) : x.decisao === "justificado" ? (
                    <Pressable testID={`ponto-div-desfazer-${x.data}`} onPress={() => decidirDia(f.func_id, x.data, "desfazer")} disabled={busy} style={[ps.chip, { alignSelf: "flex-start" }]}><Text style={ps.chipT}>Desfazer</Text></Pressable>
                  ) : (
                    <View style={ps.row}>
                      <Pressable testID={`ponto-div-justificar-${x.data}`} onPress={() => setJust({ data: x.data, tipo: "justificar", texto: "" })} style={ps.chip}><Text style={ps.chipT}>Justificar</Text></Pressable>
                      {x.situacao === "batida faltando" ? <Pressable testID={`ponto-div-incluir-${x.data}`} onPress={() => setJust({ data: x.data, tipo: "incluir", texto: "" })} style={ps.chip}><Text style={ps.chipT}>Incluir horário</Text></Pressable> : null}
                    </View>
                  )}
                </View>
              ))}
              {!det.batidas.length ? <Text style={ps.p}>Nenhuma batida no mês.</Text> : det.batidas.slice(-30).reverse().map((b: any) => (
                <View key={b.batida_id} style={ps.item}>
                  {b.tem_selfie && tok ? <Image source={{ uri: `${API_URL}/api/folha/ponto/batidas/${b.batida_id}/selfie?token=${encodeURIComponent(tok)}`, ...(Platform.OS !== "web" ? { headers: { Authorization: `Bearer ${tok}` } } : {}) }}
                    style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: colors.surfaceTertiary }} accessibilityLabel={`Selfie de ${f.nome}`} /> : null}
                  <View style={{ flex: 1 }}><Text style={ps.t}>{dm(b.data)} {b.hora} · {b.tipo}</Text>
                    <Text style={[ps.p, b.fora_do_local && { color: colors.error }]}>NSR {b.nsr} · {b.distancia_m != null ? `${Math.round(b.distancia_m)} m do local` : b.lat != null ? "com localização" : "sem localização"}</Text></View>
                </View>
              ))}
            </View>
          ) : null}
        </View>
      ))}
      {!d.funcionarios.length ? <Text style={ps.p}>Cadastre os funcionários para usar o ponto.</Text> : null}
      {d.folha_status === "aberta" && d.funcionarios.length ? (
        <Pressable testID="ponto-lancar" onPress={lancar} disabled={busy} style={[ps.btn, { paddingVertical: spacing.sm }, busy && { opacity: 0.6 }]}><Text style={[ps.btnT, { textAlign: "center" }]}>{d.banco_horas ? "Fechar o mês: faltas na folha, extras e negativas no banco" : "Lançar extras (pagar), negativas e faltas (descontar) na folha"}</Text></Pressable>
      ) : d.funcionarios.length ? <Text style={ps.p}>A folha do mês não está aberta: reabra para lançar o ponto.</Text> : null}
      {d.lancado_em ? <Text style={ps.p} testID="ponto-lancado">Último lançamento na folha: {new Date(d.lancado_em).toLocaleString("pt-BR")}.</Text> : null}
      {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="ponto-emp-msg">{msg.t}</Text> : null}
    </View>
  );
}
