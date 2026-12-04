import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { ERROS, Estado } from "@/src/utils/acesso";

/** Tela de estado do acesso: título grande, corpo curto, ação primária, ação secundária e o identificador no rodapé. */
export function AcessoErro({ estado, info, onPrimaria, onSecundaria }: {
  estado: Estado; info: { restantes?: number; destino?: string; minutos?: number }; onPrimaria: () => void; onSecundaria?: () => void;
}) {
  const e = ERROS[estado];
  return (
    <View style={s.root} testID={`acesso-erro-${estado}`} accessibilityLiveRegion="polite">
      <View style={{ gap: spacing.md }}>
        <Text style={s.titulo} accessibilityRole="header">{e.titulo}</Text>
        <Text style={s.corpo} testID="acesso-erro-corpo">{e.corpo(info)}</Text>
      </View>
      <View style={{ gap: spacing.sm }}>
        <Pressable testID="acesso-erro-primaria" onPress={onPrimaria} accessibilityRole="button" style={({ pressed }) => [s.btn, pressed && { opacity: 0.85 }]}>
          <Text style={s.btnT}>{e.primaria}</Text>
        </Pressable>
        {e.secundaria && onSecundaria ? (
          <Pressable testID="acesso-erro-secundaria" onPress={onSecundaria} accessibilityRole="button" style={s.sec}>
            <Text style={s.secT}>{e.secundaria}</Text>
          </Pressable>
        ) : null}
        <Text style={s.id} testID="acesso-erro-id">Código {e.id}</Text>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, justifyContent: "space-between", gap: spacing.xl, paddingVertical: spacing.lg },
  titulo: { fontSize: 32, lineHeight: 40, fontWeight: "800", color: colors.onSurface },
  corpo: { fontSize: fontSize.base, lineHeight: 26, color: colors.muted },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.lg },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  sec: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  secT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
  id: { fontSize: 14, color: colors.muted, textAlign: "center", marginTop: spacing.sm },
});
