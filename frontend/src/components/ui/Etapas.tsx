import { ReactNode } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { LogoMark } from "@/src/components/LogoMark";

/** Padrão das abas com escolhas: folha com cabeçalho e X, passos numerados, cartões de opção, pílulas e botão principal. */
export function FolhaModal({ visivel, titulo, onFechar, children, testID }: { visivel: boolean; titulo: string; onFechar: () => void; children: ReactNode; testID?: string }) {
  const ins = useSafeAreaInsets();
  return (
    <Modal visible={visivel} animationType="slide" onRequestClose={onFechar} presentationStyle="fullScreen">
      <View style={[e.cab, { paddingTop: ins.top + spacing.sm }]} testID={testID}>
        <LogoMark size={36} />
        <Text style={e.cabT} accessibilityRole="header" numberOfLines={1}>{titulo}</Text>
        <Pressable onPress={onFechar} style={e.x} accessibilityRole="button" accessibilityLabel="Fechar" testID={testID ? `${testID}-fechar` : undefined}>
          <MaterialCommunityIcons name="close" size={30} color={colors.onBrandPrimary} />
        </Pressable>
      </View>
      <ScrollView style={{ flex: 1, backgroundColor: colors.surface }} contentContainerStyle={[e.corpo, { paddingBottom: ins.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        {children}
      </ScrollView>
    </Modal>
  );
}

export function PassoTitulo({ n, children }: { n?: number; children: string }) {
  return <Text style={e.passo} accessibilityRole="header">{n ? `${n}. ` : ""}{children}</Text>;
}

type Opcao<T> = { valor: T; titulo: string; sub?: string };

/** Cartões de opção (um por linha). `multipla` usa caixa de marcar; senão, bolinha. */
export function OpcaoCartoes<T extends string | number | boolean>({ opcoes, marcado, onEscolher, multipla, testID, direita }:
  { opcoes: Opcao<T>[]; marcado: (v: T) => boolean; onEscolher: (v: T) => void; multipla?: boolean; testID?: string; direita?: (v: T) => ReactNode }) {
  return (
    <View style={{ gap: spacing.sm }}>
      {opcoes.map((o) => {
        const on = marcado(o.valor);
        const ic = multipla ? (on ? "checkbox-marked" : "checkbox-blank-outline") : on ? "radiobox-marked" : "radiobox-blank";
        return (
          <View key={String(o.valor)} style={[e.op, on && e.opOn]}>
            <Pressable onPress={() => onEscolher(o.valor)} style={e.opPress} testID={testID ? `${testID}-${o.valor}` : undefined}
              accessibilityRole={multipla ? "checkbox" : "radio"} accessibilityState={{ checked: on, selected: on }} aria-checked={on} aria-selected={on}>
              <MaterialCommunityIcons name={ic} size={28} color={colors.brandPrimary} />
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={e.opT}>{o.titulo}</Text>
                {o.sub ? <Text style={e.opS}>{o.sub}</Text> : null}
              </View>
            </Pressable>
            {direita ? direita(o.valor) : null}
          </View>
        );
      })}
    </View>
  );
}

/** Pílulas do mesmo tamanho dividindo a linha (ex.: 7, 30, 90 dias). */
export function OpcoesPilula<T extends string | number | boolean>({ opcoes, valor, onEscolher, testID }: { opcoes: Opcao<T>[]; valor: T; onEscolher: (v: T) => void; testID?: string }) {
  return (
    <View style={e.pilulas}>
      {opcoes.map((o) => {
        const on = o.valor === valor;
        return (
          <Pressable key={String(o.valor)} onPress={() => onEscolher(o.valor)} style={[e.pil, on && e.pilOn]} testID={testID ? `${testID}-${o.valor}` : undefined}
            accessibilityRole="radio" accessibilityState={{ checked: on, selected: on }} aria-checked={on} aria-selected={on}>
            <Text style={[e.pilT, on && { color: colors.onBrandPrimary }]}>{o.titulo}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

/** Ícone quadrado de ação (compartilhar, apagar…) com área de toque de 48. */
export function IconeAcao({ icone, cor, fundo, rotulo, onPress, testID, children }: { icone: string; cor: string; fundo: string; rotulo: string; onPress: () => void; testID?: string; children?: ReactNode }) {
  return (
    <Pressable onPress={onPress} style={[e.ic, { backgroundColor: fundo }]} accessibilityRole="button" accessibilityLabel={rotulo} testID={testID}>
      {children || <MaterialCommunityIcons name={icone as any} size={24} color={cor} />}
    </Pressable>
  );
}

export const etapasEstilo = StyleSheet.create({
  intro: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, lineHeight: 30 },
  bloco: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary },
  blocoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: 16, color: colors.muted, lineHeight: 21 },
  principal: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  principalT: { flexShrink: 1, textAlign: "center", fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
  secundario: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  secundarioT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
});

const e = StyleSheet.create({
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md, backgroundColor: colors.brandPrimary },
  cabT: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
  x: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  corpo: { gap: spacing.md, padding: spacing.md },
  passo: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  op: { flexDirection: "row", alignItems: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  opOn: { borderColor: colors.brandPrimary, borderWidth: 1.5, backgroundColor: colors.brandTertiary },
  opPress: { flex: 1, flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 64, padding: spacing.md },
  opT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  opS: { fontSize: 16, color: colors.muted },
  pilulas: { flexDirection: "row", gap: spacing.sm },
  pil: { flex: 1, minHeight: 52, alignItems: "center", justifyContent: "center", borderRadius: radius.pill, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  pilOn: { backgroundColor: colors.brandPrimary },
  pilT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  ic: { width: 48, height: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.md },
});
