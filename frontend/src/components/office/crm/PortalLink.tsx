import { useState } from "react";
import { Linking, Platform, Share, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { API_URL, api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { BotaoAcao } from "@/src/components/BotaoAcao";
import { cs } from "./estilo";

/** Link pessoal do portal do cliente (30 dias): mostra só o andamento, sem prazos processuais. */
export function PortalLink({ clientId }: { clientId: string }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const gerar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/office/portal/link/${clientId}`, { method: "POST" });
      const url = `${API_URL}${r.url}`;
      if (Platform.OS === "web" && !(globalThis as any).navigator?.share) { await Linking.openURL(url); setMsg({ ok: true, t: "Portal aberto em outra aba. Copie o endereço e envie ao cliente." }); }
      else { await Share.share({ message: `Acompanhe o seu atendimento: ${url}` }); }
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  return (
    <View style={{ gap: spacing.xs }} testID="portal-link">
      <BotaoAcao testID="portal-link-gerar" icon="link-variant" title="Link do portal do cliente" loading={busy} onPress={gerar} />
      <Text style={[cs.label, { textAlign: "center" }]}>O cliente vê o andamento do atendimento. O link vale 30 dias.</Text>
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error, textAlign: "center" }]}>{msg.t}</Text> : null}
    </View>
  );
}
