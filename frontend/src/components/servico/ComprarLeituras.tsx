import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { abrirPagamento } from "@/src/utils/pagamento";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => `R$\u00a0${v.toFixed(2).replace(".", ",")}`;

/** Créditos do mês acabaram: compra de pacote de leituras com IA direto na tela do serviço. */
export function ComprarLeituras({ escritorio, pacotes, porCredito, onComprou, testID = "comprar-leituras", unidade = "leituras de documento" }:
  { escritorio: boolean; pacotes: any[]; porCredito: number; onComprou?: () => void; testID?: string; unidade?: string }) {
  const [busy, setBusy] = useState<number | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [feito, setFeito] = useState(false);  // um pedido por vez: evita cobrança repetida
  if (!pacotes?.length) return null;
  const comprar = async (n: number) => {
    setBusy(n); setMsg(null);
    try {
      const r = escritorio
        ? await api<any>("/office/billing/orders", { method: "POST", body: JSON.stringify({ pacote_usos: n, periodicidade: "mensal", forma: "UNDEFINED" }) })
        : await api<any>("/consumidor/ilimitado/creditos", { method: "POST", body: JSON.stringify({ creditos: n, forma: "PIX" }) });
      const url = r.invoice_url || r.pagamento_url || r.url;
      if (url) abrirPagamento(url);
      const pago = r.status === "pago";
      setMsg({ ok: true, t: pago ? "Créditos liberados. Pode continuar." : url ? "Abrimos a página de pagamento. Os créditos entram assim que o pagamento cair." : "Pedido criado. Você recebe o link de pagamento." });
      setFeito(true);
      if (pago) onComprou?.();
    } catch (e: any) { setMsg({ ok: false, t: /cpf_obrigatorio/.test(String(e?.message || "")) ? "Para comprar, cadastre o seu CPF em Conta › Meus dados." : msgErro(e, "Não foi possível criar o pedido agora.") }); } finally { setBusy(null); }
  };
  return (
    <View style={s.box} testID={testID}>
      <Text style={s.h}>{unidade.startsWith("leituras") ? "Os créditos de IA do mês acabaram" : "Os créditos do mês para esta função acabaram"}</Text>
      <Text style={s.p}>Compre mais e continue agora. Cada crédito libera {porCredito} {unidade}.{unidade.startsWith("leituras") ? " Sem comprar, você pode preencher à mão: o cálculo segue liberado." : ""}</Text>
      <View style={s.row}>
        {pacotes.slice(0, 4).map((p: any) => (
          <Pressable key={p.creditos} testID={`${testID}-${p.creditos}`} disabled={busy !== null || feito} onPress={() => comprar(p.creditos)} accessibilityRole="button"
            accessibilityLabel={`Comprar ${p.creditos} créditos por ${brl(p.valor)}`} style={({ pressed }) => [s.pk, (pressed || feito) && { opacity: 0.6 }]}>
            {busy === p.creditos ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
              <Text style={s.pkN}>+{p.creditos * porCredito} {unidade.split(" ")[0]}</Text>
              <Text style={s.p}>{p.creditos} crédito{p.creditos > 1 ? "s" : ""} · {brl(p.valor)}</Text>
              <Text style={s.desc}>{p.desconto_pct ? `−${p.desconto_pct}%` : " "}</Text>
            </>)}
          </Pressable>
        ))}
      </View>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID={`${testID}-msg`}>{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted, textAlign: "center" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  pk: { flexGrow: 1, flexBasis: "45%", minHeight: 92, padding: spacing.sm, gap: 2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceSecondary },
  pkN: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  desc: { fontSize: fontSize.sm, fontWeight: "800", color: colors.success },
});
