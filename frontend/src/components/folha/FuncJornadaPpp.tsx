import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { dmyToIso, isoToDmy, ps, SEMANA } from "./estiloPonto";

const TIPOS: [string, string][] = [["fisico", "Físico"], ["quimico", "Químico"], ["biologico", "Biológico"], ["ergonomico", "Ergonômico"], ["acidente", "Acidentes"]];
const SN: [boolean | null, string][] = [[true, "Sim"], [false, "Não"], [null, "—"]];

/** Por funcionário: jornada do ponto e PPP (setor, atividades e agentes do laudo). */
export function FuncJornadaPpp({ eid, f, abrir, onChange }: { eid: string; f: any; abrir: (p: string) => void; onChange: () => void }) {
  const j0 = f.jornada || { entrada: "08:00", saida: "17:00", intervalo: 60, dias: [0, 1, 2, 3, 4] };
  const [j, setJ] = useState<any>(null);
  const [p, setP] = useState<any>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg({ ok: true, t: ok }); onChange(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const salvarJ = () => run(() => api(`/folha/empresas/${eid}/funcionarios/${f.func_id}/jornada`, { method: "PUT", body: JSON.stringify({ ...j, intervalo: Number(j.intervalo) || 0 }) }).then(() => setJ(null)), "Jornada salva.");
  const abrirPpp = () => { const x = f.ppp || {}; setP({ setor: x.setor || "", funcao: x.funcao || "", cbo: x.cbo || "", atividades: x.atividades || "", nit: x.nit || "", sexo: x.sexo || null, nascimento: isoToDmy(x.nascimento), agentes: x.agentes || [] }); };
  const salvarP = () => run(() => api(`/folha/empresas/${eid}/funcionarios/${f.func_id}/ppp`, { method: "PUT", body: JSON.stringify({
    ...p, nascimento: dmyToIso(p.nascimento || ""), funcao: p.funcao || null, cbo: p.cbo || null, nit: p.nit || null,
    agentes: p.agentes.filter((a: any) => a.agente?.trim()).map((a: any) => ({ ...a, intensidade: a.intensidade || null, tecnica: a.tecnica || null, ca: a.ca || null })) }) }).then(() => setP(null)), "PPP salvo.");
  const setA = (i: number, k: string, v: any) => setP({ ...p, agentes: p.agentes.map((a: any, n: number) => (n === i ? { ...a, [k]: v } : a)) });
  return (
    <View style={{ gap: spacing.sm }} testID={`func-jornada-ppp-${f.func_id}`}>
      {!j ? (
        <View style={ps.between}>
          <Text style={[ps.p, { flex: 1 }]}>Jornada do ponto: {j0.entrada}–{j0.saida}, intervalo {j0.intervalo} min, {j0.dias.map((x: number) => SEMANA[x]).join(", ")}{f.jornada ? "" : " (padrão)"}</Text>
          <Pressable testID={`func-jornada-editar-${f.func_id}`} onPress={() => setJ({ ...j0, intervalo: String(j0.intervalo) })} style={ps.chip}><Text style={ps.chipT}>Jornada</Text></Pressable>
        </View>
      ) : (
        <View style={ps.card} testID={`func-jornada-form-${f.func_id}`}>
          <View style={ps.row}>
            {[["entrada", "Entrada"], ["saida", "Saída"], ["intervalo", "Intervalo (min)"]].map(([k, l]) => (
              <View key={k} style={{ width: 110 }}><Text style={ps.lbl}>{l}</Text>
                <TextInput testID={`func-jornada-${k}`} value={String(j[k])} onChangeText={(v) => setJ({ ...j, [k]: v })} style={ps.input} keyboardType="numbers-and-punctuation" /></View>
            ))}
          </View>
          <View style={ps.row}>
            {SEMANA.map((n, i) => { const on = j.dias.includes(i); return (
              <Pressable key={n} testID={`func-jornada-dia-${i}`} onPress={() => setJ({ ...j, dias: on ? j.dias.filter((x: number) => x !== i) : [...j.dias, i] })} style={[ps.chip, on && ps.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
                <Text style={[ps.chipT, on && ps.chipTOn]}>{n}</Text></Pressable>); })}
          </View>
          <View style={ps.row}>
            <Pressable testID="func-jornada-salvar" onPress={salvarJ} disabled={busy} style={ps.btn}><Text style={ps.btnT}>Salvar jornada</Text></Pressable>
            <Pressable onPress={() => setJ(null)} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
          </View>
        </View>
      )}
      {!p ? (
        <View style={ps.row}>
          <Pressable testID={`func-ppp-editar-${f.func_id}`} onPress={abrirPpp} style={ps.chip}><Text style={ps.chipT}>{f.ppp ? "Editar PPP" : "Preencher PPP"}</Text></Pressable>
          {f.ppp ? <Pressable testID={`func-ppp-pdf-${f.func_id}`} onPress={() => abrir(`/folha/empresas/${eid}/funcionarios/${f.func_id}/ppp.pdf`)} style={ps.chip}><Text style={ps.chipT}>PPP em PDF</Text></Pressable> : null}
        </View>
      ) : (
        <View style={ps.card} testID={`func-ppp-form-${f.func_id}`}>
          <Text style={ps.t}>PPP de {f.nome}</Text>
          {[["setor", "Setor"], ["funcao", "Função (se diferente do cargo)"], ["cbo", "CBO"], ["nit", "NIT/PIS"], ["nascimento", "Nascimento (dd/mm/aaaa)"]].map(([k, l]) => (
            <View key={k}><Text style={ps.lbl}>{l}</Text><TextInput testID={`func-ppp-${k}`} value={p[k]} onChangeText={(v) => setP({ ...p, [k]: v })} style={ps.input} /></View>
          ))}
          <View style={ps.row}>
            {[["M", "Masculino"], ["F", "Feminino"]].map(([v, l]) => (
              <Pressable key={v} onPress={() => setP({ ...p, sexo: v })} style={[ps.chip, p.sexo === v && ps.chipOn]}><Text style={[ps.chipT, p.sexo === v && ps.chipTOn]}>{l}</Text></Pressable>
            ))}
          </View>
          <Text style={ps.lbl}>Atividades (profissiografia)</Text>
          <TextInput testID="func-ppp-atividades" value={p.atividades} onChangeText={(v) => setP({ ...p, atividades: v })} style={[ps.input, { minHeight: 80, textAlignVertical: "top" }]} multiline placeholder="O que a pessoa faz no dia a dia" placeholderTextColor={colors.muted} />
          <Text style={ps.t}>Agentes nocivos do laudo (LTCAT/PGR)</Text>
          {p.agentes.map((a: any, i: number) => (
            <View key={i} style={[ps.card, { backgroundColor: colors.surfaceSecondary }]} testID={`func-ppp-agente-${i}`}>
              <View style={ps.row}>
                {TIPOS.map(([v, l]) => <Pressable key={v} onPress={() => setA(i, "tipo", v)} style={[ps.chip, a.tipo === v && ps.chipOn]}><Text style={[ps.chipT, a.tipo === v && ps.chipTOn]}>{l}</Text></Pressable>)}
              </View>
              {[["agente", "Agente (ex.: ruído)"], ["intensidade", "Intensidade (ex.: 92 dB(A))"], ["tecnica", "Técnica (ex.: NHO-01)"], ["ca", "CA do EPI"]].map(([k, l]) => (
                <View key={k}><Text style={ps.lbl}>{l}</Text><TextInput testID={`func-ppp-agente-${i}-${k}`} value={a[k] || ""} onChangeText={(v) => setA(i, k, v)} style={ps.input} /></View>
              ))}
              {[["epc_eficaz", "EPC eficaz?"], ["epi_eficaz", "EPI eficaz?"]].map(([k, l]) => (
                <View key={k} style={ps.row}><Text style={[ps.p, { width: 96 }]}>{l}</Text>
                  {SN.map(([v, t]) => <Pressable key={String(v)} onPress={() => setA(i, k, v)} style={[ps.chip, a[k] === v && ps.chipOn]}><Text style={[ps.chipT, a[k] === v && ps.chipTOn]}>{t}</Text></Pressable>)}</View>
              ))}
              <Pressable onPress={() => setP({ ...p, agentes: p.agentes.filter((_: any, n: number) => n !== i) })} style={[ps.ghost, { alignSelf: "flex-start", borderColor: colors.error }]}><Text style={[ps.ghostT, { color: colors.error }]}>Remover agente</Text></Pressable>
            </View>
          ))}
          <Pressable testID="func-ppp-agente-novo" onPress={() => setP({ ...p, agentes: [...p.agentes, { tipo: "fisico", agente: "", epc_eficaz: null, epi_eficaz: null }] })} style={[ps.chip, { alignSelf: "flex-start" }]}><Text style={ps.chipT}>+ Agente</Text></Pressable>
          <Text style={ps.p}>Sem agentes, o PPP sai como “sem exposição registrada no laudo”. Os dados da empresa (CNAE e responsável técnico) ficam no cartão PPP da empresa.</Text>
          <View style={ps.row}>
            <Pressable testID="func-ppp-salvar" onPress={salvarP} disabled={busy} style={ps.btn}><Text style={ps.btnT}>Salvar PPP</Text></Pressable>
            <Pressable onPress={() => setP(null)} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
          </View>
        </View>
      )}
      {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="func-jp-msg">{msg.t}</Text> : null}
    </View>
  );
}

/** Dados da empresa que vão em todo PPP: CNAE, responsável pelos registros ambientais, laudo e representante legal. */
export function PppEmpresa({ eid, empresa, onChange }: { eid: string; empresa: any; onChange: () => void }) {
  const [f, setF] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const x = empresa?.ppp || {};
  const CAMPOS: [string, string][] = [["cnae", "CNAE"], ["laudo", "Laudo (ex.: LTCAT de 03/2026)"], ["resp_nome", "Responsável técnico (engenheiro ou médico do trabalho)"], ["resp_registro", "Registro (CREA/CRM)"],
    ["resp_nit", "NIT do responsável técnico"], ["repr_nome", "Representante legal da empresa"], ["repr_nit", "NIT do representante"]];
  const salvar = async () => {
    try { await api(`/folha/empresas/${eid}/ppp`, { method: "PUT", body: JSON.stringify(Object.fromEntries(CAMPOS.map(([k]) => [k, f[k]?.trim() || null]))) }); setF(null); setMsg("Dados do PPP salvos."); onChange(); }
    catch (e) { setMsg(msgErro(e)); }
  };
  return (
    <View style={ps.card} testID="ppp-empresa">
      <View style={ps.between}>
        <Text style={ps.h}>PPP da empresa</Text>
        {!f ? <Pressable testID="ppp-empresa-editar" onPress={() => setF(Object.fromEntries(CAMPOS.map(([k]) => [k, x[k] || ""])))} style={ps.chip}><Text style={ps.chipT}>{x.resp_nome ? "Alterar" : "Preencher"}</Text></Pressable> : null}
      </View>
      {!f ? <Text style={ps.p}>{x.resp_nome ? `Responsável técnico: ${x.resp_nome}${x.resp_registro ? ` (${x.resp_registro})` : ""} · CNAE ${x.cnae || "—"}` : "Preencha CNAE e responsável técnico uma vez; cada funcionário recebe o PPP pelo cadastro (Editar > PPP) e vê na Área do Funcionário."}</Text> : (<>
        {CAMPOS.map(([k, l]) => (<View key={k}><Text style={ps.lbl}>{l}</Text><TextInput testID={`ppp-empresa-${k}`} value={f[k]} onChangeText={(v) => setF({ ...f, [k]: v })} style={ps.input} /></View>))}
        <View style={ps.row}>
          <Pressable testID="ppp-empresa-salvar" onPress={salvar} style={ps.btn}><Text style={ps.btnT}>Salvar</Text></Pressable>
          <Pressable onPress={() => setF(null)} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
        </View>
      </>)}
      {msg ? <Text style={ps.p} testID="ppp-empresa-msg">{msg}</Text> : null}
    </View>
  );
}
