import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "@/src/components/PrimaryButton";

/** Tarefa "Pedido automatizado": a equipe vê a senha (fica em auditoria) quando a automação não concluir e registra a concessão. */
export function ProtocoloTaskActions({ userId }: { userId: string }) {
  const [cred, setCred] = useState<{ login: string; password: string } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const run = async (k: string, fn: () => Promise<void>) => { setBusy(k); setMsg(null); try { await fn(); } catch { setMsg("Não foi possível agora."); } finally { setBusy(null); } };
  return (
    <View style={styles.wrap}>
      {cred ? <Text style={styles.t} testID="protocolo-cred" selectable>Login: {cred.login} · Senha: {cred.password}</Text> : null}
      <PrimaryButton testID="protocolo-task-cred" title={cred ? "Ocultar senha" : "Ver senha do Meu INSS"} variant="outline" loading={busy === "c"}
        onPress={() => (cred ? setCred(null) : run("c", async () => setCred(await api(`/admin/protocolo/${userId}/credenciais`))))} />
      <PrimaryButton testID="protocolo-task-granted" title="Registrar benefício concedido" variant="outline" loading={busy === "g"}
        onPress={() => run("g", async () => { await api(`/admin/protocolo/${userId}/concedido`, { method: "POST" }); setMsg("Concessão registrada. A senha é apagada quando os boletos estiverem pagos."); })} />
      {msg ? <Text style={styles.t}>{msg}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.xs, marginTop: spacing.xs },
  t: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "700" },
});
