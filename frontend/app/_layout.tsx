import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import { Stack, usePathname, useRouter, useSegments } from "expo-router";
import { track } from "@/src/utils/analytics";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ActivityIndicator, Alert, LogBox, Platform, Pressable, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { KeyboardProvider } from "react-native-keyboard-controller";
import { iniciarSyncGlobal } from "@/src/utils/filaOffline";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { useEffect, useState } from "react";
import * as Notifications from "expo-notifications";
import * as Linking from "expo-linking";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { registerForPush } from "@/src/utils/push";
import { AuthProvider, useAuth } from "@/src/utils/auth";
import { api, getActAs } from "@/src/utils/api";
import "@/src/utils/source";
import "@/src/utils/djenTarefa";  // define a busca diária do DJEN (roda com o app fechado)
import { colors } from "@/src/theme";
import { PrivateAppAck } from "@/src/components/PrivateAppAck";
import { AvisoLeitura } from "@/src/components/AvisoLeitura";
import { PreparandoPdf } from "@/src/components/PreparandoPdf";
import { iaAdiado } from "@/src/utils/iaConsent";
import { initializeRevenueCat, SubscriptionProvider } from "@/src/utils/revenuecat";
import { resolverModoCompra } from "@/src/utils/compras";

// compras pela App Store / Google Play (RevenueCat): configurado uma vez, antes de qualquer tela
try {
  initializeRevenueCat();
} catch (err) {
  console.warn("RevenueCat unavailable:", err);
}

LogBox.ignoreAllLogs(true);

// Avisos no celular (médico: novos atendimentos e mensagens). Só no app instalado, nunca na web.
if (Platform.OS !== "web") {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({ shouldShowAlert: true, shouldPlaySound: true, shouldSetBadge: false, shouldShowBanner: true, shouldShowList: true }),
  });
}
if (Platform.OS === "android") {
  Notifications.setNotificationChannelAsync("default", { name: "Avisos", importance: Notifications.AndroidImportance.MAX, sound: "default" });
}

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } });

function Gate() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const segments = useSegments();
  const [nudge, setNudge] = useState(false);
  const [modoOk, setModoOk] = useState(Platform.OS !== "ios");  // iPhone: decide Apple x compra externa antes das telas de compra
  useEffect(() => {
    if (modoOk) return;
    const t = setTimeout(() => setModoOk(true), 3000);  // a Apple não respondeu: segue no modo padrão (Compra no App com a Apple)
    resolverModoCompra().finally(() => { clearTimeout(t); setModoOk(true); });
    return () => clearTimeout(t);
  }, [modoOk]);
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const { width } = useWindowDimensions();
  useEffect(() => iniciarSyncGlobal(), []);  // fila sem internet: envia sozinha quando a conexão volta (PDV, OS e ok do funcionário)
  useEffect(() => { if (pathname) track("screen_view", { screen_name: pathname.replace(/\/[a-z]{2,6}_[a-z0-9]{6,}/gi, "/:id").replace(/\/[0-9a-f-]{12,}/gi, "/:id") }); }, [pathname]);

  useEffect(() => {
    if (Platform.OS === "web") return;
    const go = (data: any) => { const url = data?.deeplink || data?.action_url; if (!url) return; if (url.startsWith("http")) Linking.openURL(url); else router.push(url); };
    const tapSub = Notifications.addNotificationResponseReceivedListener((r) => go(r.notification.request.content.data || {}));
    Notifications.getLastNotificationResponseAsync().then((r) => { if (r) go(r.notification.request.content.data || {}); });
    return () => tapSub.remove();
  }, [router]);

  useEffect(() => {
    if (Platform.OS === "web" || !user) return;
    registerForPush();
    if (user.role !== "doctor" && user.role !== "lawyer") return;
    (async () => {
      const { status, canAskAgain } = await Notifications.getPermissionsAsync();
      if (status !== "denied" || canAskAgain) return;
      const last = await AsyncStorage.getItem("pushNudgeAt");
      if (last && Date.now() - Number(last) <= 7 * 24 * 60 * 60 * 1000) return;
      setNudge(true);
    })();
  }, [user]);
  const closeNudge = async (open: boolean) => { await AsyncStorage.setItem("pushNudgeAt", String(Date.now())); setNudge(false); if (open) Linking.openSettings(); };

  // link de teste grátis guardado no modo visitante: ativa assim que houver conta e espaço profissional
  useEffect(() => {
    if (!user) return;
    AsyncStorage.getItem("teste_pendente").then(async (t) => {
      if (!t) return;
      try {
        const r = await api<any>(`/teste/${t}/ativar`, { method: "POST" });
        await AsyncStorage.removeItem("teste_pendente");
        const m = `Teste grátis liberado até ${new Date(r.ate).toLocaleString("pt-BR")}.`;
        if (Platform.OS === "web") window.alert(m); else Alert.alert("Aposentei!", m);
      } catch (e: any) { if (String(e?.message) !== "crie_o_espaco") AsyncStorage.removeItem("teste_pendente"); }
    });
  }, [user, segments[0]]);  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (loading) return;
    const inAuth = segments[0] === "(auth)";
    const isPublic = ["fontes", "convite", "teste", "gratis", "govbr", "campanha", "parceiro-convite", "convite-cliente"].includes(segments[0] as string);  // gratis: serviços sem conta reunidos
    // tela inicial e análise preliminar grátis sem cadastro; o cadastro é pedido no resultado ou ao contratar
    const visitante = !user && ((segments[0] === "(tabs)" && (!segments[1] || segments[1] === "index")) || (segments[0] === "(onboarding)" && segments[1] === "quiz") || segments[0] === "servico" || segments[0] === "perfil-inicial" || segments[0] === "previa" || segments[0] === "ilimitado");
    const inAdmin = segments[0] === "admin";
    const home = user?.role === "admin" ? "/admin" : "/(tabs)";  // dez/2026: todos abrem no Início, que pede "Estou começando" ou "Ir ao Escritório" (ou vai direto, se marcado)  // escritório e membro abrem no espaço profissional  // membro convidado entra direto no escritório (no app nativo o espaço profissional não abre)
    if (isPublic || visitante) return;
    const staff = (user?.real_role || user?.role) === "admin";
    if (user && staff && segments[0] !== "choose-profile") {
      // Equipe, médico ou advogado: escolher o perfil depois do login
      getActAs().then((a) => { if (!a) router.replace("/choose-profile" as any); });
    }
    if (segments[0] === "choose-profile") { if (!user) router.replace("/(auth)/pin" as any); return; }
    // primeiro acesso: escolher consumidor, escritório/advogado, contabilidade/contador ou empresa
    // o perfil vem antes de tudo: é ele que define quais serviços ficam liberados (inclusive antes de completar o cadastro)
    if (user && !staff && !inAuth && (!(user as any).perfil_inicial || ["consumidor", "anterior"].includes((user as any).perfil_inicial)) && !["perfil-inicial", "convite"].includes(segments[0] as string)
      && !(segments[0] === "(onboarding)" && segments[1] === "quiz")) {
      AsyncStorage.getItem("convite_pendente").then((t) => {  // convite tem prioridade: o convidado não escolhe perfil
        if (t) { AsyncStorage.multiRemove(["convite_pendente", "convite_email"]); router.replace(`/convite/${t}` as any); } else router.replace("/perfil-inicial" as any);
      });
      return;
    }
    if (!user && !inAuth) {
      // link do site (ex.: /planos): depois de entrar, volta para a tela pedida
      if (["planos", "billing", "servico", "escritorio", "ilimitado", "campanha"].includes(segments[0] as string)) AsyncStorage.setItem("apos_login", pathname);
      router.replace("/(auth)/pin" as any);
    }
    else if (user && inAuth && segments[1] !== "admin-login") AsyncStorage.multiGet(["convite_pendente", "apos_login"]).then(([[, t], [, depois]]) => {  // volta ao convite ou à tela que pediu o cadastro
      if (t) { AsyncStorage.multiRemove(["convite_pendente", "convite_email"]); router.replace(`/convite/${t}` as any); }
      else if (depois?.startsWith("/convite-cliente/")) { AsyncStorage.removeItem("apos_login"); router.replace(depois as any); }  // convite do escritório: aceita antes de escolher perfil
      else if (user.role !== "admin" && !(user as any).perfil_inicial && !staff) router.replace("/perfil-inicial" as any);  // primeiro o perfil (o destino guardado segue depois)
      else if (depois && user.role !== "admin" && profileOk(user)) { AsyncStorage.removeItem("apos_login"); router.replace(depois as any); }
      else if (depois && user.role !== "admin") router.replace("/complete-phone" as any);  // guarda o destino até completar o cadastro
      else router.replace(home as any);
    });
    else if (user && inAdmin && user.role !== "admin") router.replace(home as any);
    else if (user && !user.real_role && !["admin", "doctor", "lawyer"].includes(user.role || "") && !profileOk(user) && !["complete-phone", "perfil-inicial"].includes(segments[0] as string) && !(segments[0] === "(onboarding)" && segments[1] === "quiz")) router.replace("/complete-phone" as any);
    else if (user && !staff && profileOk(user) && !(user as any).ia_consent_at && !iaAdiado.v && (user as any).perfil_inicial !== "funcionario" && !["consentimento-ia", "complete-phone", "perfil-inicial", "convite", "parceiro", "parceiro-convite"].includes(segments[0] as string)) router.push("/consentimento-ia" as any);  // aceite da IA antes da primeira análise (Apple)
    else if (user && profileOk(user) && segments[0] === "complete-phone") AsyncStorage.getItem("apos_login").then((d) => {
      if (d) { AsyncStorage.removeItem("apos_login"); router.replace(d as any); } else router.replace(home as any);
    });
  }, [user, loading, segments]);

  if (loading || !modoOk) {  // iPhone: espera a Apple dizer se a compra é pela Apple ou externa
    return (
      <View style={styles.loading} testID="splash">
        <ActivityIndicator size="large" color={colors.brandPrimary} />
      </View>
    );
  }
    const isAdmin = segments[0] === "admin";
    const largo = ["escritorio", "planos", "office-tools", "office-empresa", "folha", "admin"].includes(String(segments[0]));  // telas profissionais usam a largura do computador
    // tablet e computador: a tela ocupa mais largura (sem ficar com cara de celular no meio); no celular, a largura toda
    const maxW: number | undefined = undefined;  // computador: usa a largura toda da tela (cada tela organiza as próprias colunas)
    return (
    <View style={[styles.webOuter, width >= 768 && { backgroundColor: colors.surfaceTertiary }]}>
      <View style={[styles.webInner, maxW ? { maxWidth: maxW } : null]}>
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.surface } }} />
      </View>
      <AvisoLeitura />
      <PreparandoPdf />
      {nudge ? (
        <View style={[styles.nudge, { bottom: Math.max(insets.bottom, 56) + 16 }]} testID="push-nudge">
          <Text style={styles.nudgeT}>Ative as notificações para saber na hora quando chegar um novo atendimento.</Text>
          <View style={{ flexDirection: "row", gap: 12 }}>
            <Pressable testID="push-nudge-open" onPress={() => closeNudge(true)} style={styles.errBtn}><Text style={styles.errBtnText}>Abrir Ajustes</Text></Pressable>
            <Pressable testID="push-nudge-later" onPress={() => closeNudge(false)} style={[styles.errBtn, { backgroundColor: colors.surfaceTertiary }]}><Text style={[styles.errBtnText, { color: colors.onSurface }]}>Depois</Text></Pressable>
          </View>
        </View>
      ) : null}
      {user && !user.real_role && !["admin", "doctor", "lawyer"].includes(user.role || "") && segments[0] !== "(auth)" ? <PrivateAppAck userId={user.user_id} /> : null}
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

// Só o nome é obrigatório para usar o app; telefone e e-mail são opcionais (pedido da Apple: telefone opcional).
const profileOk = (u: any) => !!(u?.name || "").trim();

// web: tudo 20% menor em telas largas (como o zoom de 80% do navegador); o +html.tsx não vale no modo "single"
if (Platform.OS === "web" && typeof document !== "undefined" && !document.getElementById("zoom80")) {
  const st = document.createElement("style");
  st.id = "zoom80";
  st.textContent = "@media (min-width: 700px) { body { zoom: 0.8; width: 125vw; height: 125vh !important; } }";
  document.head.appendChild(st);
}

export default function RootLayout() {
  return (
    <GestureHandlerRootView style={styles.root}>
      <SafeAreaProvider>
        <QueryClientProvider client={queryClient}>
          <KeyboardProvider>
            <AuthProvider>
              <SubscriptionProvider>
                <Gate />
              </SubscriptionProvider>
            </AuthProvider>
          </KeyboardProvider>
        </QueryClientProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  nudge: { position: "absolute", left: 16, right: 16, bottom: 32, gap: 12, padding: 16, borderRadius: 16, backgroundColor: colors.surface, borderWidth: 2, borderColor: colors.brandPrimary },
  nudgeT: { fontSize: 18, color: colors.onSurface, lineHeight: 26 },
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  webOuter: { flex: 1, backgroundColor: Platform.OS === "web" ? colors.surfaceTertiary : colors.surface },
  webInner: { flex: 1, width: "100%", alignSelf: "center", backgroundColor: colors.surface, overflow: "hidden" },
  err: { flex: 1, alignItems: "center", justifyContent: "center", gap: 16, padding: 24, backgroundColor: colors.surface },
  errTitle: { fontSize: 28, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  errText: { fontSize: 18, color: colors.onSurface, textAlign: "center", lineHeight: 26 },
  errBtn: { minHeight: 56, paddingHorizontal: 32, borderRadius: 14, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  errBtnText: { fontSize: 18, fontWeight: "800", color: colors.onBrandPrimary },
});
