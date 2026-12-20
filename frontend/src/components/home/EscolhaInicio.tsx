import { aoEspaco, noEspaco } from "@/src/utils/nomeEspaco";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

export const IR_DIRETO = "ir_direto_escritorio";
export const chaveDireto = (uid?: string) => `${IR_DIRETO}:${uid || "visitante"}`;  // preferência de cada usuário no aparelho
// escolha feita nesta sessão: libera o painel e os atalhos da página inicial
export const sessaoInicio = { escolheu: false, redirecionou: false };

/** Entrada do app: a pessoa escolhe "Estou começando" (acesso guiado) ou "Ir ao Escritório" antes do resto. */
export function EscolhaInicio({ wide }: { wide?: boolean }) {
  const router = useRouter();
  const [manter, setManter] = useState(false);
  const { user } = useAuth() as any;
  const pf = (user as any)?.perfil_inicial;
  const irEscritorio = async () => {
    sessaoInicio.escolheu = true;
    if (manter) await AsyncStorage.setItem(chaveDireto(user?.user_id), "1").catch(() => {});
    router.push("/escritorio" as any);
  };
  return (
    <View style={{ gap: spacing.md }} testID="escolha-inicio">
      <Text style={s.lead}>Para continuar, escolha uma opção:</Text>
      <View style={[{ gap: spacing.md }, wide && { flexDirection: "row" }]}>
        <Pressable testID="inicio-comecando" onPress={() => { sessaoInicio.escolheu = true; router.push("/comecar" as any); }} style={({ pressed }) => [s.card, wide && { flex: 1 }, pressed && { opacity: 0.85 }]} accessibilityRole="button">
          <MaterialCommunityIcons name="map-marker-path" size={36} color={colors.brandPrimary} />
          <Text style={s.t}>Estou começando</Text>
          <Text style={s.d}>Acesso guiado: o app mostra, passo a passo, como iniciar as suas demandas.</Text>
        </Pressable>
        <Pressable testID="inicio-escritorio" onPress={irEscritorio} style={({ pressed }) => [s.card, s.cardOn, wide && { flex: 1 }, pressed && { opacity: 0.85 }]} accessibilityRole="button">
          <MaterialCommunityIcons name="briefcase-outline" size={36} color={colors.onBrandPrimary} />
          <Text style={[s.t, { color: colors.onBrandPrimary }]}>Ir {aoEspaco(pf)}</Text>
          <Text style={[s.d, { color: colors.onBrandPrimary }]}>Abre a página inicial: {pf === "empresa" ? "funcionários, financeiro, notas" : "clientes"}, serviços, serviços e atalhos.</Text>
        </Pressable>
      </View>
      <Pressable testID="inicio-manter" onPress={() => setManter(!manter)} style={s.manter} accessibilityRole="checkbox" accessibilityState={{ checked: manter }} aria-checked={manter}>
        <MaterialCommunityIcons name={manter ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={manter ? colors.brandPrimary : colors.muted} />
        <Text style={[s.d, { flex: 1, color: colors.onSurface }]}>Ir direto {aoEspaco(pf)} nas próximas vezes (muda em Conta)</Text>
      </Pressable>
      <Pressable testID="inicio-gestao-app" onPress={() => router.push((user?.role === "admin" ? "/admin" : "/admin-login") as any)} style={s.gestao} accessibilityRole="link" accessibilityLabel="Gestão do app">
        <Text style={s.gestaoT}>Gestão do app</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  card: { gap: spacing.xs, padding: spacing.lg, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary, minHeight: 150 },
  cardOn: { backgroundColor: colors.brandPrimary },
  t: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  manter: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  gestao: { alignSelf: "center", minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm },
  gestaoT: { fontSize: fontSize.xs, color: colors.muted },
});
