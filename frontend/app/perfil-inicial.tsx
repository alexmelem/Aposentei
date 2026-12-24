import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const PRINCIPAIS = [
  { k: "escritorio", icon: "scale-balance", t: "Aposentei! Jurídico", d: "Para advogados e escritórios. Casos de clientes, leitura de CNIS e PPP, recursos e peças" },
  { k: "contabil", icon: "calculator-variant-outline", t: "Aposentei! Contador", d: "Para contadores e contabilidades. Folha, eSocial, retenções e compensações dos clientes" },
  { k: "empresa", icon: "office-building-outline", t: "Aposentei! Empresa", d: "Para empresas. Exposição, PPP, laudos e autos de infração da empresa" },
] as const;
// derivados: dependem de um escritório ou de uma empresa já cadastrados
const DERIVADOS = [
  { k: "cliente", icon: "account-check-outline", t: "Sou cliente", d: "Enviar documentos e acompanhar o caso que o escritório cuida" },
  { k: "funcionario", icon: "account-hard-hat-outline", t: "Sou funcionário", d: "Cadastre-se com o seu CPF: achamos a empresa onde você trabalha para bater o ponto e ver holerites" },
] as const;

/** Primeiro acesso: a pessoa diz como vai usar o app. Profissional cria o espaço e escolhe a função (ou entra por convite). */
export default function PerfilInicial() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { refresh, user } = useAuth() as any;
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [imgs, setImgs] = useState<Record<string, string>>({});
  useEffect(() => { api<Record<string, string>>("/site/imagens").then(setImgs).catch(() => {}); }, []);
  const escolher = async (k: string) => {
    setBusy(k); setErr(null);
    if (!user) {  // visitante: guarda o perfil; profissional precisa de conta para abrir o espaço
      await AsyncStorage.setItem("perfil_visitante", k).catch(() => {});
      setBusy(null);
      if (k === "funcionario") await AsyncStorage.setItem("apos_login", "/portal-funcionario").catch(() => {});
      router.replace((k === "cliente" || k === "funcionario" ? "/(auth)/pin" : "/(tabs)") as any);  // tela dos serviços do perfil: o gratuito sem conta, o resto pede cadastro
      return;
    }
    try {
      await AsyncStorage.removeItem("perfil_visitante");
      await api("/me/perfil-inicial", { method: "POST", body: JSON.stringify({ perfil: k }) });
      if (refresh) await refresh();
      const depois = k === "funcionario" ? "/portal-funcionario" : k === "cliente" ? await AsyncStorage.getItem("apos_login") : null;  // cliente volta à tela que pediu o cadastro
      if (depois) await AsyncStorage.removeItem("apos_login").catch(() => {});
      router.replace((depois || "/(tabs)") as any);  // todos os perfis começam na página inicial
    } catch { setErr("Não foi possível salvar agora. Tente de novo."); } finally { setBusy(null); }
  };
  // perfil escolhido antes do login vale para a conta nova, sem perguntar de novo
  useEffect(() => {
    if (!user || user.perfil_inicial) return;
    AsyncStorage.getItem("perfil_visitante").then((k) => { if (k) escolher(k); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);
  return (
    <ScrollView style={s.root} contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]}>
      <Logo size={44} horizontal />
      <Text style={s.h1} accessibilityRole="header">Como você vai usar o Aposentei!?</Text>
      <Text style={s.lead}>{user?.perfil_inicial ? "Troque quando quiser, sem sair da conta. Cada perfil tem a sua assinatura (o 2º com 10% e o 3º com 20% de desconto)." : "Escolha uma opção. Você pode trocar de perfil quando quiser."}</Text>
      {([["Perfis principais", "Para quem cuida do próprio trabalho: escritório, contabilidade ou empresa.", PRINCIPAIS], ["Acesso de clientes e funcionários", "Para quem é atendido por um escritório ou trabalha numa empresa cadastrada.", DERIVADOS]] as const).map(([titulo, sub, lista], gi) => (
        <View key={titulo} style={[s.grupo, gi === 1 && s.grupo2]} testID={`perfil-grupo-${gi === 0 ? "principais" : "derivados"}`}>
          <Text style={s.gt} accessibilityRole="header">{titulo}</Text>
          <Text style={s.d}>{sub}</Text>
          {lista.map((o) => (
            <Pressable key={o.k} testID={`perfil-${o.k}`} disabled={!!busy} onPress={() => escolher(o.k)} accessibilityRole="button"
              style={({ pressed }) => [s.card, gi === 1 && s.card2, pressed && { borderColor: colors.brandPrimary }]}>
              {imgs[o.k] ? <Image source={{ uri: `${API_URL}${imgs[o.k]}` }} style={gi === 1 ? s.img2 : s.img} resizeMode="cover" testID={`perfil-${o.k}-imagem`} accessibilityIgnoresInvertColors />
                : <View style={[s.ic, gi === 1 && s.ic2]}><MaterialCommunityIcons name={o.icon as any} size={gi === 1 ? 24 : 30} color={colors.brandPrimary} /></View>}
              <View style={{ flex: 1 }}><Text style={gi === 1 ? s.t2 : s.t}>{o.t}</Text><Text style={s.d}>{o.d}</Text></View>
              {busy === o.k ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />}
            </Pressable>
          ))}
        </View>
      ))}
      <Pressable testID="perfil-convite" onPress={() => router.push({ pathname: "/escritorio", params: { convite: "1" } } as any)} style={s.link} accessibilityRole="button">
        <Text style={s.linkT}>Fui convidado para uma equipe</Text>
      </Pressable>
      {err ? <Text style={[s.d, { color: colors.error }]}>{err}</Text> : null}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, paddingHorizontal: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center" },
  h1: { fontSize: 28, lineHeight: 36, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 88, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  ic: { width: 52, height: 52, borderRadius: 26, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  img: { width: 72, height: 72, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  grupo: { gap: spacing.sm },
  grupo2: { marginTop: spacing.md, paddingTop: spacing.md, borderTopWidth: 1, borderTopColor: colors.divider },
  gt: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase", letterSpacing: 0.5 },
  card2: { minHeight: 72, backgroundColor: colors.surface },
  ic2: { width: 44, height: 44, borderRadius: 22 },
  img2: { width: 56, height: 56, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  t2: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  link: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
});
