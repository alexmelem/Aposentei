import { useEffect, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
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
  const key = `private_ack_${userId}`;
  const [show, setShow] = useState(false);
  const [checked, setChecked] = useState(false);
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
    if (!checked) return setErr("Marque a caixa para continuar.");
    setBusy(true); setErr(null);
    try {
      await api("/me/private-ack", { method: "POST" });
      AsyncStorage.setItem(key, "1").catch(() => {});
      setShow(false);
    } catch { setErr("Não foi possível salvar. Verifique a internet e tente de novo."); } finally { setBusy(false); }
  };

  return (
    <Modal visible={show} animationType="fade" transparent onRequestClose={() => {}}>
      <View style={styles.backdrop}>
        <ScrollView contentContainerStyle={[styles.card, { marginTop: insets.top + spacing.lg, marginBottom: insets.bottom + spacing.lg }]} testID="private-ack">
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
          {err ? <Text style={styles.err} testID="private-ack-error">{err}</Text> : null}
          <PrimaryButton testID="private-ack-confirm" title="Continuar" onPress={confirm} loading={busy} />
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.55)", paddingHorizontal: spacing.md },
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.md },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  b: { fontWeight: "800" },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  checkOn: { borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  checkT: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, lineHeight: 24 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600" },
});
