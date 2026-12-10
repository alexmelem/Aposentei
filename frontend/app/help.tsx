import { ReactNode, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { GuiaFuncoes } from "@/src/components/help/GuiaFuncoes";
import { PedidoSuporte } from "@/src/components/help/PedidoSuporte";

/** Seção recolhível da página de apoio: só um assunto aberto por vez, para a tela não ficar cheia. */
function Secao({ id, icon, titulo, sub, aberta, onToggle, children }: { id: string; icon: string; titulo: string; sub: string; aberta: boolean; onToggle: () => void; children: ReactNode }) {
  return (
    <View style={styles.sec}>
      <Pressable testID={`help-sec-${id}`} onPress={onToggle} style={styles.secCab} accessibilityRole="button" accessibilityState={{ expanded: aberta }}>
        <MaterialCommunityIcons name={icon as any} size={28} color={colors.brandPrimary} />
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={styles.secT}>{titulo}</Text>
          <Text style={styles.secSub}>{sub}</Text>
        </View>
        <MaterialCommunityIcons name={aberta ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
      </Pressable>
      {aberta ? <View style={styles.secBody}>{children}</View> : null}
    </View>
  );
}

/** Página de apoio: mensagem para a equipe, guia das funções, código para o advogado e atendente. */
export default function Help() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [aberta, setAberta] = useState<string | null>("mensagem");
  const tg = (k: string) => setAberta(aberta === k ? null : k);
  return (
    <View style={styles.root}>
      <ScreenHeader title="Ajuda e suporte" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl, width: "100%", maxWidth: 980, alignSelf: "center" }} keyboardShouldPersistTaps="handled" testID="help-page">
          <Text style={styles.lead}>Escolha como prefere ser ajudado.</Text>
          <Secao id="mensagem" icon="email-edit-outline" titulo="Mensagem para a equipe" sub="Pedidos de suporte, com resposta aqui" aberta={aberta === "mensagem"} onToggle={() => tg("mensagem")}>
            <PedidoSuporte />
          </Secao>
          <Secao id="guia" icon="book-open-variant" titulo="Como usar o app" sub="Perfis, créditos, documentos e relatórios" aberta={aberta === "guia"} onToggle={() => tg("guia")}>
            <GuiaFuncoes />
          </Secao>
          <Secao id="codigo" icon="key-chain-variant" titulo="Código para o advogado" sub="Compartilhar ou abrir um cálculo por código" aberta={aberta === "codigo"} onToggle={() => tg("codigo")}>
            <Text style={styles.p}>Você é cliente? Gere um código de 6 dígitos e passe ao seu advogado. Ele vê só o que você marcar, e você pode cancelar quando quiser.</Text>
            <PrimaryButton testID="help-gerar-codigo" title="Gerar código para o advogado" variant="outline" onPress={() => router.push("/levar-advogado" as any)} />
            <Text style={styles.p}>Você é advogado com Meu escritório? Digite o código que o cliente enviou para abrir o cálculo e os documentos dele no Meu escritório.</Text>
            <PrimaryButton testID="help-inserir-codigo" title="Inserir código do cliente" variant="outline" onPress={() => router.push("/office-transferencia" as any)} />
          </Secao>
          <Secao id="atendente" icon="chat-processing-outline" titulo="Tirar dúvidas na hora" sub="A atendente responde e chama a equipe se precisar" aberta={aberta === "atendente"} onToggle={() => tg("atendente")}>
            <PrimaryButton testID="help-go-support" title="Abrir conversa com a atendente" onPress={() => router.push("/support")} />
          </Secao>
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  sec: { borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  secCab: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 64 },
  secT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  secSub: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  secBody: { gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  p: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 90, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary, textAlignVertical: "top" },
  chosen: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandSecondary, textAlign: "center" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  doneBox: { alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  doneText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26, textAlign: "center" },
});
