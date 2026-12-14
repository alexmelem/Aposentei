import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Recolhivel } from "./Recolhivel";

/** Regras de aposentadoria: o que foi cumprido em cada requisito, e as regras inaplicáveis com o motivo. */
export function RegrasTabela({ url, testID }: { url: string; testID: string }) {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api<any>(url).then(setD).catch(() => setD({})); }, [url]);
  const ra: any[] = d?.regras_analise || [];
  if (d?.falta_sexo || d?.falta_deficiencia) return <PerfilRegras url={url} pedeSexo={!!d.falta_sexo} onPronto={setD} testID={testID} />;
  if (!ra.length) return null;
  const ina: any[] = d?.inaplicaveis || [];
  const ok = ra.filter((x) => x.cumpre).length;
  return (
    <Recolhivel titulo={`Regras de aposentadoria (${ok} de ${ra.length} cumpridas)`} resumo={`${ra.length + ina.length} regras analisadas, ${ina.length} inaplicáveis`} testID={testID}>
      {ra.map((x, i) => (
        <View key={i} style={s.card} testID={`${testID}-regra-${i}`}>
          <View style={s.top}>
            <Text style={s.nome}>{x.regra}</Text>
            <Text style={[s.pill, { backgroundColor: x.cumpre ? colors.success : colors.warning }]}>{x.cumpre ? "Cumpre hoje" : "Falta"}</Text>
          </View>
          {x.artigo ? <Text style={s.small}>{x.artigo}</Text> : null}
          {!x.cumpre && x.quando ? <Text style={s.small}>{x.quando}</Text> : null}
          {(x.itens || []).map((it: any, j: number) => (
            <View key={j} style={{ gap: 2 }}>
              <Text style={s.small}><Text style={{ fontWeight: "800" }}>{it.ok ? "✓" : "!"} {it.rotulo}</Text>: {it.tem} / {it.precisa}{!it.ok && it.falta ? ` · faltam ${it.falta}` : ""}</Text>
              <View style={s.trilho}><View style={[s.barra, { width: `${Math.max(4, Math.min(100, it.pct ?? (it.ok ? 100 : 50)))}%`, backgroundColor: it.ok ? colors.success : colors.warning }]} /></View>
            </View>
          ))}
        </View>
      ))}
      {ina.length ? <Text style={s.h}>Inaplicáveis</Text> : null}
      {ina.map((x, i) => <Text key={i} style={s.small}>• <Text style={{ fontWeight: "800" }}>{x.nome}</Text> ({x.fundamento}): {x.motivo}</Text>)}
    </Recolhivel>
  );
}

/** Antes das regras: sexo (idades diferentes) e deficiência, com o início e o grau (LC 142/2013). */
function PerfilRegras({ url, pedeSexo, onPronto, testID }: { url: string; pedeSexo: boolean; onPronto: (d: any) => void; testID: string }) {
  const [sexo, setSexo] = useState<"F" | "M" | null>(null);
  const [tem, setTem] = useState<boolean | null>(null);
  const [desde, setDesde] = useState("");
  const [grau, setGrau] = useState<"leve" | "moderada" | "grave">("leve");
  const [err, setErr] = useState("");
  const pronto = (!pedeSexo || sexo) && tem !== null && (!tem || /^(0[1-9]|1[0-2])\/(19|20)\d{2}$/.test(desde));
  const enviar = () => api<any>(url.replace(/\/regras$/, "/sexo"), { method: "POST", body: JSON.stringify({ ...(sexo ? { sexo } : {}), deficiencia: tem, ...(tem ? { deficiencia_desde: desde, grau } : {}) }) })
    .then(onPronto).catch((e: any) => setErr(e?.message || "Confira os dados."));
  const Opc = ({ on, t, onPress, id }: { on: boolean; t: string; onPress: () => void; id: string }) => (
    <Pressable onPress={onPress} style={[s.opc, on && s.opcOn]} testID={`${testID}-${id}`} accessibilityRole="button" accessibilityState={{ selected: on }}>
      <Text style={[s.opcT, on && { color: colors.onBrandPrimary }]}>{t}</Text>
    </Pressable>
  );
  return (
    <View style={s.card} testID={`${testID}-perfil`}>
      <Text style={s.nome}>Para mostrar as regras de aposentadoria, responda</Text>
      {pedeSexo ? (<>
        <Text style={s.small}>Sexo (as idades e os tempos exigidos são diferentes):</Text>
        <View style={s.linha}><Opc on={sexo === "F"} t="Mulher" onPress={() => setSexo("F")} id="sexo-F" /><Opc on={sexo === "M"} t="Homem" onPress={() => setSexo("M")} id="sexo-M" /></View>
      </>) : null}
      <Text style={s.small}>Tem alguma deficiência (física, visual, auditiva, intelectual ou mental)?</Text>
      <View style={s.linha}><Opc on={tem === true} t="Sim" onPress={() => setTem(true)} id="def-sim" /><Opc on={tem === false} t="Não" onPress={() => setTem(false)} id="def-nao" /></View>
      {tem ? (<>
        <Text style={s.small}>Desde quando (mês/ano)? O tempo com deficiência reduz a idade ou o tempo exigido.</Text>
        <TextInput value={desde} onChangeText={(v) => setDesde(v.replace(/[^\d]/g, "").slice(0, 6).replace(/^(\d{2})(\d)/, "$1/$2"))} placeholder="MM/AAAA" keyboardType="number-pad"
          style={s.input} testID={`${testID}-def-desde`} placeholderTextColor={colors.muted} />
        <Text style={s.small}>Grau (definido na perícia do INSS; se não souber, deixe leve):</Text>
        <View style={s.linha}>{(["leve", "moderada", "grave"] as const).map((g) => <Opc key={g} on={grau === g} t={g[0].toUpperCase() + g.slice(1)} onPress={() => setGrau(g)} id={`grau-${g}`} />)}</View>
      </>) : null}
      {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
      <Pressable onPress={enviar} disabled={!pronto} style={[s.btn, !pronto && { opacity: 0.5 }]} testID={`${testID}-perfil-ok`} accessibilityRole="button">
        <Text style={s.btnT}>Ver as regras</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  linha: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  opc: { flexGrow: 1, minHeight: 48, minWidth: 90, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  opcOn: { backgroundColor: colors.brandPrimary },
  opcT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.base },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  card: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, gap: 4, marginBottom: spacing.sm },
  top: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  nome: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  pill: { color: colors.onBrandPrimary, fontSize: 12, fontWeight: "800", paddingHorizontal: 8, paddingVertical: 3, borderRadius: 10, overflow: "hidden" },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  trilho: { height: 6, borderRadius: 3, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  barra: { height: 6, borderRadius: 3 },
  btn: { minHeight: 48, marginTop: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
});
