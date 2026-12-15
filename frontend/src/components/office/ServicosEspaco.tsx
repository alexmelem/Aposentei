import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { iconeDe } from "@/src/components/home/Vitrine";

type Serv = { destaque?: boolean; slug: string; nome: string; descricao?: string; creditos?: number; grupo?: string; pode: boolean; texto?: string; codigo?: string; oferta?: string; funcao?: string; numero?: string; grupo_ordem?: string };

// v6 (seção 8.3): três pesos de custo e o indisponível, cada um com aparência própria
type Tom = "zero" | "leve" | "alto" | "off";
const tomDe = (x: Serv): Tom => (!x.pode ? "off" : x.funcao === "emissao-nfse" || x.funcao === "integra-contador" || !x.creditos ? "zero" : x.creditos <= 2 ? "leve" : "alto");
const TOM: Record<Tom, { fundo: string; texto: string; borda: string; rotulo: (x: Serv) => string }> = {
  zero: { fundo: colors.brandTertiary, texto: colors.brandPrimary, borda: "transparent", rotulo: (x) => (x.funcao === "emissao-nfse" ? "Franquia de notas" : x.funcao === "integra-contador" ? "Franquia de declarações" : "Sem consumir crédito") },
  leve: { fundo: colors.surfaceSecondary, texto: colors.onSurface, borda: colors.border, rotulo: (x) => `${x.creditos} crédito${(x.creditos ?? 0) > 1 ? "s" : ""}` },
  alto: { fundo: colors.warningContainer, texto: colors.onSurface, borda: colors.warning, rotulo: (x) => `${x.creditos} créditos` },
  off: { fundo: colors.surfaceTertiary, texto: colors.error, borda: colors.error, rotulo: (x) => ((x as any).travado ? "Travado" : "Indisponível") },
};

/** Serviços do espaço em cartões com ícone, agrupados; descrição completa no "Saiba mais" (lâmpada). */
export function ServicosEspaco({ servicos, wide, onAbrirOutro, onFuncao }: { servicos: Serv[]; wide: boolean; onAbrirOutro: () => void; onFuncao?: (slug: string) => void }) {
  const router = useRouter();
  const [aberto, setAberto] = useState<string | null>(null);
  const [gAberto, setGAberto] = useState<string[]>([]);  // grupos recolhidos: só o primeiro abre sozinho
  const [q, setQ] = useState("");
  const norm = (t?: string) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const vis = q.trim() ? servicos.filter((x) => norm(`${x.nome} ${x.descricao || ""}`).includes(norm(q.trim()))) : servicos;
  const abrir = (x: Serv) => (x.funcao && onFuncao ? onFuncao(x.funcao) : router.push({ pathname: "/espaco-servico/[slug]", params: { slug: x.slug } } as any));
  const freq = servicos.filter((x) => x.destaque && x.pode).slice(0, 3);
  const grupos: [string, Serv[]][] = [];
  for (const x of vis) {
    const g = x.grupo_ordem ? `${x.grupo_ordem}|${x.grupo || "Serviços"}` : x.grupo || "Serviços";
    const item = grupos.find(([n]) => n === g);
    if (item) item[1].push(x); else grupos.push([g, [x]]);
  }
  return (
    <View style={{ gap: spacing.lg }} testID="office-servicos">
      <View style={s.busca}>
        <MaterialCommunityIcons name="magnify" size={24} color={colors.muted} />
        <TextInput testID="servicos-busca" value={q} onChangeText={setQ} placeholder="Buscar serviço ou documento" placeholderTextColor={colors.muted} style={s.buscaIn} />
      </View>
      {!q.trim() && freq.length ? (
        <View style={{ gap: spacing.sm }}>
          <Text style={s.h}>Ações frequentes</Text>
          {freq.map((x) => {
            const [t, sub] = x.nome.split(" — ");
            return (
              <Pressable key={x.slug} testID={`servicos-freq-${x.slug}`} onPress={() => abrir(x)} style={s.freq} accessibilityRole="button">
                <MaterialCommunityIcons name={iconeDe(x) as any} size={32} color={colors.brandPrimary} />
                <View style={{ flex: 1, minWidth: 0 }}><Text style={s.freqT}>{t}</Text>{sub ? <Text style={s.sub}>{sub}</Text> : null}</View>
                <MaterialCommunityIcons name="chevron-right" size={26} color={colors.brandPrimary} />
              </Pressable>
            );
          })}
          <Text style={s.h}>Todos os serviços</Text>
        </View>
      ) : null}
      {q.trim() && !vis.length ? <Text style={s.sub}>Nenhum serviço com esse nome.</Text> : null}
      {grupos.map(([g, lista], gi) => {
        const aberta = !!q.trim() || gAberto.includes(g) !== (gi === 0);
        return (
        <View key={g} style={{ gap: spacing.sm }}>
          <Pressable testID={`servicos-grupo-${gi}`} onPress={() => setGAberto((x) => (x.includes(g) ? x.filter((y) => y !== g) : [...x, g]))} style={s.grupoCab} accessibilityRole="button" accessibilityState={{ expanded: aberta }}>
            {g.includes("|") ? <Text style={s.grupoOrdem}>{g.split("|")[0]}</Text> : null}
            <Text style={s.grupo} numberOfLines={2}>{g.split("|").slice(-1)[0]}</Text>
            <Text style={s.grupoN}>{lista.length}</Text>
            <MaterialCommunityIcons name={aberta ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
          </Pressable>
          {aberta ? <View style={s.grade}>
            {lista.map((x) => {
              const [titulo, sub] = x.nome.split(" — ");
              const info = aberto === x.slug;
              return (
                <View key={x.slug} style={[s.card, wide && s.cardWide, !x.pode && s.cardOff]} testID={`servico-${x.slug}`}>
                  <View style={s.topo}>
                    <View style={s.icone}><MaterialCommunityIcons name={iconeDe(x) as any} size={26} color={colors.brandPrimary} /></View>
                    {x.numero ? <Text style={s.numero} testID={`servico-numero-${x.slug}`}>{x.numero}</Text> : null}
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Text style={s.titulo}>{titulo}</Text>
                      {sub ? <Text style={s.sub}>{sub}</Text> : null}
                    </View>
                  </View>
                  <View style={s.meta}>
                    {(() => { const t = TOM[tomDe(x)]; return <Text style={[s.pill, { backgroundColor: t.fundo, color: t.texto, borderColor: t.borda }]} testID={`servico-peso-${x.slug}`}>{t.rotulo(x)}</Text>; })()}
                    {x.descricao ? (
                      <Pressable testID={`servico-info-${x.slug}`} onPress={() => setAberto(info ? null : x.slug)} style={s.info} accessibilityRole="button" accessibilityState={{ expanded: info }}>
                        <MaterialCommunityIcons name="lightbulb-on-outline" size={16} color={colors.brandPrimary} />
                        <Text style={s.infoT}>{info ? "Fechar" : "Saiba mais"}</Text>
                      </Pressable>
                    ) : null}
                  </View>
                  {info ? <Text style={s.desc} testID={`servico-desc-${x.slug}`}>{x.descricao}</Text> : null}
                  {!x.pode && x.texto ? <Text style={s.desc}>{x.texto}</Text> : null}
                  {x.pode ? (
                    <Pressable testID={`servico-usar-${x.slug}`} onPress={() => abrir(x)} style={s.cta} accessibilityRole="button">
                      <Text style={s.ctaT}>{x.funcao ? "Abrir" : "Usar o serviço"}</Text>
                      <MaterialCommunityIcons name="arrow-right" size={18} color={colors.onBrandPrimary} />
                    </Pressable>
                  ) : x.codigo === "TR-04" ? (
                    <Pressable testID={`servico-declarar-${x.slug}`} onPress={() => router.push("/registro" as any)} style={s.outline} accessibilityRole="button"><Text style={s.outlineT}>Declarar registro</Text></Pressable>
                  ) : x.codigo === "TR-01" ? (
                    <Pressable testID={`servico-abrir-${x.slug}`} onPress={onAbrirOutro} style={s.outline} accessibilityRole="button"><Text style={s.outlineT}>{x.oferta || "Abrir o espaço correto"}</Text></Pressable>
                  ) : null}
                </View>
              );
            })}
          </View> : null}
        </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  grupo: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, lineHeight: 26 },
  grupoCab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.brandTertiary },
  grupoN: { minWidth: 36, textAlign: "center", paddingHorizontal: spacing.sm, paddingVertical: 2, borderRadius: radius.pill, backgroundColor: colors.border, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  busca: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  buscaIn: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, minHeight: 48 },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  freq: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 76, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.brandTertiary },
  freqT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  card: { width: "100%", gap: spacing.sm, justifyContent: "space-between", padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cardWide: { width: "48.5%" },
  cardOff: { backgroundColor: colors.surfaceTertiary, opacity: 1 },  // só o fundo muda; o texto mantém o contraste (seção 8.4)
  grupoOrdem: { minWidth: 32, fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  numero: { fontSize: 16, fontWeight: "800", color: colors.muted, minWidth: 26 },
  topo: { flexDirection: "row", alignItems: "flex-start", gap: spacing.sm },
  icone: { width: 48, height: 48, borderRadius: 12, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  titulo: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, lineHeight: 22 },
  sub: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21, marginTop: 2 },
  meta: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.xs, flexWrap: "wrap" },
  pill: { fontSize: 16, fontWeight: "800", paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12, borderWidth: 1, overflow: "hidden" },
  info: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.sm },
  infoT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  desc: { fontSize: fontSize.sm, lineHeight: 21, color: colors.onSurface },
  cta: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  outline: { minHeight: 44, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  outlineT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },
});
