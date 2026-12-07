import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",")}`;

/** Custo da IA por perfil contra o que o perfil paga: acima de 30%, a equipe vê a sugestão de novos preços e pode aplicar. */
export function MargemIA() {
  const [d, setD] = useState<any>(null);
  const [resp, setResp] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>("/admin/ia/margem").then(setD).catch(() => setD(false)); }, []);
  useFocusEffect(load);
  const aplicar = async (p: any) => {
    setMsg(null);
    const mensal = Object.fromEntries(p.planos.filter((x: any) => x.mensal_sugerido).map((x: any) => [x.plano, x.mensal_sugerido]));
    try { await api<any>("/admin/ia/margem/aplicar", { method: "POST", body: JSON.stringify({ perfil: p.perfil, mensal, responsavel: resp }) }); setMsg({ ok: true, t: `Novos preços de ${p.nome} aplicados para novas contratações e renovações.` }); load(); }
    catch (e: any) { let t = "Não foi possível aplicar."; try { t = JSON.parse(e.message)[0]?.msg ? "Informe o responsável (mínimo 3 letras)." : JSON.parse(e.message).texto || t; } catch {} setMsg({ ok: false, t }); }
  };
  const aplicarPf = async (p: any, tipo: "preco" | "creditos") => {
    setMsg(null);
    try {
      if (tipo === "preco") await api<any>("/admin/ia/margem/aplicar", { method: "POST", body: JSON.stringify({ perfil: "consumidor", mensal: { [p.plano]: p.mensal_sugerido }, responsavel: resp }) });
      else await api<any>("/admin/ia/margem/creditos", { method: "POST", body: JSON.stringify({ plano: p.plano, creditos: p.creditos_sugeridos, responsavel: resp }) });
      setMsg({ ok: true, t: tipo === "preco" ? `Novo preço de ${p.nome} aplicado.` : `Créditos de ${p.nome} ajustados.` }); load();
    } catch { setMsg({ ok: false, t: "Informe o responsável (mínimo 3 letras) e tente de novo." }); }
  };
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!d) return null;
  return (
    <View style={s.card} testID="qia-margem">
      <Text style={s.t}>Custo da IA × o que cada perfil paga (30 dias)</Text>
      <Text style={s.p}>Se a IA passar de {d.limite_pct}% do que o perfil paga no mês, sugerimos novos preços das assinaturas.</Text>
      {d.perfis.map((p: any) => (
        <View key={p.perfil} style={[s.linha, p.acima && { borderColor: colors.warning }]} testID={`qia-margem-${p.perfil}`}>
          <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{p.nome}: IA {brl(p.custo_ia)} · paga {brl(p.receita_mes)}{p.pct != null ? ` · ${p.pct}%` : ""}</Text>
          <Text style={[s.p, p.acima && { color: colors.warning, fontWeight: "700" }]}>{p.aviso}</Text>
          {p.acima ? (<>
            {p.planos.map((x: any) => <Text key={x.plano} style={s.p}>• {x.nome}: {brl(x.mensal_atual)} → {x.mensal_sugerido ? brl(x.mensal_sugerido) : "sem mudança"} por mês</Text>)}
            <TextInput testID={`qia-margem-${p.perfil}-resp`} value={resp} onChangeText={setResp} placeholder="Responsável pela mudança" placeholderTextColor={colors.muted} style={s.input} />
            <Pressable testID={`qia-margem-${p.perfil}-aplicar`} onPress={() => aplicar(p)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Aplicar novos preços</Text></Pressable>
          </>) : null}
        </View>
      ))}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="qia-margem-msg">{msg.t}</Text> : null}
      <Text style={s.t}>Revisão das assinaturas do cliente</Text>
      <Text style={s.p}>Compara o gasto real de IA de quem assina com o que o plano paga. A sugestão aparece depois de 1 mês de uso real.</Text>
      {(d.planos_consumidor || []).map((p: any) => (
        <View key={p.plano} style={[s.linha, p.acima && p.maduro && { borderColor: colors.warning }]} testID={`qia-pf-${p.plano}`}>
          <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{p.nome}: {p.assinantes} assinante(s) · {brl(p.mensal)}/mês · {p.creditos} créditos</Text>
          <Text style={s.p}>IA {brl(p.custo_ia)} · paga {brl(p.receita_mes)}{p.pct != null ? ` · ${p.pct}%` : ""}</Text>
          <Text style={[s.p, p.acima && p.maduro && { color: colors.warning, fontWeight: "700" }]}>{p.aviso}</Text>
          {p.mensal_sugerido ? (<>
            <Text style={s.p}>Sugestão: preço {brl(p.mensal_sugerido)}/mês ou {p.creditos_sugeridos} créditos por mês.</Text>
            <TextInput testID={`qia-pf-${p.plano}-resp`} value={resp} onChangeText={setResp} placeholder="Responsável pela mudança" placeholderTextColor={colors.muted} style={s.input} />
            <Pressable testID={`qia-pf-${p.plano}-preco`} onPress={() => aplicarPf(p, "preco")} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Aplicar novo preço</Text></Pressable>
            <Pressable testID={`qia-pf-${p.plano}-creditos`} onPress={() => aplicarPf(p, "creditos")} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Ajustar os créditos</Text></Pressable>
          </>) : null}
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  linha: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 44, color: colors.onSurface, fontSize: fontSize.sm },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
