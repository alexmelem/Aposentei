import { useCallback, useEffect, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Espaco = { office_id: string; nome: string; tipo_label: string; papel_label: string; atual: boolean; suspenso: string | null };

/** Seletor de espaço do cabeçalho (textos TS-01 a TS-12). Um vínculo: nome e etiqueta, sem interação. Dois ou mais: troca. */
export function EspacoSeletor({ onTrocou, onAbrirOutro, sujo, recarregar }: {
  onTrocou: (id: string) => void; onAbrirOutro: () => void; sujo?: boolean; recarregar?: number;
}) {
  const [lista, setLista] = useState<Espaco[] | null>(null);
  const [falha, setFalha] = useState(false);
  const [aberto, setAberto] = useState(false);
  const [confirmar, setConfirmar] = useState<string | null>(null);

  const load = useCallback(() => {
    setFalha(false);
    api<any>("/espacos").then((d) => setLista(d.espacos)).catch(() => setFalha(true));
  }, []);
  useEffect(() => { load(); }, [load, recarregar]);

  const trocar = async (id: string) => {
    setConfirmar(null);
    try { await api("/espacos/ativo", { method: "POST", body: JSON.stringify({ office_id: id }) }); setAberto(false); onTrocou(id); load(); }
    catch { setFalha(true); }
  };
  const escolher = (e: Espaco) => { if (e.suspenso || e.atual) return; if (sujo) setConfirmar(e.office_id); else trocar(e.office_id); };

  if (falha && !lista) return (
    <View style={s.bar} testID="seletor-falha">
      <Text style={[s.small, { flex: 1 }]}>Não conseguimos carregar seus espaços. Tente de novo em alguns instantes.</Text>
      <Pressable onPress={load} style={s.act} accessibilityRole="button"><Text style={s.actT}>Tentar de novo</Text></Pressable>
    </View>
  );
  if (!lista || !lista.length) return null;
  const atual = lista.find((e) => e.atual) || lista[0];
  const varios = lista.length > 1;

  return (
    <View style={s.bar} testID="espaco-seletor">
      <Pressable disabled={!varios} onPress={() => setAberto(true)} accessibilityRole={varios ? "button" : "text"} accessibilityLabel={`${atual.nome}, ${atual.tipo_label}${varios ? ". Trocar de espaço" : ""}`} style={s.cur}>
        <Text style={s.nome} numberOfLines={1} testID="espaco-atual">{atual.nome}</Text>
        <Text style={s.tag}>{atual.tipo_label}</Text>
        {varios ? <MaterialCommunityIcons name="chevron-down" size={22} color={colors.muted} /> : null}
      </Pressable>
      {varios ? <Pressable testID="espaco-trocar" onPress={() => setAberto(true)} style={s.act} accessibilityRole="button"><Text style={s.actT}>Trocar de espaço</Text></Pressable>
        : <Pressable testID="espaco-abrir-outro" onPress={onAbrirOutro} style={s.act} accessibilityRole="button"><Text style={s.actT}>Abrir outro espaço</Text></Pressable>}

      <Modal visible={aberto} transparent animationType="fade" onRequestClose={() => setAberto(false)}>
        <Pressable style={s.overlay} onPress={() => setAberto(false)}>
          <Pressable style={s.sheet} onPress={() => {}} testID="espaco-lista">
            <Text style={s.h}>Seus espaços</Text>
            {confirmar ? (
              <View style={{ gap: spacing.sm }} testID="espaco-confirmar">
                <Text style={s.body}>Você tem alterações não salvas. Trocar de espaço agora vai descartá-las.</Text>
                <Pressable testID="espaco-confirmar-sim" onPress={() => trocar(confirmar)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Trocar assim mesmo</Text></Pressable>
                <Pressable testID="espaco-confirmar-nao" onPress={() => setConfirmar(null)} style={s.act} accessibilityRole="button"><Text style={s.actT}>Continuar aqui</Text></Pressable>
              </View>
            ) : (<>
              <ScrollView style={{ maxHeight: 360 }}>
                {lista.map((e) => (
                  <Pressable key={e.office_id} testID={`espaco-item-${e.office_id}`} disabled={!!e.suspenso} onPress={() => escolher(e)} accessibilityRole="button"
                    accessibilityState={{ selected: e.atual, disabled: !!e.suspenso }} style={({ pressed }) => [s.item, pressed && { backgroundColor: colors.surfaceTertiary }]}>
                    <View style={{ flex: 1, minWidth: 0, gap: 2 }}>
                      <Text style={[s.itemT, e.suspenso && { color: colors.muted }]}>{e.nome}</Text>
                      <Text style={s.small}>{e.tipo_label} · {e.papel_label}{e.atual ? " · atual" : ""}</Text>
                      {e.suspenso ? <Text style={[s.small, { color: colors.error }]}>{e.suspenso}</Text> : null}
                    </View>
                    {e.atual ? <MaterialCommunityIcons name="check" size={24} color={colors.brandPrimary} /> : null}
                  </Pressable>
                ))}
              </ScrollView>
              <Pressable testID="espaco-abrir-outro" onPress={() => { setAberto(false); onAbrirOutro(); }} style={s.act} accessibilityRole="button"><Text style={s.actT}>Abrir outro espaço</Text></Pressable>
              <Pressable testID="espaco-fechar" onPress={() => setAberto(false)} style={s.act} accessibilityRole="button"><Text style={[s.actT, { color: colors.muted }]}>Fechar</Text></Pressable>
            </>)}
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

const s = StyleSheet.create({
  bar: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, minHeight: 52 },
  cur: { flexDirection: "row", alignItems: "center", gap: spacing.xs, flexShrink: 1, minHeight: 48 },
  nome: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, flexShrink: 1 },
  tag: { fontSize: 14, color: colors.muted, borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: spacing.sm, paddingVertical: 2 },
  act: { minHeight: 48, justifyContent: "center", paddingHorizontal: spacing.xs, alignSelf: "flex-start" },
  actT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
  overlay: { flex: 1, backgroundColor: "rgba(0,0,0,0.35)", justifyContent: "center", padding: spacing.lg },
  sheet: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.sm, width: "100%", maxWidth: 480, alignSelf: "center" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.divider },
  itemT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  body: { fontSize: fontSize.base, lineHeight: 26, color: colors.onSurface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
