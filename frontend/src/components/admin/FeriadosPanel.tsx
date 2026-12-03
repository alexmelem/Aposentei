import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Feriados estaduais e das capitais carregados, com fonte e conferência por UF/capital. */
export function FeriadosPanel() {
  const [d, setD] = useState<any>(null);
  const [uf, setUf] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const load = (u: string | null) => api<any>(`/admin/normas/feriados${u ? `?uf=${u}` : ""}`).then(setD).catch(() => setD({ itens: [], ufs: [], pendentes: 0 }));
  useEffect(() => { load(uf); }, [uf]);
  const conferir = async (u: string, municipio?: string) => {
    setBusy(municipio || u);
    try { await api("/admin/normas/feriados/conferir", { method: "POST", body: JSON.stringify({ uf: u, municipio: municipio || null, ano: Number(ano) }) }); await load(uf); }
    finally { setBusy(null); }
  };
  const ano = String(new Date().getFullYear());
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const grupos: Record<string, any[]> = {};
  d.itens.filter((f: any) => !uf || f.data.startsWith(ano)).forEach((f: any) => { const k = f.municipio ? `${f.municipio} (${f.uf})` : `Estado ${f.uf}`; (grupos[k] = grupos[k] || []).push(f); });
  return (
    <View style={s.card} testID="feriados-panel">
      <Text style={s.t}>Feriados estaduais e das capitais</Text>
      <Text style={s.small}>{d.pendentes} item(ns) aguardando conferência no diário oficial. Toque numa UF para ver os de {ano}.</Text>
      <View style={s.wrap}>{(d.ufs || []).map((u: string) => (
        <Pressable key={u} testID={`feriados-uf-${u}`} onPress={() => setUf(uf === u ? null : u)} style={[s.chip, uf === u && s.chipOn]}>
          <Text style={[s.chipT, uf === u && { color: colors.onBrandPrimary }]}>{u}</Text>
        </Pressable>
      ))}</View>
      {uf ? Object.entries(grupos).map(([k, itens]) => {
        const pend = itens.some((f) => f.conferencia === "pendente");
        return (
          <View key={k} style={{ gap: 2 }}>
            <Text style={s.label}>{k} · {pend ? "Pendente de conferência" : "Conferido"}</Text>
            {itens.map((f) => <Text key={f.data + f.nome} style={s.small}>{f.data.split("-").reverse().join("/")} · {f.nome} — {f.fonte}</Text>)}
            {pend ? <Pressable testID={`feriados-conferir-${k}`} style={s.outline} disabled={!!busy} onPress={() => conferir(itens[0].uf, itens[0].municipio || undefined)}>
              {busy === (itens[0].municipio || itens[0].uf) ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.outlineT}>Marcar como conferido</Text>}
            </Pressable> : null}
          </View>
        );
      }) : null}
      {uf ? (d.sem_carga || []).filter((x: any) => x.uf === uf).map((x: any) => <Text key={x.municipio} style={s.small}>{x.motivo}</Text>) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: fontSize.sm, color: colors.muted },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, minWidth: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
