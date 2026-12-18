import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirPagamento } from "@/src/utils/pagamento";
import { compraNoApp } from "@/src/utils/compras";
import { cs } from "./crm/estilo";

/** Equipe: usuários do plano em uso e compra rápida de usuário extra, sem sair da tela de convite. */
export function UsuarioExtra({ membros }: { membros: number }) {
  const [st, setSt] = useState<any>(null);
  const [n, setN] = useState(1);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const carregar = useCallback(() => { api<any>("/office/seats").then(setSt).catch(() => setSt(null)); }, []);
  useFocusEffect(carregar);
  if (!st?.pode_gerir) return null;
  const cheio = membros >= st.limite;
  const comprar = async () => {
    setBusy(true); setMsg("");
    try {
      const r = await api<any>("/office/billing/orders", { method: "POST", body: JSON.stringify({ assentos_extra: n, periodicidade: "mensal", forma: "UNDEFINED" }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg(r.status === "pago" ? "Usuário extra liberado." : r.invoice_url ? "Abrimos a página de pagamento. O usuário extra entra quando o pagamento cair." : "Pedido criado. A equipe envia o link de pagamento.");
      carregar();
    } catch (e: any) { setMsg(String(e?.message || "").includes("plano ativo") ? "Escolha um plano antes de comprar usuário extra." : "Não foi possível criar o pedido agora."); } finally { setBusy(false); }
  };
  return (
    <View style={[cs.card, { gap: spacing.sm, borderLeftWidth: 4, borderLeftColor: cheio ? colors.warning : colors.success }]} testID="equipe-usuario-extra">
      <Text style={cs.nome}>Usuários do plano: {membros} na equipe · {st.limite} ao mesmo tempo</Text>
      <Text style={cs.p}>{cheio ? "A equipe já ocupa todos os usuários do plano: quem entrar além disso espera um usuário ficar livre. " : ""}Usuário extra: R$ {Number(st.preco_assento_extra).toFixed(2).replace(".", ",")} por mês cada.</Text>
      {compraNoApp() ? (
        <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm, flexWrap: "wrap" }}>
          <Pressable onPress={() => setN(Math.max(1, n - 1))} style={[cs.chip, { minWidth: 44, minHeight: 44, justifyContent: "center", alignItems: "center" }]} testID="extra-menos" accessibilityRole="button" accessibilityLabel="Menos um"><Text style={cs.chipT}>−</Text></Pressable>
          <Text style={[cs.nome, { minWidth: 24, textAlign: "center" }]} testID="extra-n">{n}</Text>
          <Pressable onPress={() => setN(Math.min(20, n + 1))} style={[cs.chip, { minWidth: 44, minHeight: 44, justifyContent: "center", alignItems: "center" }]} testID="extra-mais" accessibilityRole="button" accessibilityLabel="Mais um"><Text style={cs.chipT}>+</Text></Pressable>
          <Pressable onPress={comprar} disabled={busy} testID="extra-comprar" accessibilityRole="button"
            style={{ flexGrow: 1, flexBasis: "100%", maxWidth: "100%", minHeight: 48, borderRadius: 10, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md }}>
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={{ color: colors.onBrandPrimary, fontWeight: "800", flexShrink: 1, textAlign: "center" }}>Comprar {n} usuário{n > 1 ? "s" : ""} extra · R$ {(n * Number(st.preco_assento_extra)).toFixed(2).replace(".", ",")}/mês</Text>}
          </Pressable>
        </View>
      ) : <Text style={cs.p}>A compra de usuário extra é feita pelo site do Aposentei!.</Text>}
      {msg ? <Text style={cs.p} testID="extra-msg">{msg}</Text> : null}
    </View>
  );
}
