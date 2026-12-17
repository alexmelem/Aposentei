import * as Clipboard from "expo-clipboard";
import { useEffect, useState } from "react";
import { ActivityIndicator, Platform, Pressable, Share, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Ficha do cliente: convite com link que cadastra o cliente e liga ao escritório (e-mail, copiar ou compartilhar). */
export function ConviteCliente({ cid }: { cid: string }) {
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState<{ link: string; enviado_para?: string | null } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [est, setEst] = useState<{ vinculado: boolean; desde?: string } | null>(null);
  useEffect(() => { api<any>(`/office/clients/${cid}/convite`).then(setEst).catch(() => setEst(null)); }, [cid]);
  const gerar = async () => {
    setBusy(true); setMsg(null);
    try { setR(await api<any>(`/office/clients/${cid}/convite`, { method: "POST" })); }
    catch (e: any) { const f = String(e?.message || "").match(/"texto":\s*"([^"]+)"/); setMsg(f ? f[1] : "Não foi possível gerar o convite agora."); }
    finally { setBusy(false); }
  };
  const texto = r ? `Olá! Acompanhe o seu caso pelo Aposentei!: aceite o convite do escritório neste link (vale 14 dias): ${r.link}` : "";
  return (
    <View style={s.card} testID="convite-cliente">
      <View style={s.row}><MaterialCommunityIcons name="account-plus-outline" size={24} color={colors.brandPrimary} /><Text style={s.t}>Convidar o cliente para o app</Text></View>
      <Text style={s.p}>O cliente recebe um link que já cria o acesso dele e liga ao seu escritório. Ao aceitar, ele compartilha os documentos e o relatório do caso.</Text>
      {est?.vinculado ? <Text style={[s.p, { color: colors.success, fontWeight: "700" }]} testID="convite-vinculado">Cliente já usa o app e está ligado ao escritório{est.desde ? ` desde ${new Date(est.desde).toLocaleDateString("pt-BR")}` : ""}.</Text> : null}
      {est?.vinculado && !r ? null : !r ? (
        <Pressable testID="convite-gerar" onPress={gerar} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Gerar convite</Text>}
        </Pressable>
      ) : (<>
        <Text style={[s.p, { color: colors.success }]} testID="convite-status">{r.enviado_para ? `Convite enviado para ${r.enviado_para}.` : "Convite pronto. O cadastro não tem e-mail: envie o link abaixo."}</Text>
        <Text style={s.link} selectable testID="convite-link">{r.link}</Text>
        <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
          <Pressable testID="convite-copiar" onPress={async () => { await Clipboard.setStringAsync(r.link); setMsg("Link copiado."); }} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Copiar link</Text></Pressable>
          <Pressable testID="convite-compartilhar" onPress={async () => { if (Platform.OS === "web" && !(globalThis as any).navigator?.share) { await Clipboard.setStringAsync(texto); setMsg("Seu navegador não compartilha direto: a mensagem com o link foi copiada."); return; } Share.share({ message: texto }).catch(() => {}); }} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Compartilhar</Text></Pressable>
        </View>
      </>)}
      {msg ? <Text style={s.p} testID="convite-msg">{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  link: { fontSize: fontSize.sm, color: colors.onSurface, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { flexGrow: 1, minHeight: 48, minWidth: 140, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
