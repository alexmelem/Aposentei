import { useState } from "react";
import { Image, Text, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { colors, spacing } from "@/src/theme";
import { BotaoAcao } from "@/src/components/BotaoAcao";

/** QR Code do 1º pagamento do Pix Automático: ao pagar, o cliente autoriza no app do banco e as próximas mensalidades saem sozinhas. */
export function PixAutoQr({ payload, imagem }: { payload?: string; imagem?: string }) {
  const [ok, setOk] = useState(false);
  if (!payload) return null;
  return (
    <View style={{ gap: spacing.sm, alignItems: "center" }} testID="pix-auto-qr">
      <Text style={{ fontSize: 18, fontWeight: "800", color: colors.onSurface, textAlign: "center" }}>Pix Automático</Text>
      <Text style={{ fontSize: 16, color: colors.onSurface, textAlign: "center", lineHeight: 22 }}>
        Pague este primeiro Pix no app do seu banco e aceite a autorização. As próximas mensalidades saem sozinhas, sem você precisar pagar todo mês. Você pode cancelar quando quiser, pelo seu banco.
      </Text>
      {imagem ? <Image source={{ uri: `data:image/png;base64,${imagem}` }} style={{ width: 220, height: 220 }} accessibilityLabel="QR Code do Pix" /> : null}
      <BotaoAcao testID="pix-auto-copiar" icon="content-copy" title={ok ? "Código copiado" : "Copiar o código Pix"} onPress={async () => { await Clipboard.setStringAsync(payload); setOk(true); }} />
    </View>
  );
}
