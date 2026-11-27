import { useCallback, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Opt = { n: number; total: number; installment: number };
type D = { service: any; pre: { value: number; options: Opt[] }; pos: { value: number; installments: number; installment: number }; consent_text: string };
const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const ST: Record<string, string> = { aguardando_pagamento: "Aguardando o pagamento", em_execucao: "Pedido sendo feito de forma automatizada", encerrado: "Concluído" };

/** Serviço opcional: pedido automatizado no Meu INSS (sem análise jurídica). Paga agora (até 10x) ou depois da concessão (10x). */
export default function Protocolo() {
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<D | null>(null);
  const [modo, setModo] = useState<"pre" | "pos">("pre");
  const [method, setMethod] = useState<"BOLETO" | "CREDIT_CARD">("BOLETO");
  const [n, setN] = useState(1);
  const [login, setLogin] = useState("");
  const [pwd, setPwd] = useState("");
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<D>("/protocolo").then(setD).catch(() => setMsg({ ok: false, t: "Não foi possível carregar. Verifique a internet." })); }, []);
  useFocusEffect(load);
  const submit = async () => {
    if (login.replace(/\D/g, "").length !== 11 || !pwd) return setMsg({ ok: false, t: "Informe o CPF e a senha do Meu INSS (gov.br)." });
    if (!agree) return setMsg({ ok: false, t: "Marque a caixa \"Li e concordo\" para contratar." });
    setBusy(true); setMsg(null);
    try {
      const r: any = await api("/protocolo", { method: "POST", body: JSON.stringify({ modo, method, installments: modo === "pre" ? n : 10, gov_login: login, gov_password: pwd, consent: true }) });
      setPwd("");
      if (r.invoice_url) Linking.openURL(r.invoice_url);
      setMsg({ ok: true, t: modo === "pre" ? "Contratado! Pague a cobrança que abrimos para começar." : "Contratado! O pedido começa agora e os boletos só chegam depois da concessão." });
      load();
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg({ ok: false, t: m.includes("em_andamento") ? "Você já tem esse serviço em andamento." : m.includes("indisponivel") ? "Pagamento indisponível no momento." : "Não foi possível contratar agora." });
    } finally { setBusy(false); }
  };
  const opt = d?.pre.options.find((o) => o.n === n);
  return (
    <View style={styles.root}>
      <ScreenHeader title="Pedido automatizado" />
      <KeyboardAwareScrollView bottomOffset={24} keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="protocolo-screen">
        <Text style={styles.t}>Prefere não fazer o pedido sozinho? O software do Aposentei! faz o pedido no Meu INSS de forma automatizada, com os dados que você já colocou no app. Não é análise jurídica.</Text>
        {d?.service ? (
          <View style={styles.card} testID="protocolo-status">
            <Text style={styles.h}>{ST[d.service.status] || d.service.status}</Text>
            <Text style={styles.small}>{d.service.modo === "pre" ? `${d.service.installments}x de ${brl(d.service.total / d.service.installments)}` : `10x de ${brl(d.service.total / 10)}, só depois da concessão`}</Text>
            {d.service.invoice_url && d.service.status === "aguardando_pagamento" ? <PrimaryButton testID="protocolo-pay" title="Pagar" onPress={() => Linking.openURL(d.service.invoice_url)} /> : null}
          </View>
        ) : d ? (<>
          {(["pre", "pos"] as const).map((m) => (
            <Pressable key={m} testID={`protocolo-modo-${m}`} onPress={() => setModo(m)} style={[styles.card, modo === m && styles.cardOn]} accessibilityRole="radio" accessibilityState={{ selected: modo === m }}>
              <Text style={styles.h}>{m === "pre" ? `Pagar agora: até 10x de ${brl(d.pre.options[d.pre.options.length - 1]?.installment || d.pre.value)}` : `Depois da concessão: 10x de ${brl(d.pos.installment)}`}</Text>
              <Text style={styles.small}>{m === "pre" ? `Ou 1x de ${brl(d.pre.value)}. No boleto ou no cartão; os juros do parcelamento ficam por conta do cliente.` : "Os boletos só são criados se o benefício for concedido."}</Text>
            </Pressable>
          ))}
          {modo === "pre" ? (<>
            <View style={styles.row}>
              {(["BOLETO", "CREDIT_CARD"] as const).map((b) => (
                <Pressable key={b} testID={`protocolo-method-${b}`} onPress={() => setMethod(b)} style={[styles.seg, method === b && styles.segOn]} accessibilityRole="radio" accessibilityState={{ selected: method === b }}>
                  <Text style={[styles.segT, method === b && { color: colors.onBrandPrimary }]}>{b === "BOLETO" ? "Boleto" : "Cartão"}</Text>
                </Pressable>
              ))}
            </View>
            <View style={styles.wrap}>
              {d.pre.options.map((o) => (
                <Pressable key={o.n} testID={`protocolo-n-${o.n}`} onPress={() => setN(o.n)} style={[styles.chip, n === o.n && styles.segOn]}>
                  <Text style={[styles.chipT, n === o.n && { color: colors.onBrandPrimary }]}>{o.n}x {brl(o.installment)}</Text>
                </Pressable>
              ))}
            </View>
            {opt ? <Text style={styles.t} testID="protocolo-total">{opt.n}x de {brl(opt.installment)}{opt.n > 1 ? " (com juros do parcelamento)" : ""}</Text> : null}
          </>) : null}
          <Text style={styles.h}>Acesso ao Meu INSS</Text>
          <TextInput testID="protocolo-login" style={styles.input} value={login} onChangeText={setLogin} keyboardType="number-pad" placeholder="CPF (login gov.br)" placeholderTextColor={colors.muted} />
          <PasswordInput testID="protocolo-password" style={styles.input} value={pwd} onChangeText={setPwd} placeholder="Senha gov.br" placeholderTextColor={colors.muted} />
          <Text style={styles.small}>A senha fica criptografada e guardada só até a concessão e o pagamento dos boletos. Depois, é apagada.</Text>
          <View style={styles.card}><Text style={styles.small} testID="protocolo-terms">{d.consent_text}</Text></View>
          <Pressable testID="protocolo-agree" onPress={() => setAgree(!agree)} style={styles.row} accessibilityRole="checkbox" accessibilityState={{ checked: agree }}>
            <MaterialCommunityIcons name={agree ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
            <Text style={[styles.t, { flex: 1 }]}>Li e concordo com o termo (data, hora e IP ficam registrados).</Text>
          </Pressable>
          <PrimaryButton testID="protocolo-submit" title="Contratar pedido automatizado" loading={busy} onPress={submit} />
        </>) : null}
        {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="protocolo-msg">{msg.t}</Text> : null}
      </KeyboardAwareScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  cardOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  seg: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
});
