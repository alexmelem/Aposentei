import { useMemo, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, spacing } from "@/src/theme";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { GRUPOS_FINALIDADE, listarServicosParaPerfil, type PerfilAposentei } from "@/src/screens/AposenteiTelaServicosTrilha";
import { atalhosDoPerfil, FAMILIAS_EXTRAS, type Atalho, type PerfilEspaco } from "@/src/catalogoUnificado";
import { cs } from "./crm/estilo";

const PERFIL: Record<string, PerfilAposentei> = { escritorio: "escritorio_advogado", contabil: "contador", empresa: "empresa" };

/** Aba Serviços do espaço: todos os serviços do perfil e, ao escolher, a trilha do caso (cada caso tem campos e protocolos próprios). */
export function CasosTrilha({ kind, casos: todos, onAbrirCrm }: { kind: string; casos: any[]; onAbrirCrm?: () => void }) {
  const router = useRouter();
  const perfil = PERFIL[kind] || "escritorio_advogado";
  const casos = todos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const [caso, setCaso] = useState<string>(casos[0]?.case_id || "");
  const [busca, setBusca] = useState("");
  const servicos = useMemo(() => listarServicosParaPerfil(perfil, busca), [perfil, busca]);
  const atalhos = useMemo(() => atalhosDoPerfil((["escritorio", "contabil", "empresa"].includes(kind) ? kind : "escritorio") as PerfilEspaco, busca), [kind, busca]);
  const [abertas, setAbertas] = useState<Set<string>>(new Set());  // famílias começam recolhidas
  const familias = [
    ...GRUPOS_FINALIDADE.map((g) => ({ id: g.id as string, titulo: g.titulo, sub: g.subtitulo, itens: servicos.filter((x) => x.grupo === g.id).map((x) => ({ slug: x.slug, nome: x.nome, resumo: x.resumoDemanda, at: null as Atalho | null })) })),
    ...FAMILIAS_EXTRAS.map((f) => ({ id: f.id as string, titulo: f.titulo, sub: atalhos.filter((a) => a.familia === f.id).map((a) => a.nome).join(" · "), itens: atalhos.filter((a) => a.familia === f.id).map((a) => ({ slug: a.slug, nome: a.nome, resumo: a.resumo, at: a as Atalho | null })) })),
  ].filter((f) => f.itens.length);
  const abrirAtalho = (a: Atalho) => {
    if (!caso) return;
    if (a.rota) router.push({ pathname: a.rota, params: { caso } } as any);
    else router.push({ pathname: "/espaco-servico/[slug]", params: { slug: a.slug, caso } } as any);
  };
  const alternar = (id: string) => setAbertas((x) => { const n = new Set(x); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const abrir = (servico?: string) => {
    if (!caso) return;
    router.push({ pathname: "/trilha", params: { caso, perfil, ...(servico ? { servico } : {}) } } as any);
  };
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="office-casos-trilha">
      <Text style={cs.nome}>Serviços</Text>
      <Text style={cs.p}>💡 Escolha o caso do cliente e depois o serviço. Cada caso tem a própria trilha: campos, conferência e protocolos não se misturam.</Text>
      {casos.length === 0 ? (
        <View style={{ gap: spacing.sm }}>
          <Text style={cs.p} testID="office-casos-vazio">Para usar um serviço, abra antes um caso para o cliente (aba Casos).</Text>
          {onAbrirCrm ? <Pressable onPress={onAbrirCrm} testID="office-abrir-crm" accessibilityRole="button" style={{ minHeight: 48, borderRadius: 10, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" }}>
            <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>Abrir um caso para o cliente</Text></Pressable> : null}
        </View>
      ) : (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }} testID="office-casos-lista">
          {casos.slice(0, 40).map((c) => (
            <Pressable key={c.case_id} onPress={() => setCaso(c.case_id)} testID={`office-caso-${c.case_id}`} accessibilityRole="button" accessibilityState={{ selected: caso === c.case_id }}
              style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 10, borderWidth: 1, borderColor: caso === c.case_id ? colors.brandPrimary : colors.border, backgroundColor: caso === c.case_id ? colors.brandTertiary : colors.surface, maxWidth: "100%" }}>
              <Text style={[cs.p, { color: colors.onSurface, fontWeight: "700" }]} numberOfLines={1}>{c.title || c.processo || "Caso sem título"}</Text>
            </Pressable>
          ))}
        </View>
      )}
      <TextInput value={busca} onChangeText={setBusca} placeholder="Buscar serviço" placeholderTextColor={colors.muted} testID="office-servicos-busca"
        style={{ minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: spacing.md, color: colors.onSurface, backgroundColor: colors.surface }} />
      {familias.length === 0 ? <Text style={cs.p} testID="office-servicos-vazio">Nenhum serviço encontrado para “{busca}”.</Text> : null}
      <View style={{ gap: spacing.sm }} testID="office-servicos-lista">
        {familias.map((f) => {
          const on = abertas.has(f.id) || !!busca.trim();  // na busca, mostra o que achou
          return (
            <View key={f.id} style={{ borderWidth: 1, borderColor: on ? colors.brandPrimary : colors.border, borderRadius: 12, backgroundColor: colors.surface, overflow: "hidden" }} testID={`office-familia-${f.id}`}>
              <Pressable onPress={() => alternar(f.id)} accessibilityRole="button" accessibilityState={{ expanded: on }} aria-expanded={on} testID={`office-familia-${f.id}-abrir`}
                style={({ pressed }) => [{ flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, padding: spacing.md, backgroundColor: on ? colors.brandTertiary : colors.surface }, pressed && { opacity: 0.85 }]}>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={{ fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface }}>{f.titulo}</Text>
                  <Text style={cs.p} numberOfLines={2}>{f.itens.length} {f.itens.length === 1 ? "serviço" : "serviços"} · {f.sub}</Text>
                </View>
                <MaterialCommunityIcons name={on ? "chevron-up" : "chevron-down"} size={28} color={colors.brandPrimary} />
              </Pressable>
              {on ? (
                <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, padding: spacing.sm }}>
                  {f.itens.map((sv) => (
                    <Pressable key={sv.slug} onPress={() => (sv.at ? abrirAtalho(sv.at) : abrir(sv.slug))} disabled={!caso} testID={`office-servico-${sv.slug}`} accessibilityRole="button"
                      style={({ pressed }) => [{ flexGrow: 1, flexBasis: 260, maxWidth: 520, minHeight: 64, padding: spacing.sm, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 2, opacity: caso ? 1 : 0.6 }, pressed && { opacity: 0.8 }]}>
                      <Text style={{ color: colors.onSurface, fontWeight: "800" }} numberOfLines={2}>{sv.nome}</Text>
                      <Text style={cs.p} numberOfLines={2}>{sv.resumo}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
            </View>
          );
        })}
      </View>
    </View>
  );
}
