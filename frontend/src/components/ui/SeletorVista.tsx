import { Fragment, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type OpcaoVista = { valor: string; titulo: string; sub?: string; grupo?: string; testID?: string };

/** Guia de telas, faixa 2 (contexto): em vez de uma segunda fileira de abas, um único botão "Ver: …" que abre a lista de vistas. */
export function SeletorVista({ opcoes, valor, onEscolher, testID, rotulo = "Ver" }: { opcoes: OpcaoVista[]; valor: string; onEscolher: (v: string) => void; testID?: string; rotulo?: string }) {
  const [aberto, setAberto] = useState(false);
  const ins = useSafeAreaInsets();
  const atual = opcoes.find((o) => o.valor === valor) || opcoes[0];
  return (
    <>
      <Pressable onPress={() => setAberto(true)} style={s.botao} testID={testID} accessibilityRole="button" accessibilityLabel={`${rotulo}: ${atual?.titulo}. Toque para trocar`}>
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={s.rot}>{rotulo}</Text>
          <Text style={s.val} numberOfLines={2}>{atual?.grupo && atual.grupo !== atual.titulo ? `${atual.grupo} · ` : ""}{atual?.titulo}</Text>
        </View>
        <MaterialCommunityIcons name="chevron-down" size={30} color={colors.brandPrimary} />
      </Pressable>
      <Modal visible={aberto} transparent animationType="slide" onRequestClose={() => setAberto(false)}>
        <Pressable style={s.fundo} onPress={() => setAberto(false)} accessibilityLabel="Fechar" />
        <View style={[s.folha, { paddingBottom: ins.bottom + spacing.md }]} testID={testID ? `${testID}-lista` : undefined}>
          <View style={s.cab}>
            <Text style={s.cabT} accessibilityRole="header">{rotulo}</Text>
            <Pressable onPress={() => setAberto(false)} style={s.x} accessibilityRole="button" accessibilityLabel="Fechar" testID={testID ? `${testID}-fechar` : undefined}>
              <MaterialCommunityIcons name="close" size={28} color={colors.onSurface} />
            </Pressable>
          </View>
          <ScrollView contentContainerStyle={{ gap: spacing.sm }}>
            {opcoes.map((o, i) => {
              const on = o.valor === atual?.valor;
              return (
                <Fragment key={o.valor}>
                  {o.grupo && o.grupo !== o.titulo && o.grupo !== opcoes[i - 1]?.grupo ? <Text style={s.grupo}>{o.grupo}</Text> : null}
                  <Pressable onPress={() => { setAberto(false); onEscolher(o.valor); }} style={[s.op, on && s.opOn]} testID={o.testID}
                    accessibilityRole="radio" accessibilityState={{ checked: on, selected: on }} aria-checked={on}>
                    <MaterialCommunityIcons name={on ? "radiobox-marked" : "radiobox-blank"} size={26} color={colors.brandPrimary} />
                    <View style={{ flex: 1, gap: 2 }}>
                      <Text style={s.opT}>{o.titulo}</Text>
                      {o.sub ? <Text style={s.opS}>{o.sub}</Text> : null}
                    </View>
                  </Pressable>
                </Fragment>
              );
            })}
          </ScrollView>
        </View>
      </Modal>
    </>
  );
}

const s = StyleSheet.create({
  botao: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 60, paddingHorizontal: spacing.md, paddingVertical: spacing.xs, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  rot: { fontSize: 16, fontWeight: "700", color: colors.muted },
  val: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  fundo: { flex: 1, backgroundColor: "rgba(0,0,0,0.4)" },
  folha: { maxHeight: "80%", gap: spacing.sm, padding: spacing.md, borderTopLeftRadius: radius.lg, borderTopRightRadius: radius.lg, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center" },
  cabT: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  x: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  grupo: { fontSize: 16, fontWeight: "800", color: colors.muted, marginTop: spacing.xs },
  op: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  opOn: { borderColor: colors.brandPrimary, borderWidth: 1.5, backgroundColor: colors.brandTertiary },
  opT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  opS: { fontSize: 16, color: colors.muted },
});
