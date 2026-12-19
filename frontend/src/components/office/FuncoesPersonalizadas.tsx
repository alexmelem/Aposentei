import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { SO_SEM_APOIO } from "@/src/utils/areasFuncao";

const PAPEIS: [string, string][] = [["apoio", "Apoio"], ["advogado", "Advogado"], ["contabil", "Contábil"], ["compliance", "Compliance"]];

/** Dono: funções com nome próprio (Recepção, Financeiro…), cada uma com perfil base, serviços liberados e as pessoas da equipe nela. */
export function FuncoesPersonalizadas({ areas, lista, onMudou }: { areas: { id: string; nome: string }[]; lista: any[]; onMudou: () => void }) {
  const [form, setForm] = useState<any>(null);
  const [membros, setMembros] = useState<any[]>([]);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const carregar = useCallback(() => { api<any>("/office/members").then((r) => setMembros((r.members || []).filter((m: any) => m.role !== "proprietario" && m.status !== "inativo"))).catch(() => setMembros([])); }, []);
  useEffect(() => { carregar(); }, [carregar]);
  const run = async (f: () => Promise<string>) => { setBusy(true); setMsg(null); try { setMsg({ ok: true, t: await f() }); onMudou(); carregar(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); } };
  const visiveis = (papel: string) => areas.filter((a) => papel !== "apoio" || !SO_SEM_APOIO.includes(a.id));
  const salvar = () => run(async () => {
    const b = { nome: form.nome, papel: form.papel, areas: form.areas.filter((x: string) => visiveis(form.papel).some((a) => a.id === x)) };
    await api(`/office/funcoes-personalizadas${form.id ? `/${form.id}` : ""}`, { method: form.id ? "PUT" : "POST", body: JSON.stringify(b) });
    setForm(null); return `Função ${b.nome} salva.`;
  });
  const atribuir = (email: string, funcao_id: string | null) => run(async () => {
    await api(`/office/members/${encodeURIComponent(email)}/funcao`, { method: "PUT", body: JSON.stringify({ funcao_id }) });
    return funcao_id ? "Pessoa colocada na função." : "Pessoa voltou à função pronta.";
  });
  return (
    <View style={s.card} testID="funcoes-personalizadas">
      <Text style={s.h}>Funções com nome próprio</Text>
      <Text style={s.p}>Crie funções como Recepção ou Financeiro, escolha os serviços e coloque as pessoas da equipe nelas.</Text>
      {lista.map((f) => (
        <View key={f.id} style={s.item} testID={`fc-${f.id}`}>
          <Text style={s.t}>{f.nome}</Text>
          <Text style={s.p}>Perfil base {PAPEIS.find(([k]) => k === f.papel)?.[1]} · {f.areas.length ? f.areas.map((x: string) => areas.find((a) => a.id === x)?.nome).join(", ") : "só clientes e casos"}</Text>
          <View style={s.row}>
            {membros.map((m) => { const on = m.funcao_id === f.id; return (
              <Pressable key={m.email} testID={`fc-${f.id}-membro-${m.email}`} disabled={busy} onPress={() => atribuir(m.email, on ? null : f.id)} style={[s.chip, on && s.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
                <Text style={[s.chipT, on && s.chipTOn]} numberOfLines={1}>{on ? "✓ " : ""}{m.email}</Text>
              </Pressable>); })}
          </View>
          {!membros.length ? <Text style={s.p}>Adicione pessoas à equipe para colocá-las nesta função.</Text> : null}
          <View style={s.row}>
            <Pressable testID={`fc-${f.id}-editar`} onPress={() => setForm({ ...f })} style={s.lk}><Text style={s.link}>Editar</Text></Pressable>
            <Pressable testID={`fc-${f.id}-remover`} disabled={busy} onPress={() => run(async () => { await api(`/office/funcoes-personalizadas/${f.id}`, { method: "DELETE" }); return "Função removida. As pessoas voltaram à função pronta."; })} style={s.lk}><Text style={[s.link, { color: colors.error }]}>Remover</Text></Pressable>
          </View>
        </View>
      ))}
      {form ? (
        <View style={[s.item, { gap: spacing.sm }]} testID="fc-form">
          <TextInput testID="fc-nome" value={form.nome} onChangeText={(v) => setForm({ ...form, nome: v })} placeholder="Nome da função (ex.: Recepção)" placeholderTextColor={colors.muted} style={s.input} maxLength={40} />
          <Text style={s.lbl}>Perfil base</Text>
          <View style={s.row}>{PAPEIS.map(([k, t]) => <Pressable key={k} testID={`fc-papel-${k}`} onPress={() => setForm({ ...form, papel: k })} style={[s.chip, form.papel === k && s.chipOn]}><Text style={[s.chipT, form.papel === k && s.chipTOn]}>{t}</Text></Pressable>)}</View>
          <Text style={s.lbl}>Serviços liberados</Text>
          <View style={s.row}>{visiveis(form.papel).map((a) => { const on = form.areas.includes(a.id); return (
            <Pressable key={a.id} testID={`fc-area-${a.id}`} onPress={() => setForm({ ...form, areas: on ? form.areas.filter((x: string) => x !== a.id) : [...form.areas, a.id] })} style={[s.chip, on && s.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
              <Text style={[s.chipT, on && s.chipTOn]}>{on ? "✓ " : ""}{a.nome}</Text>
            </Pressable>); })}</View>
          <Pressable testID="fc-salvar" disabled={busy || (form.nome || "").trim().length < 2} onPress={salvar} style={[s.bt, (form.nome || "").trim().length < 2 && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.btT}>Salvar função</Text></Pressable>
          <Pressable onPress={() => setForm(null)} style={s.lk}><Text style={s.link}>Cancelar</Text></Pressable>
        </View>
      ) : <Pressable testID="fc-nova" onPress={() => { setMsg(null); setForm({ nome: "", papel: "apoio", areas: ["agenda"] }); }} style={s.bt} accessibilityRole="button"><Text style={s.btT}>+ Nova função</Text></Pressable>}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="fc-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, maxWidth: "100%", justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  chipTOn: { color: colors.onBrandPrimary },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
  lk: { minHeight: 44, justifyContent: "center", paddingRight: spacing.md },
  link: { color: colors.brandPrimary, fontWeight: "800" },
});
