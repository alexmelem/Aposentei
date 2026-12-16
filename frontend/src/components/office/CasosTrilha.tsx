import { useMemo, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, spacing } from "@/src/theme";
import { listarServicosParaPerfil, type PerfilAposentei } from "@/src/screens/AposenteiTelaServicosTrilha";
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
      {servicos.length === 0 ? <Text style={cs.p} testID="office-servicos-vazio">Nenhum serviço encontrado para “{busca}”.</Text> : null}
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }} testID="office-servicos-lista">
        {servicos.map((sv) => (
          <Pressable key={sv.slug} onPress={() => abrir(sv.slug)} disabled={!caso} testID={`office-servico-${sv.slug}`} accessibilityRole="button"
            style={({ pressed }) => [{ flexGrow: 1, flexBasis: 260, maxWidth: 520, minHeight: 64, padding: spacing.sm, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 2, opacity: caso ? 1 : 0.6 }, pressed && { opacity: 0.8 }]}>
            <Text style={{ color: colors.onSurface, fontWeight: "800" }} numberOfLines={2}>{sv.nome}</Text>
            <Text style={cs.p} numberOfLines={2}>{sv.resumoDemanda}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}
