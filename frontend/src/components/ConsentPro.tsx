import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import * as ImagePicker from "expo-image-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { PrimaryButton } from "./PrimaryButton";

/** Consentimento usuário–profissional: texto + foto de identificação (a IA confere a qualidade). Pedido só quando o cliente quer contato. */
export function ConsentPro({ onDone }: { onDone: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [blocked, setBlocked] = useState(false);
  const [agree, setAgree] = useState(false);
  const [loadErr, setLoadErr] = useState(false);
  const load = useCallback(() => { setLoadErr(false); api<any>("/consent/pro").then((r) => (r.accepted ? onDone() : setText(r.text))).catch(() => setLoadErr(true)); }, [onDone]);
  useEffect(load, [load]);
  const take = async () => {
    setMsg(null);
    if (!agree) return setMsg("Marque a caixa \"Li e concordo\" para continuar.");
    const cur = await ImagePicker.getCameraPermissionsAsync();
    let ok = cur.granted;
    if (!ok && cur.canAskAgain) ok = (await ImagePicker.requestCameraPermissionsAsync()).granted;
    if (!ok) { setBlocked(true); return setMsg("Precisamos da câmera para a sua foto de identificação."); }
    const r = await ImagePicker.launchCameraAsync({ cameraType: ImagePicker.CameraType.front, quality: 0.7 });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(true);
    try {
      const t = await getToken();
      const a = r.assets[0];
      const up = await uploadForm(`${API_URL}/api/consent/pro`, { files: { photo: { uri: a.uri, name: "selfie.jpg", mimeType: a.mimeType || "image/jpeg" } }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (up.ok) return onDone();
      const j = await up.json().catch(() => ({}));
      setMsg(up.status === 503 ? "O envio falhou por um instante. Tente de novo, sem precisar mudar a foto." : up.status === 422 ? `A foto não ficou boa: ${j.detail || "tire outra, de frente e com boa luz."}` : "Não foi possível enviar agora. Tente de novo.");
    } catch { setMsg("Não foi possível enviar agora. Tente de novo."); } finally { setBusy(false); }
  };
  if (loadErr) return <View style={styles.card}><Text style={styles.err}>Não foi possível carregar o termo.</Text><PrimaryButton testID="consent-pro-retry" title="Tentar de novo" variant="outline" onPress={load} /></View>;
  if (!text) return null;
  return (
    <View style={styles.card} testID="consent-pro">
      <Text style={styles.h}>Antes do contato: termo de consentimento</Text>
      <Text style={styles.t}>{text}</Text>
      <Text style={styles.small}>Para assinar, tire uma foto do seu rosto (de frente, com boa luz). A data, a hora e o IP ficam registrados.</Text>
      <Pressable testID="consent-pro-check" onPress={() => { setAgree(!agree); setMsg(null); }} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: agree }}>
        <MaterialCommunityIcons name={agree ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
        <Text style={[styles.t, { flex: 1, fontWeight: "700" }]}>Li e concordo com o termo, inclusive com a contratação eletrônica e o título executivo.</Text>
      </Pressable>
      {msg ? <Text style={styles.err} testID="consent-pro-msg">{msg}</Text> : null}
      <PrimaryButton testID="consent-pro-photo" title="Tirar a foto e assinar" loading={busy} onPress={take} />
      {blocked ? <PrimaryButton testID="consent-pro-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  check: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
});
