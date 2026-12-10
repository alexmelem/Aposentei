import { useEffect, useState } from "react";
import { Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { plans, useConfig } from "@/src/utils/config";
import { COMPRA_NO_APP } from "@/src/utils/compras";
import { SemCompraIos } from "@/src/components/SemCompraIos";

const BLOCKED = ["AC", "RO", "TO"];
const ERR: Record<string, string> = {
  estado_nao_atendido: "O desconto automático ainda não atende Acre, Rondônia e Tocantins. Escolha boleto.",
  representante_legal_nao_atendido: "Quando há representante legal (curador/tutor), use o pagamento por boleto.",
  conta_deve_ser_do_titular: "A conta precisa estar no seu nome.",
  precisa_autorizar: "Marque as duas confirmações para continuar.",
};

function DebitTela() {
  const p = plans(useConfig());
  const insets = useSafeAreaInsets();
  const [cur, setCur] = useState<any>(null);
  const [method, setMethod] = useState<"prevsempre" | "boleto">("prevsempre");
  const [uf, setUf] = useState("");
  const [own, setOwn] = useState(false);
  const [rep, setRep] = useState(false);
  const [bank, setBank] = useState("");
  const [agency, setAgency] = useState("");
  const [account, setAccount] = useState("");
  const [subs, setSubs] = useState(false);
  const [auth, setAuth] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { api<any>("/debit-authorization").then((d) => { if (d) { setCur(d); setMethod(d.method); setUf(d.uf); setAgency(d.agency || ""); setAccount(d.account || ""); setBank(d.bank_name || ""); } }).catch(() => {}); }, []);

  const ufBlocked = BLOCKED.includes(uf.toUpperCase());
  const save = async () => {
    if (uf.length !== 2) return setErr("Digite a sigla do seu estado (ex.: SP).");
    if (!own) return setErr(ERR.conta_deve_ser_do_titular);
    if (!subs || !auth) return setErr(ERR.precisa_autorizar);
    setErr(null); setBusy(true);
    try {
      setCur(await api("/debit-authorization", { method: "POST", body: JSON.stringify({ method, uf, own_account: own, legal_rep: rep, bank_name: bank, agency, account, subsistence_ok: subs, authorize: auth }) }));
    } catch (e: any) { setErr(ERR[e.message] || "Não foi possível salvar. Tente de novo."); } finally { setBusy(false); }
  };

  if (cur) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Desconto dos honorários" />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
          <View style={styles.done} testID="debit-done">
            <MaterialCommunityIcons name="check-decagram" size={48} color={colors.success} />
            <Text style={styles.title}>Autorização registrada</Text>
            <Text style={styles.text} testID="debit-status">{cur.status_label}</Text>
            <Text style={styles.muted}>{cur.method === "prevsempre" ? `Desconto automático pelo Banco Mercantil (PrevSempre) · ${p.disc}% de desconto nas parcelas` : `Boleto · ${cur.bank_name || "conta própria"}`}</Text>
          </View>
          {cur.method === "prevsempre" && cur.status !== "ativo" ? (
            <View style={styles.card}>
              <Text style={styles.h}>Próximo passo</Text>
              <Text style={styles.text}>Nossa equipe vai te mandar pelo WhatsApp o link da Mel, a assistente do Banco Mercantil, para abrir sua conta grátis no seu nome. É nessa conta que o INSS vai depositar seu benefício.</Text>
            </View>
          ) : null}
          <PrimaryButton testID="debit-change" title="Alterar forma de pagamento" variant="outline" onPress={() => { setCur(null); setSubs(false); setAuth(false); setOwn(false); }} />
        </ScrollView>
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <ScreenHeader title="Desconto dos honorários" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          <Text style={styles.text}>Escolha como os honorários serão pagos quando o benefício começar a cair na sua conta.</Text>

          <Option testID="debit-method-prevsempre" on={method === "prevsempre"} onPress={() => setMethod("prevsempre")} icon="bank-transfer" title={`Desconto automático: ${p.disc}% mais barato`}
            lines={[`Você ganha ${p.disc}% de desconto em todas as parcelas`, "Conta grátis no Banco Mercantil, aberta pelo WhatsApp", "O valor é descontado sozinho, sem boletos", "Parceria PrevSempre"]} />
          <Option testID="debit-method-boleto" on={method === "boleto"} onPress={() => setMethod("boleto")} icon="barcode" title="Pagar por boleto"
            lines={["Você recebe os boletos aqui no app", "Pode imprimir ou compartilhar"]} />

          <View style={styles.card}>
            <Text style={styles.label}>Seu estado (sigla)</Text>
            <TextInput testID="debit-uf" style={styles.input} value={uf} onChangeText={(v) => setUf(v.replace(/[^a-zA-Z]/g, "").toUpperCase().slice(0, 2))} placeholder="Ex.: SP" placeholderTextColor={colors.muted} autoCapitalize="characters" />
            {method === "prevsempre" && ufBlocked ? <Text style={styles.warn} testID="debit-uf-warning">{ERR.estado_nao_atendido}</Text> : null}
            {method === "boleto" ? (
              <>
                <Text style={styles.label}>Banco onde recebe o benefício</Text>
                <TextInput testID="debit-bank" style={styles.input} value={bank} onChangeText={setBank} placeholder="Ex.: Caixa, Banco do Brasil" placeholderTextColor={colors.muted} />
                <View style={{ flexDirection: "row", gap: spacing.sm }}>
                  <TextInput testID="debit-agency" style={[styles.input, { flex: 1 }]} value={agency} onChangeText={setAgency} placeholder="Agência" keyboardType="number-pad" placeholderTextColor={colors.muted} />
                  <TextInput testID="debit-account" style={[styles.input, { flex: 2 }]} value={account} onChangeText={setAccount} placeholder="Conta" keyboardType="number-pad" placeholderTextColor={colors.muted} />
                </View>
              </>
            ) : null}
          </View>

          <Check testID="debit-own" on={own} onPress={() => setOwn(!own)} text="A conta é no meu nome (sou o titular)." />
          <Check testID="debit-rep" on={rep} onPress={() => setRep(!rep)} text="Tenho representante legal (curador ou tutor)." />
          {method === "prevsempre" && rep ? <Text style={styles.warn}>{ERR.representante_legal_nao_atendido}</Text> : null}
          <Check testID="debit-subsistence" on={subs} onPress={() => setSubs(!subs)} text="Declaro que o desconto dos honorários não prejudica o meu sustento nem o da minha família." />
          <Check testID="debit-authorize" on={auth} onPress={() => setAuth(!auth)} text="Autorizo a empresa a descontar os honorários direto do meu benefício, na minha conta. Se eu não pagar, o desconto pode ser feito." />

          {err ? <Text style={styles.err} testID="debit-error">{err}</Text> : null}
          <PrimaryButton testID="debit-submit" title="Confirmar autorização" onPress={save} loading={busy} />
          <Pressable testID="debit-prevsempre-link" style={styles.linkBtn} onPress={() => Linking.openURL("https://prevsempre.com.br/")}><Text style={styles.link}>Saiba mais sobre a PrevSempre</Text></Pressable>
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

function Option({ on, onPress, icon, title, lines, testID }: { on: boolean; onPress: () => void; icon: any; title: string; lines: string[]; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={[styles.opt, on && styles.optOn]}>
      <View style={styles.row}>
        <MaterialCommunityIcons name={on ? "radiobox-marked" : "radiobox-blank"} size={30} color={on ? colors.brandPrimary : colors.muted} />
        <Text style={styles.optTitle}>{title}</Text>
        <MaterialCommunityIcons name={icon} size={30} color={colors.brandPrimary} />
      </View>
      {lines.map((l) => <Text key={l} style={styles.optLine}>• {l}</Text>)}
    </Pressable>
  );
}

function Check({ on, onPress, text, testID }: { on: boolean; onPress: () => void; text: string; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={styles.check}>
      <View style={[styles.box, on && styles.boxOn]}>{on ? <MaterialCommunityIcons name="check-bold" size={26} color={colors.onBrandPrimary} /> : null}</View>
      <Text style={styles.checkText}>{text}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  muted: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  done: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  opt: { borderWidth: 3, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, gap: 4 },
  optOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  optTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  optLine: { fontSize: fontSize.base, color: colors.onSurface, marginLeft: 38 },
  check: { flexDirection: "row", gap: spacing.md, alignItems: "center", minHeight: 56 },
  box: { width: 44, height: 44, borderRadius: 8, borderWidth: 3, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  checkText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  warn: { fontSize: fontSize.base, color: colors.warning, fontWeight: "700" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
  linkBtn: { minHeight: 48, justifyContent: "center" },
  link: { color: colors.brandSecondary, fontSize: fontSize.base, fontWeight: "700", textAlign: "center", textDecorationLine: "underline", paddingVertical: spacing.sm },
});

/** iPhone: sem compra no app (diretriz 3.1.1 da Apple). */
export default function Debit() {
  return COMPRA_NO_APP ? <DebitTela /> : <SemCompraIos rota="debit" titulo="Desconto automático" />;
}
