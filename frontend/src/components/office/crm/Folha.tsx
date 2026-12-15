import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { cs } from "./estilo";

/** Folha que sobe de baixo (formulários e detalhes do CRM), com cabeçalho azul e botão fechar. */
export function Folha({ visivel, titulo, sub, onFechar, children, testID }: { visivel: boolean; titulo: string; sub?: string; onFechar: () => void; children: React.ReactNode; testID?: string }) {
  const insets = useSafeAreaInsets();
  return (
    <Modal visible={visivel} transparent animationType="slide" onRequestClose={onFechar}>
      <KeyboardAvoidingView behavior="padding" style={cs.modalBg}>
        <Pressable style={{ flex: 1 }} onPress={onFechar} accessibilityLabel="Fechar" />
        <View style={cs.sheet} testID={testID}>
          <View style={cs.sheetHead}>
            <View style={{ flex: 1 }}>
              <Text style={cs.headT}>{titulo}</Text>
              {sub ? <Text style={cs.headS}>{sub}</Text> : null}
            </View>
            <Pressable testID={`${testID || "folha"}-fechar`} onPress={onFechar} style={cs.icone} accessibilityRole="button" accessibilityLabel="Fechar">
              <MaterialCommunityIcons name="close" size={26} color={colors.onSurfaceInverse} />
            </Pressable>
          </View>
          <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }}>
            {children}
          </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

/** Lista de opções em pílulas (uma escolhida). */
// ícone pelo sentido da opção (balões no estilo das Ações Rápidas)
const ICONES: [RegExp, string][] = [
  [/financeiro|honor|cobran/i, "cash-multiple"], [/a receber/i, "arrow-down-circle-outline"], [/a pagar/i, "arrow-up-circle-outline"],
  [/notas? fiscais|nota|nfs/i, "file-document-outline"], [/estoque|produto/i, "barcode-scan"], [/imposto|obriga|venc|prazo|agenda/i, "calendar-clock-outline"],
  [/servi[cç]o/i, "briefcase-outline"], [/os dois|ambos/i, "swap-horizontal"], [/sem funcion/i, "account-outline"], [/funcion|equipe/i, "account-group-outline"],
  [/mei|simples|presumido|lucro|regime/i, "bank-outline"], [/funil|etapa/i, "view-column-outline"], [/tarefa|rotina/i, "checkbox-marked-outline"],
  [/relat/i, "chart-box-outline"], [/whats|disparo|mensag/i, "message-text-outline"], [/painel/i, "view-dashboard-outline"],
  [/entregue|feit|conclu/i, "check-circle-outline"], [/aberto|abertas/i, "progress-clock"], [/toda|todos|todas/i, "format-list-bulleted"],
  [/^sim$/i, "check"], [/^n[aã]o$|nenhum/i, "close"], [/dia|m[eê]s|meses/i, "calendar-range"], [/novo|nova/i, "plus-circle-outline"],
];
const iconeDe = (l: string) => ICONES.find(([r]) => r.test(l))?.[1];

/** Escolha entre opções em balões (cartão com ícone e rótulo, como as Ações Rápidas); a escolhida fica destacada. */
export function Opcoes({ itens, valor, onMudar, prefixo }: { itens: [string, string][]; valor: string; onMudar: (v: string) => void; prefixo: string }) {
  return (
    <View style={op.grade}>
      {itens.map(([k, l]) => {
        const on = valor === k, ic = iconeDe(l);
        const palavra = Math.max(...l.split(/\s+/).map((w) => w.length));  // a maior palavra cabe inteira (não quebra no meio)
        return (
          <Pressable key={k} testID={`${prefixo}-${k}`} onPress={() => onMudar(k)} accessibilityRole="radio" accessibilityState={{ selected: on }}
            style={({ pressed }) => [op.balao, { minWidth: Math.min(340, palavra * 11.5 + 48) }, on && op.balaoOn, pressed && { opacity: 0.75 }]}>
            {ic ? <MaterialCommunityIcons name={ic as any} size={22} color={on ? colors.brandPrimary : colors.muted} /> : null}
            <Text style={[op.t, on && op.tOn]}>{l}</Text>
            {on ? <View style={op.marca}><MaterialCommunityIcons name="check" size={12} color={colors.onBrandPrimary} /></View> : null}
          </Pressable>
        );
      })}
    </View>
  );
}

const op = StyleSheet.create({
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  balao: { flexGrow: 1, flexBasis: 96, minHeight: 72, alignItems: "center", justifyContent: "center", gap: 4, paddingHorizontal: spacing.sm, paddingVertical: spacing.sm,
    borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  balaoOn: { borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  tOn: { color: colors.brandPrimary, fontWeight: "800" },
  marca: { position: "absolute", top: 6, right: 6, width: 18, height: 18, borderRadius: 9, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandPrimary },
});
