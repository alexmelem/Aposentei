import { useEffect, useState } from "react";
import { Linking, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { DISCLAIMER_URL, PRIVACY_URL, TERMS_URL } from "./AiNotice";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "./PrimaryButton";
import { OfficialLinks } from "./OfficialNotice";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Aviso obrigatório (uma vez por conta): o cliente marca que sabe que o app é privado, não governamental. */
export function PrivateAppAck({ userId }: { userId: string }) {
  const insets = useSafeAreaInsets();
  // Android: o aviso abre por cima da barra de navegação (◁ ○ |||); garante espaço para o botão nunca ficar atrás dela
  const bottom = Math.max(insets.bottom, Platform.OS === "android" ? 56 : 0);
  const key = `private_ack_v2_${userId}`;
  const [show, setShow] = useState(false);
  const [checked, setChecked] = useState(false);
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    AsyncStorage.getItem(key).then((v) => {
      if (v) return;
      api<{ acked: boolean }>("/me/private-ack").then((r) => {
        if (!alive) return;
        if (r.acked) AsyncStorage.setItem(key, "1").catch(() => {});
        else setShow(true);
      }).catch(() => {});
    });
    return () => { alive = false; };
  }, [key]);

  const confirm = async () => {
    if (!checked || !terms) return setErr("Marque as duas caixas para continuar.");
    setBusy(true); setErr(null);
    try {
      await api("/me/private-ack", { method: "POST" });
      AsyncStorage.setItem(key, "1").catch(() => {});
      setShow(false);
    } catch { setErr("Não foi possível salvar. Verifique a internet e tente de novo."); } finally { setBusy(false); }
  };

  return (
    <Modal visible={show} animationType="fade" transparent statusBarTranslucent navigationBarTranslucent onRequestClose={() => {}}>
      <View style={[styles.backdrop, { paddingTop: insets.top + spacing.md, paddingBottom: bottom + spacing.sm }]}>
        <ScrollView contentContainerStyle={[styles.card, { marginBottom: spacing.lg }]} testID="private-ack">
          <MaterialCommunityIcons name="shield-account" size={56} color={colors.brandPrimary} style={{ alignSelf: "center" }} />
          <Text style={styles.h}>Antes de começar</Text>
          <Text style={styles.t}>
            O <Text style={styles.b}>Aposentei!</Text> é um <Text style={styles.b}>app privado de apoio administrativo e acessibilidade</Text>. Ele ajuda você a organizar documentos e a fazer o seu pedido.
          </Text>
          <Text style={styles.t}><Text style={styles.b}>Não é um app do governo</Text> e não tem ligação com o INSS, o Meu INSS ou o gov.br. Quem decide o benefício é sempre o INSS.</Text>
          <OfficialLinks testID="private-ack-links" />
          <Pressable testID="private-ack-check" onPress={() => { setChecked(!checked); setErr(null); }} style={[styles.check, checked && styles.checkOn]} accessibilityRole="checkbox" accessibilityState={{ checked }}>
            <MaterialCommunityIcons name={checked ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
            <Text style={styles.checkT}>Estou ciente de que este não é um app governamental, e sim um app privado de apoio administrativo e acessibilidade.</Text>
          </Pressable>
          <Text style={styles.t}>
            Para fazer o seu pedido, guardamos com segurança (criptografia) os dados e documentos que você enviar e os compartilhamos só com quem participa do seu atendimento (equipe, advogado, médico parceiro e o INSS). Você pode pedir a exclusão a qualquer momento em Perfil.
          </Text>
          <Pressable testID="private-ack-terms" onPress={() => { setTerms(!terms); setErr(null); }} style={[styles.check, terms && styles.checkOn]} accessibilityRole="checkbox" accessibilityState={{ checked: terms }}>
            <MaterialCommunityIcons name={terms ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
            <Text style={styles.checkT}>
              Li e aceito os <Text style={styles.link} onPress={() => Linking.openURL(TERMS_URL)} testID="private-ack-terms-link">Termos de Uso</Text>, o{" "}
              <Text style={styles.link} onPress={() => Linking.openURL(DISCLAIMER_URL)} testID="private-ack-disclaimer-link">Termo de Isenção de Vínculo com o Governo</Text> e a{" "}
              <Text style={styles.link} onPress={() => Linking.openURL(PRIVACY_URL)} testID="private-ack-privacy-link">Política de Privacidade</Text>, e autorizo a guarda e o envio dos meus documentos e dados para o meu pedido (LGPD).
            </Text>
          </Pressable>
          {err ? <Text style={styles.err} testID="private-ack-error">{err}</Text> : null}
          <PrimaryButton testID="private-ack-confirm" title="Continuar" onPress={confirm} loading={busy} />
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.55)", paddingHorizontal: spacing.md },
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 640, alignSelf: "center" },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  b: { fontWeight: "800" },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  checkOn: { borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  checkT: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, lineHeight: 24 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600" },
  link: { color: colors.brandPrimary, textDecorationLine: "underline", fontWeight: "800" },
});
