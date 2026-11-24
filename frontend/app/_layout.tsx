import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import { Stack, useRouter, useSegments } from "expo-router";
import { ActivityIndicator, LogBox, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { KeyboardProvider } from "react-native-keyboard-controller";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { useEffect } from "react";
import { AuthProvider, useAuth } from "@/src/utils/auth";
import "@/src/utils/source";
import { colors } from "@/src/theme";
import { PrivateAppAck } from "@/src/components/PrivateAppAck";

LogBox.ignoreAllLogs(true);

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } });

function Gate() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const segments = useSegments();

  useEffect(() => {
    if (loading) return;
    const inAuth = segments[0] === "(auth)";
    const isPublic = segments[0] === "fontes";
    const inAdmin = segments[0] === "admin";
    const home = user?.role === "admin" ? "/admin" : user?.role === "doctor" ? "/doctor" : "/(tabs)";
    if (isPublic) return;
    if (!user && !inAuth) router.replace("/(auth)/signup");
    else if (user && inAuth) router.replace(home as any);
    else if (user && inAdmin && user.role !== "admin") router.replace(home as any);
    else if (user?.role === "doctor" && segments[0] !== "doctor") router.replace("/doctor");
    else if (user && user.role !== "admin" && user.role !== "doctor" && !profileOk(user) && segments[0] !== "complete-phone") router.replace("/complete-phone" as any);
    else if (user && profileOk(user) && segments[0] === "complete-phone") router.replace(home as any);
  }, [user, loading, segments]);

  if (loading) {
    return (
      <View style={styles.loading} testID="splash">
        <ActivityIndicator size="large" color={colors.brandPrimary} />
      </View>
    );
  }
    const isAdmin = segments[0] === "admin";
    return (
    <View style={styles.webOuter}>
      <View style={[styles.webInner, Platform.OS === "web" && { maxWidth: isAdmin ? (segments.length > 1 ? 820 : 1200) : 640 }]}>
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.surface } }} />
      </View>
      {user && user.role !== "admin" && user.role !== "doctor" && segments[0] !== "(auth)" ? <PrivateAppAck userId={user.user_id} /> : null}
    </View>
  );
}

/** Tela de erro global: evita que o app feche sozinho se uma tela quebrar. */
export function ErrorBoundary({ retry }: { error: Error; retry: () => Promise<void> }) {
  return (
    <View style={styles.err} testID="error-boundary">
      <Text style={styles.errTitle}>Algo deu errado</Text>
      <Text style={styles.errText}>Desculpe! Tivemos um problema nesta tela. Seus dados estão seguros.</Text>
      <Pressable testID="error-retry" onPress={retry} style={styles.errBtn} accessibilityRole="button">
        <Text style={styles.errBtnText}>Tentar de novo</Text>
      </Pressable>
    </View>
  );
}

// Nome, e-mail e telefone são obrigatórios para usar qualquer tela (app e web).
const profileOk = (u: any) => !!(u?.name || "").trim() && (u?.email || "").includes("@") && !!u?.phone;

export default function RootLayout() {
  return (
    <GestureHandlerRootView style={styles.root}>
      <SafeAreaProvider>
        <QueryClientProvider client={queryClient}>
          <KeyboardProvider>
            <AuthProvider>
              <Gate />
            </AuthProvider>
          </KeyboardProvider>
        </QueryClientProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  webOuter: { flex: 1, backgroundColor: Platform.OS === "web" ? colors.surfaceTertiary : colors.surface },
  webInner: { flex: 1, width: "100%", alignSelf: "center", backgroundColor: colors.surface, overflow: "hidden" },
  err: { flex: 1, alignItems: "center", justifyContent: "center", gap: 16, padding: 24, backgroundColor: colors.surface },
  errTitle: { fontSize: 28, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  errText: { fontSize: 18, color: colors.onSurface, textAlign: "center", lineHeight: 26 },
  errBtn: { minHeight: 56, paddingHorizontal: 32, borderRadius: 14, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  errBtnText: { fontSize: 18, fontWeight: "800", color: colors.onBrandPrimary },
});
