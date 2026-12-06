import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

// "8.475,55" e "8475,55" → 8475.55; "8475.55" (ponto decimal) também
const num = (v: string) => { const t = String(v).trim(); return Number(t.includes(",") || /^\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, "").replace(",", ".") : t); };
const brl = (v: number) => v.toLocaleString("pt-BR", { minimumFractionDigits: 2 });
const CAMPOS: [string, string, string][] = [["inicio", "Vale a partir de (AAAA-MM)", "2027-01"], ["norma", "Portaria (número e data)", "Portaria Interministerial MPS/MF nº ..."],
  ["sm", "Salário mínimo", "0,00"], ["f1", "Fim da 1ª faixa (7,5%)", "0,00"], ["f2", "Fim da 2ª faixa (9%)", "0,00"], ["f3", "Fim da 3ª faixa (12%)", "0,00"], ["teto", "Teto (14%)", "0,00"]];

/** Portaria anual do INSS: a equipe cadastra e os valores valem na hora nos motores e no simulador. */
export function PortariaPanel() {
  const [d, setD] = useState<any>(null);
  const [f, setF] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/admin/portarias").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);

  const [conf, setConf] = useState<string | null>(null);
  const retirar = async (inicio: string) => {
    if (conf !== inicio) { setConf(inicio); return; }  // segundo toque confirma
    setConf(null); setBusy(true); setMsg(null);
    try { await api<any>(`/admin/portarias/${inicio}/retirar`, { method: "POST" }); setMsg({ ok: true, t: `Portaria de ${inicio} retirada. Voltou a valer a tabela anterior.` }); load(); }
    catch (e: any) { setMsg({ ok: false, t: msgErro(e, "Não foi possível retirar.") }); } finally { setBusy(false); }
  };

  const salvar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/admin/portarias", { method: "POST", body: JSON.stringify({ inicio: f.inicio, norma: f.norma, sm: num(f.sm), faixas: [num(f.f1), num(f.f2), num(f.f3)], teto: num(f.teto) }) });
      setMsg({ ok: true, t: `Portaria salva e valendo agora (base ${r.versao}).` }); setF({}); load();
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg({ ok: false, t: m.includes("faixas_fora_de_ordem") ? "Confira os valores: salário mínimo ≤ 1ª faixa < 2ª < 3ª < teto." : msgErro(e, "Não foi possível salvar. Confira os campos.") });
    } finally { setBusy(false); }
  };

  return (
    <View style={s.card} testID="portaria-panel">
      <Text style={s.h}>Portaria anual do INSS</Text>
      {d?.falta_ano_atual ? <Text testID="portaria-falta" style={[s.small, { color: colors.error, fontWeight: "700" }]}>A portaria de {d.ano} ainda não foi cadastrada: os cálculos do ano usam a tabela anterior.</Text> : null}
      <Text style={s.small}>Salário mínimo, faixas e teto da contribuição. Ao salvar, os valores passam a valer na hora em todos os cálculos.</Text>
      {d === null ? <ActivityIndicator color={colors.brandPrimary} /> : d === false ? <Text style={s.small}>Não foi possível carregar.</Text> : (
        <View style={{ gap: spacing.xs }} testID="portaria-tabelas">
          {[...d.tabelas].reverse().slice(0, 4).map((t: any) => (
            <Text key={t.inicio} style={s.small}><Text style={s.b}>{t.inicio}</Text> · mínimo {brl(t.sm || 0)} · faixas {t.faixas.slice(0, -1).map(brl).join(" / ")} · teto {brl(t.teto)} — {t.norma}</Text>
          ))}
        </View>
      )}
      {(d?.cadastradas || []).map((i: string) => (
        <Pressable key={i} testID={`portaria-retirar-${i}`} disabled={busy} onPress={() => retirar(i)} style={s.out} accessibilityRole="button">
          <Text style={s.outT}>{conf === i ? `Confirmar: retirar a portaria de ${i}` : `Retirar a portaria cadastrada de ${i}`}</Text>
        </Pressable>
      ))}
      <Text style={s.t}>Cadastrar portaria nova</Text>
      <View style={s.grade}>
        {CAMPOS.map(([k, r, ph]) => (
          <View key={k} style={[s.campo, k === "norma" && { flexBasis: "100%" }]}>
            <Text style={s.rot}>{r}</Text>
            <TextInput testID={`portaria-${k}`} value={f[k] || ""} onChangeText={(v) => setF((x) => ({ ...x, [k]: v }))} placeholder={ph} placeholderTextColor={colors.muted}
              keyboardType={["inicio", "norma"].includes(k) ? "default" : "decimal-pad"} style={s.inp} />
          </View>
        ))}
      </View>
      <Pressable testID="portaria-salvar" disabled={busy || CAMPOS.some(([k]) => !f[k])} onPress={salvar} style={[s.btn, (busy || CAMPOS.some(([k]) => !f[k])) && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar e aplicar agora</Text>}
      </Pressable>
      {msg ? <Text testID="portaria-msg" style={[s.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
      {d?.historico?.length ? <Text style={s.small}>Última alteração: {d.historico[0].inicio} por {d.historico[0].por}{d.historico[0].status !== "vigente" ? ` (${d.historico[0].status})` : ""}.</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  b: { fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  campo: { gap: 4, flexGrow: 1, flexBasis: 140, minWidth: 130, justifyContent: "flex-end" },
  out: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  outT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  rot: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  inp: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
