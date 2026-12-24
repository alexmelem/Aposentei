import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, Share, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { PrimaryButton } from "@/src/components/PrimaryButton";

const ERR: Record<string, string> = {
  codigo_invalido: "O código precisa ter de 3 a 20 letras ou números.",
  data_invalida: "Use datas no formato DD/MM/AAAA (fim depois do início).",
  codigo_ja_existe: "Este código já existe. Escolha outro.",
  campos_obrigatorios: "Escolha o serviço e informe o último dia e os dias de acesso.",
  servico_invalido: "Escolha um serviço da lista.",
};
const toIso = (d: string) => { const m = d.trim().match(/^(\d{2})\/(\d{2})\/(\d{4})$/); return m ? `${m[3]}-${m[2]}-${m[1]}` : d.trim() ? "x" : ""; };
const toBr = (d?: string) => (d ? d.split("-").reverse().join("/") : "");
const maskDate = (v: string) => { const n = v.replace(/\D/g, "").slice(0, 8); return [n.slice(0, 2), n.slice(2, 4), n.slice(4)].filter(Boolean).join("/"); };
const errMsg = (e: any) => { const k = String(e?.message || ""); const f = Object.keys(ERR).find((x) => k.includes(x)); return f ? ERR[f] : "Não foi possível salvar. Tente de novo."; };

/** Campanhas de marketing: um serviço completo grátis, por link ou código, até uma data e por alguns dias de acesso. */
export function CampanhasPanel({ bottom }: { bottom: number }) {
  const [d, setD] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [f, setF] = useState({ code: "", nome: "", slug: "", inicio: "", fim: "", dias: "7", vagas: "" });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => { setLoading(true); try { setD(await api("/admin/campanhas")); } catch {} finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const set = (k: keyof typeof f, v: string) => { setError(null); setF({ ...f, [k]: v }); };
  const link = (code: string) => `${API_URL}/campanha/${code}`;

  const criar = async () => {
    const ini = toIso(f.inicio), fim = toIso(f.fim);
    if (ini === "x" || fim === "x" || !fim) return setError(ERR.data_invalida);
    setSaving(true);
    try {
      await api("/admin/campanhas", { method: "POST", body: JSON.stringify({ code: f.code, nome: f.nome || f.code, slug: f.slug, inicio: ini || null, fim, dias_acesso: Number(f.dias), vagas: f.vagas ? Number(f.vagas) : null }) });
      setF({ code: "", nome: "", slug: "", inicio: "", fim: "", dias: "7", vagas: "" }); load();
    } catch (e) { setError(errMsg(e)); } finally { setSaving(false); }
  };
  const patch = async (code: string, body: any) => { try { await api(`/admin/campanhas/${code}`, { method: "PATCH", body: JSON.stringify(body) }); load(); } catch (e) { setError(errMsg(e)); } };

  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: bottom + spacing.xl }} keyboardShouldPersistTaps="handled"
      refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.brandPrimary} />}><Blocos>
      <View style={s.card} testID="camp-form">
        <Text style={s.title}>Nova campanha grátis</Text>
        <Text style={s.hint}>Quem entra pelo link ou digita o código ganha o serviço escolhido grátis pelos dias de acesso. Vale uma vez por CPF, até o último dia ou até acabarem as vagas.</Text>
        <TextInput testID="camp-code" style={s.input} value={f.code} onChangeText={(v) => set("code", v.toUpperCase().replace(/[^A-Z0-9]/g, ""))} placeholder="Código (ex.: FEIRA2027)" placeholderTextColor={colors.muted} autoCapitalize="characters" maxLength={20} />
        <TextInput testID="camp-nome" style={s.input} value={f.nome} onChangeText={(v) => set("nome", v)} placeholder="Nome da campanha (aparece para o cliente)" placeholderTextColor={colors.muted} maxLength={120} />
        <Text style={s.label}>Serviço liberado</Text>
        <View style={s.chips}>
          {(d?.servicos || []).map((x: any) => (
            <Pressable key={x.slug} onPress={() => set("slug", x.slug)} style={[s.chip, f.slug === x.slug && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: f.slug === x.slug }} testID={`camp-servico-${x.slug}`}>
              <Text style={[s.chipT, f.slug === x.slug && { color: colors.onBrandPrimary }]} numberOfLines={2}>{x.nome}</Text>
            </Pressable>
          ))}
        </View>
        <View style={s.row}>
          <TextInput testID="camp-inicio" style={[s.input, { flex: 1 }]} value={f.inicio} onChangeText={(v) => set("inicio", maskDate(v))} placeholder="Início (hoje)" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={10} />
          <TextInput testID="camp-fim" style={[s.input, { flex: 1 }]} value={f.fim} onChangeText={(v) => set("fim", maskDate(v))} placeholder="Último dia" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={10} />
        </View>
        <View style={s.row}>
          <TextInput testID="camp-dias" style={[s.input, { flex: 1 }]} value={f.dias} onChangeText={(v) => set("dias", v.replace(/\D/g, ""))} placeholder="Dias de acesso" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={3} />
          <TextInput testID="camp-vagas" style={[s.input, { flex: 1 }]} value={f.vagas} onChangeText={(v) => set("vagas", v.replace(/\D/g, ""))} placeholder="Vagas (sem limite)" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={7} />
        </View>
        {error ? <Text style={s.err} testID="camp-error">{error}</Text> : null}
        <PrimaryButton testID="camp-criar" title={saving ? "Salvando..." : "Criar campanha"} onPress={criar} disabled={saving || !f.code || !f.slug || !f.fim || !f.dias} />
      </View>
      {!d && loading ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {d && !d.campanhas.length ? <Text style={s.hint}>Nenhuma campanha criada ainda.</Text> : null}
      {(d?.campanhas || []).map((c: any) => (
        <View key={c.code} style={s.card} testID={`camp-item-${c.code}`}>
          <View style={s.row}>
            <MaterialCommunityIcons name="bullhorn-outline" size={28} color={c.active ? colors.success : colors.muted} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={s.code}>{c.code}</Text>
              <Text style={s.line}>{c.nome} · {c.servico_nome}</Text>
              <Text style={s.line}>De {toBr(c.inicio)} até {toBr(c.fim)} · {c.dias_acesso} dias de acesso</Text>
              <Text style={s.line}>{c.usados} resgate(s){c.vagas ? ` de ${c.vagas} vagas` : ""}</Text>
            </View>
            <Switch value={!!c.active} onValueChange={(v) => patch(c.code, { active: v })} trackColor={{ true: colors.success, false: colors.border }} testID={`camp-toggle-${c.code}`} />
          </View>
          <Pressable onPress={() => Share.share({ message: `${c.nome}: use grátis em ${link(c.code)} (código ${c.code})` })} style={s.link} accessibilityRole="button" testID={`camp-link-${c.code}`}>
            <Text style={s.linkText}>Compartilhar link: {link(c.code)}</Text>
          </Pressable>
        </View>
      ))}
    </Blocos></ScrollView>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.md, gap: spacing.sm, borderWidth: 1, borderColor: colors.border },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  hint: { fontSize: fontSize.sm, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  input: { minWidth: 0, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, minHeight: 52, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, maxWidth: "100%", paddingHorizontal: spacing.sm, paddingVertical: 6, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  code: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, letterSpacing: 1 },
  line: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
  link: { minHeight: 44, justifyContent: "center" },
  linkText: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.sm },
});
