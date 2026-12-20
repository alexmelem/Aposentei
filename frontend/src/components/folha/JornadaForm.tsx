import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { dmyToIso, isoToDmy, ps, SEMANA } from "./estiloPonto";

const TIPOS: [string, string][] = [["semanal", "Dias fixos"], ["ciclo", "Escala (12x36, 6x1…)"], ["alternado", "Turnos alternados"]];
const PRESETS: [string, any][] = [
  ["12x36 dia", { trabalha: 1, folga: 1, entrada: "07:00", saida: "19:00", intervalo: 60 }],
  ["12x36 noite", { trabalha: 1, folga: 1, entrada: "19:00", saida: "07:00", intervalo: 60 }],
  ["6x1", { trabalha: 6, folga: 1, entrada: "08:00", saida: "16:20", intervalo: 60 }],
  ["4x2", { trabalha: 4, folga: 2, entrada: "07:00", saida: "19:00", intervalo: 60 }],
];

/** Texto curto da jornada para a lista. */
export function descreverJornada(j: any) {
  if (!j) return "08:00–17:00, seg a sex (padrão)";
  if (j.tipo === "ciclo") {
    const [eh, em] = j.entrada.split(":").map(Number), [sh, sm] = j.saida.split(":").map(Number);
    const dur = ((sh * 60 + sm - eh * 60 - em) + 1440) % 1440 || 1440;
    return `Escala ${j.trabalha === 1 && j.folga === 1 && dur === 720 ? "12x36" : `${j.trabalha}x${j.folga}`}: ${j.entrada}–${j.saida} desde ${isoToDmy(j.inicio)}`;
  }
  const dias = (j.dias || []).map((x: number) => SEMANA[x]).join(", ");
  if (j.tipo === "alternado") return `Turnos por semana: ${(j.turnos || []).map((t: any) => `${t.entrada}–${t.saida}`).join(" / ")} (${dias})`;
  return `${j.entrada}–${j.saida}, intervalo ${j.intervalo} min (${dias})`;
}

/** Editor da jornada: dias fixos, escala em ciclo (12x36, 6x1, 4x2, noturna) ou turnos que alternam por semana. */
export function JornadaForm({ j0, busy, onSalvar, onCancelar }: { j0: any; busy: boolean; onSalvar: (b: any) => void; onCancelar: () => void }) {
  const base = j0 || { entrada: "08:00", saida: "17:00", intervalo: 60, dias: [0, 1, 2, 3, 4] };
  const [j, setJ] = useState<any>({ tipo: "semanal", trabalha: 1, folga: 1, ...base, intervalo: String(base.intervalo ?? 60), inicio: isoToDmy(base.inicio) || new Date().toLocaleDateString("pt-BR"),
    turnos: (base.turnos?.length ? base.turnos : [{ entrada: "06:00", saida: "14:00", intervalo: 60 }, { entrada: "14:00", saida: "22:00", intervalo: 60 }]).map((t: any) => ({ ...t, intervalo: String(t.intervalo) })) });
  const [erro, setErro] = useState("");
  const campo = (obj: any, set: (v: any) => void, pre: string) => (
    <View style={ps.row}>
      {[["entrada", "Entrada"], ["saida", "Saída"], ["intervalo", "Pausa (min)"]].map(([k, l]) => (
        <View key={k} style={{ flex: 1, minWidth: 72 }}><Text style={ps.lbl} numberOfLines={1}>{l}</Text>
          <TextInput testID={`${pre}-${k}`} value={String(obj[k])} onChangeText={(v) => set({ ...obj, [k]: v })} style={ps.input} keyboardType="numbers-and-punctuation" /></View>
      ))}
    </View>
  );
  const salvar = () => {
    const inicio = dmyToIso(j.inicio || "");
    if (j.tipo !== "semanal" && !inicio) { setErro("Informe a data de início como dd/mm/aaaa."); return; }
    setErro("");
    onSalvar({ tipo: j.tipo, entrada: j.entrada, saida: j.saida, intervalo: Number(j.intervalo) || 0, dias: j.dias || [], inicio: j.tipo === "semanal" ? null : inicio,
      trabalha: j.tipo === "ciclo" ? Number(j.trabalha) || 1 : null, folga: j.tipo === "ciclo" ? Number(j.folga) || 1 : null,
      turnos: j.tipo === "alternado" ? j.turnos.map((t: any) => ({ ...t, intervalo: Number(t.intervalo) || 0 })) : [] });
  };
  const noturno = (t: any) => /^\d{2}:\d{2}$/.test(t.entrada) && /^\d{2}:\d{2}$/.test(t.saida) && t.saida <= t.entrada;
  return (
    <View style={ps.card} testID="jornada-form">
      <View style={ps.row}>
        {TIPOS.map(([k, l]) => (
          <Pressable key={k} testID={`jornada-tipo-${k}`} onPress={() => setJ({ ...j, tipo: k })} style={[ps.chip, j.tipo === k && ps.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: j.tipo === k }}>
            <Text style={[ps.chipT, j.tipo === k && ps.chipTOn]}>{l}</Text></Pressable>
        ))}
      </View>
      {j.tipo === "ciclo" ? (<>
        <View style={ps.row}>
          {PRESETS.map(([n, v]) => (
            <Pressable key={n} testID={`jornada-preset-${n.replace(/\s/g, "-")}`} onPress={() => setJ({ ...j, ...v, intervalo: String(v.intervalo) })} style={ps.chip}><Text style={ps.chipT}>{n}</Text></Pressable>
          ))}
        </View>
        <View style={ps.row}>
          <View style={{ width: 104 }}><Text style={ps.lbl}>Trabalha (dias)</Text><TextInput testID="jornada-trabalha" value={String(j.trabalha)} onChangeText={(v) => setJ({ ...j, trabalha: v.replace(/\D/g, "") })} style={ps.input} keyboardType="number-pad" /></View>
          <View style={{ width: 104 }}><Text style={ps.lbl}>Folga (dias)</Text><TextInput testID="jornada-folga" value={String(j.folga)} onChangeText={(v) => setJ({ ...j, folga: v.replace(/\D/g, "") })} style={ps.input} keyboardType="number-pad" /></View>
          <View style={{ width: 130 }}><Text style={ps.lbl}>1º dia trabalhado</Text><TextInput testID="jornada-inicio" value={j.inicio} onChangeText={(v) => setJ({ ...j, inicio: v })} style={ps.input} keyboardType="numbers-and-punctuation" placeholder="dd/mm/aaaa" placeholderTextColor={colors.muted} /></View>
        </View>
        {campo(j, setJ, "jornada")}
        {noturno(j) ? <Text style={ps.p}>Turno noturno: a saída cai no dia seguinte e as batidas da madrugada contam no turno que começou na véspera.</Text> : null}
        <Text style={ps.p}>Na escala, domingo trabalhado é dia normal; feriado trabalhado conta em dobro (Súmula 444 do TST).</Text>
      </>) : j.tipo === "alternado" ? (<>
        <View style={{ width: 160 }}><Text style={ps.lbl}>Semana do 1º turno</Text><TextInput testID="jornada-inicio" value={j.inicio} onChangeText={(v) => setJ({ ...j, inicio: v })} style={ps.input} keyboardType="numbers-and-punctuation" placeholder="dd/mm/aaaa" placeholderTextColor={colors.muted} /></View>
        {j.turnos.map((t: any, i: number) => (
          <View key={i} style={{ gap: 4 }}>
            <View style={ps.between}><Text style={ps.t}>Turno {i + 1}{i === 0 ? " (semana inicial)" : ""}</Text>
              {j.turnos.length > 2 ? <Pressable testID={`jornada-turno-${i}-remover`} onPress={() => setJ({ ...j, turnos: j.turnos.filter((_: any, n: number) => n !== i) })} style={ps.chip}><Text style={[ps.chipT, { color: colors.error }]}>Remover</Text></Pressable> : null}</View>
            {campo(t, (v) => setJ({ ...j, turnos: j.turnos.map((x: any, n: number) => (n === i ? v : x)) }), `jornada-turno-${i}`)}
          </View>
        ))}
        {j.turnos.length < 4 ? <Pressable testID="jornada-turno-novo" onPress={() => setJ({ ...j, turnos: [...j.turnos, { entrada: "22:00", saida: "06:00", intervalo: "60" }] })} style={[ps.chip, { alignSelf: "flex-start" }]}><Text style={ps.chipT}>+ Turno</Text></Pressable> : null}
        <Text style={ps.p}>O turno troca a cada semana, na ordem acima, nos dias marcados abaixo.</Text>
      </>) : campo(j, setJ, "jornada")}
      {j.tipo !== "ciclo" ? (
        <View style={ps.row}>
          {SEMANA.map((n, i) => { const on = (j.dias || []).includes(i); return (
            <Pressable key={n} testID={`func-jornada-dia-${i}`} onPress={() => setJ({ ...j, dias: on ? j.dias.filter((x: number) => x !== i) : [...(j.dias || []), i] })} style={[ps.chip, on && ps.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
              <Text style={[ps.chipT, on && ps.chipTOn]}>{n}</Text></Pressable>); })}
        </View>
      ) : null}
      {erro ? <Text style={ps.err}>{erro}</Text> : null}
      <View style={[ps.row, { marginTop: spacing.xs }]}>
        <Pressable testID="func-jornada-salvar" onPress={salvar} disabled={busy} style={ps.btn}><Text style={ps.btnT}>Salvar jornada</Text></Pressable>
        <Pressable onPress={onCancelar} style={ps.ghost}><Text style={ps.ghostT}>Cancelar</Text></Pressable>
      </View>
    </View>
  );
}
