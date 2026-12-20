import { useCallback, useEffect, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { dm, ps } from "./estiloPonto";

/** Feriados que o espelho abona sozinho (nacionais + cidade/estado) e aviso de ponto esquecido. Salva junto com o local do ponto. */
export function FeriadosPonto({ eid, local, onSalvo }: { eid: string; local: any; onSalvo: () => void }) {
  const ano = new Date().getFullYear();
  const [lista, setLista] = useState<any[] | null>(null);
  const [aberto, setAberto] = useState(false);
  const [novo, setNovo] = useState({ data: "", nome: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { api<any>(`/folha/empresas/${eid}/ponto/feriados?ano=${ano}`).then((r) => setLista(r.feriados)).catch(() => setLista([])); }, [eid, ano]);
  useEffect(() => { load(); }, [load]);
  const salvar = async (mud: any, ok: string) => {
    setBusy(true); setMsg(null);
    try {
      await api(`/folha/empresas/${eid}/ponto/local`, { method: "PUT", body: JSON.stringify({ lat: local.lat ?? null, lng: local.lng ?? null, raio_m: local.raio_m || 200, endereco: local.endereco || null,
        tolerancia_min: local.tolerancia_min ?? 10, banco_horas: !!local.banco_horas, facultativos: !!local.facultativos, feriados_locais: local.feriados_locais || [], lembretes: local.lembretes ?? true, atraso_regra: local.atraso_regra || "desconto", ...mud }) });
      setMsg({ ok: true, t: ok }); onSalvo(); load(); return true;
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); return false; } finally { setBusy(false); }
  };
  const locais: any[] = local.feriados_locais || [];
  const adicionar = () => {
    const d = novo.data.trim();
    const iso = /^\d{2}\/\d{2}\/\d{4}$/.test(d) ? d.split("/").reverse().join("-") : null;
    const [dd, mm] = d.split("/").map(Number);
    if ((!/^\d{2}\/\d{2}$/.test(d) && !iso) || !(mm >= 1 && mm <= 12 && dd >= 1 && dd <= new Date(2024, mm, 0).getDate())) { setMsg({ ok: false, t: "Data como dd/mm (repete todo ano) ou dd/mm/aaaa (só naquele ano)." }); return; }
    if (novo.nome.trim().length < 2) { setMsg({ ok: false, t: "Dê um nome ao feriado." }); return; }
    salvar({ feriados_locais: [...locais, { data: iso || d, nome: novo.nome.trim() }] }, "Feriado incluído.").then((ok) => { if (ok) setNovo({ data: "", nome: "" }); });
  };
  const hoje = new Date().toLocaleDateString("sv-SE", { timeZone: "America/Sao_Paulo" });
  const proximos = (lista || []).filter((x) => x.data >= hoje).slice(0, 3);
  return (
    <View style={{ gap: spacing.xs }} testID="feriados-ponto">
      <View style={ps.between}>
        <Text style={[ps.p, { flex: 1 }]}>Feriados abonados sozinhos no espelho: {lista ? `${lista.length} em ${ano}` : "…"}{proximos.length ? ` · próximos: ${proximos.map((x) => `${dm(x.data)} ${x.nome}`).join(", ")}` : ""}</Text>
        <Pressable testID="feriados-abrir" onPress={() => setAberto(!aberto)} style={ps.chip}><Text style={ps.chipT}>{aberto ? "Fechar" : "Feriados e avisos"}</Text></Pressable>
      </View>
      {aberto ? (
        <View style={ps.card}>
          <View style={ps.row}>
            <Pressable testID="feriados-facultativos" disabled={busy} onPress={() => salvar({ facultativos: !local.facultativos }, local.facultativos ? "Carnaval e Corpus Christi voltam a ser dias normais." : "Carnaval e Corpus Christi como folga.")}
              style={[ps.chip, { flexShrink: 1, paddingVertical: spacing.xs }, local.facultativos && ps.chipOn]} accessibilityRole="switch" accessibilityState={{ checked: !!local.facultativos }}>
              <Text style={[ps.chipT, local.facultativos && ps.chipTOn]}>Folga no Carnaval e Corpus Christi</Text>
            </Pressable>
            <Pressable testID="feriados-lembretes" disabled={busy} onPress={() => salvar({ lembretes: !(local.lembretes ?? true) }, (local.lembretes ?? true) ? "Avisos de ponto esquecido desligados." : "Avisos de ponto esquecido ligados.")}
              style={[ps.chip, (local.lembretes ?? true) && ps.chipOn]} accessibilityRole="switch" accessibilityState={{ checked: local.lembretes ?? true }}>
              <Text style={[ps.chipT, (local.lembretes ?? true) && ps.chipTOn]}>Avisar ponto esquecido</Text>
            </Pressable>
          </View>
          <Text style={ps.p}>Com o aviso ligado, o funcionário recebe uma notificação quando passa da entrada (tolerância + 10 min) sem bater, ou da saída com o dia aberto. Feriado trabalhado conta como hora extra 100%.</Text>
          <Text style={ps.t}>Feriados da cidade e do estado</Text>
          {locais.map((x, i) => (
            <View key={`${x.data}-${i}`} style={ps.item}>
              <Text style={[ps.p, { flex: 1 }]}>{x.data.length === 5 ? `${x.data} (todo ano)` : x.data.split("-").reverse().join("/")} · {x.nome}</Text>
              <Pressable testID={`feriado-remover-${i}`} disabled={busy} onPress={() => salvar({ feriados_locais: locais.filter((_, n) => n !== i) }, "Feriado removido.")} style={ps.chip}><Text style={[ps.chipT, { color: colors.error }]}>Remover</Text></Pressable>
            </View>
          ))}
          <View style={ps.row}>
            <TextInput testID="feriado-data" value={novo.data} onChangeText={(v) => setNovo({ ...novo, data: v })} style={[ps.input, { width: 120 }]} placeholder="25/01" placeholderTextColor={colors.muted} keyboardType="numbers-and-punctuation" />
            <TextInput testID="feriado-nome" value={novo.nome} onChangeText={(v) => setNovo({ ...novo, nome: v })} style={[ps.input, { flex: 1, minWidth: 140 }]} placeholder="Nome do feriado" placeholderTextColor={colors.muted} />
          </View>
          <Pressable testID="feriado-adicionar" disabled={busy} onPress={adicionar} style={[ps.btn, { alignSelf: "flex-start" }]}><Text style={ps.btnT}>Incluir feriado</Text></Pressable>
          {lista?.length ? <Text style={ps.p} testID="feriados-lista">{ano}: {lista.map((x) => `${dm(x.data)} ${x.nome}`).join(" · ")}</Text> : null}
        </View>
      ) : null}
      {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="feriados-msg">{msg.t}</Text> : null}
    </View>
  );
}
