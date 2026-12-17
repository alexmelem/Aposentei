import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { definirAlvo } from "@/src/utils/servicoAlvo";

type Sv = { id: string; nome: string; grupo: string; descricao: string; custo: string; abre: string };
type Int = { id: string; nome: string; resumo: string; servicos: Sv[] };
const POR_PAGINA = 24;

/** Todos os serviços das integrações (Integra Contador, ACBr, Infosimples, eMensageria), um por cartão, com busca e filtro por grupo. */
export function CatalogoIntegracoes({ onAbrir, busca: buscaExt = "", idPrefixo = "intcat" }: { onAbrir: (fiscal: string, nome: string) => void; busca?: string; idPrefixo?: string }) {
  const [d, setD] = useState<Int[] | null>(null);
  const [sel, setSel] = useState("integra");
  const [grupo, setGrupo] = useState("");
  const [busca, setBusca] = useState("");
  const [ver, setVer] = useState(POR_PAGINA);
  useEffect(() => { api<{ integracoes: Int[] }>("/office/integracoes/catalogo").then((x) => setD(x.integracoes)).catch(() => setD([])); }, []);
  const t = `${busca} ${buscaExt}`.trim().toLowerCase();
  const atual = d?.find((x) => x.id === sel);
  const grupos = useMemo(() => Array.from(new Set((atual?.servicos || []).map((x) => x.grupo))), [atual]);
  const lista = useMemo(() => {
    const base = t ? (d || []).flatMap((i) => i.servicos.map((x) => ({ ...x, int: i.nome }))) : (atual?.servicos || []).map((x) => ({ ...x, int: "" }));
    return base.filter((x) => (!grupo || t || x.grupo === grupo) && (!t || t.split(/\s+/).every((p) => `${x.nome} ${x.grupo} ${x.descricao} ${x.int}`.toLowerCase().split(/[^a-z0-9à-ú-]+/).some((w) => w.startsWith(p)))));
  }, [d, atual, grupo, t]);
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!d.length) return null;
  const p = idPrefixo;
  return (
    <View style={s.wrap} testID={`${p}`}>
      <Text style={s.h}>Serviços das integrações</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
        {d.map((i) => { const on = sel === i.id && !t; return (
          <Pressable key={i.id} onPress={() => { setSel(i.id); setGrupo(""); setBusca(""); setVer(POR_PAGINA); }} style={[s.chip, on && s.chipOn]} testID={`${p}-int-${i.id}`} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}>
            <Text style={[s.chipT, on && s.chipTOn]}>{i.nome} · {i.servicos.length}</Text>
          </Pressable>); })}
      </ScrollView>
      {atual && !t ? <Text style={s.p}>{atual.resumo}</Text> : null}
      <TextInput value={busca} onChangeText={(x) => { setBusca(x); setVer(POR_PAGINA); }} placeholder="Buscar em todas as integrações (ex.: DAS, CT-e, admissão)" placeholderTextColor={colors.muted} style={s.in} testID={`${p}-busca`} />
      {!t && grupos.length > 1 ? (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
          {["", ...grupos].map((g) => (
            <Pressable key={g || "todos"} onPress={() => { setGrupo(g); setVer(POR_PAGINA); }} style={[s.mini, grupo === g && s.chipOn]} testID={`${p}-grupo-${g || "todos"}`}>
              <Text style={[s.miniT, grupo === g && s.chipTOn]}>{g || "Todos"}</Text>
            </Pressable>
          ))}
        </ScrollView>
      ) : null}
      <Text style={s.p} testID={`${p}-total`}>{lista.length} serviço(s){t ? ` para “${t}”` : ""}</Text>
      <View style={s.grade}>
        {lista.slice(0, ver).map((x) => (
          <Pressable key={x.id} onPress={() => { definirAlvo(x.id); onAbrir(x.abre, x.nome); }} style={({ pressed }) => [s.card, pressed && { opacity: 0.8 }]} testID={`${p}-sv-${x.id}`} accessibilityRole="button" accessibilityLabel={x.nome}>
            <Text style={s.grupo} numberOfLines={1}>{x.int ? `${x.int} · ` : ""}{x.grupo}</Text>
            <Text style={s.nome} numberOfLines={2}>{x.nome}</Text>
            <Text style={s.p} numberOfLines={2}>{x.descricao}</Text>
            <View style={s.rodape}><Text style={s.custo} numberOfLines={1}>{x.custo}</Text><Text style={s.abrir}>Abrir ›</Text></View>
          </Pressable>
        ))}
      </View>
      {lista.length > ver ? <Pressable onPress={() => setVer(ver + POR_PAGINA * 2)} style={s.mais} testID={`${p}-mais`}><Text style={s.abrir}>Mostrar mais ({lista.length - ver})</Text></Pressable> : null}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 13, color: colors.muted, lineHeight: 18 },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  chipTOn: { color: colors.onBrandPrimary },
  mini: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  miniT: { fontSize: 13, fontWeight: "700", color: colors.onSurface },
  in: { minHeight: 44, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  card: { flexGrow: 1, flexBasis: 220, maxWidth: 360, minHeight: 112, gap: 2, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  grupo: { fontSize: 11, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase" },
  nome: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  rodape: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.xs, marginTop: "auto" },
  custo: { flexShrink: 1, fontSize: 11, fontWeight: "700", color: colors.muted },
  abrir: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  mais: { minHeight: 44, justifyContent: "center", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
});
