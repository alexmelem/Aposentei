import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Conta > PIN de acesso: criar, trocar ou remover o PIN (4 a 6 números). */
export default function PinConfig() {
  const [tem, setTem] = useState<boolean | null>(null);
  const [pin, setPin] = useState("");
  const [pin2, setPin2] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [rem, setRem] = useState(false);
  const load = useCallback(() => { api<any>("/auth/pin").then((r) => setTem(r.tem_pin)).catch(() => setTem(false)); }, []);
  useFocusEffect(load);
  const salvar = async () => {
    if (pin !== pin2) { setMsg({ ok: false, t: "Os dois PINs não são iguais." }); return; }
    try { await api("/auth/pin", { method: "PUT", body: JSON.stringify({ pin }) }); setPin(""); setPin2(""); setMsg({ ok: true, t: "PIN salvo. Na próxima vez, entre com o seu CPF e o PIN." }); load(); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message) === "cpf_obrigatorio" ? "Para entrar com CPF e PIN, cadastre o seu CPF em Conta > Dados pessoais." : "Use de 4 a 6 números." }); }
  };
  const remover = async () => { await api("/auth/pin", { method: "DELETE" }).catch(() => {}); setRem(false); setMsg({ ok: true, t: "PIN removido." }); load(); };
  const so = (v: string) => v.replace(/\D/g, "").slice(0, 6);
  const [temSenha, setTemSenha] = useState(false);
  const [senha, setSenha] = useState({ atual: "", nova: "", nova2: "" });
  const [msgS, setMsgS] = useState<{ ok: boolean; t: string } | null>(null);
  useFocusEffect(useCallback(() => { api<any>("/auth/senha").then((r) => setTemSenha(r.tem_senha)).catch(() => {}); }, []));
  const salvarSenha = async () => {
    if (senha.nova !== senha.nova2) { setMsgS({ ok: false, t: "As duas senhas não são iguais." }); return; }
    try {
      await api("/auth/senha", { method: "PUT", body: JSON.stringify({ senha: senha.nova, atual: temSenha ? senha.atual : null }) });
      setSenha({ atual: "", nova: "", nova2: "" }); setTemSenha(true); setMsgS({ ok: true, t: "Senha salva. Agora você pode entrar com CPF e PIN ou CPF e senha." });
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsgS({ ok: false, t: m.includes("senha_atual") ? "A senha atual está errada." : m.includes("cpf_obrigatorio") ? "Cadastre o seu CPF em Conta > Dados pessoais." : "Use pelo menos 8 caracteres, com letras e números." });
    }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="PIN e senha" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">
        <Text style={s.lead}>{tem ? "Você já tem um PIN. Pode trocar por um novo." : "Crie um PIN de 4 a 6 números para entrar mais rápido, sem esperar código."}</Text>
        <TextInput testID="pincfg-pin" value={pin} onChangeText={(v) => setPin(so(v))} placeholder="PIN" placeholderTextColor={colors.muted} keyboardType="number-pad" secureTextEntry maxLength={6} style={s.input} />
        <TextInput testID="pincfg-pin2" value={pin2} onChangeText={(v) => setPin2(so(v))} placeholder="Repita o PIN" placeholderTextColor={colors.muted} keyboardType="number-pad" secureTextEntry maxLength={6} style={s.input} />
        <Pressable testID="pincfg-salvar" disabled={pin.length < 4} onPress={salvar} style={[s.btn, pin.length < 4 && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.btnT}>{tem ? "Trocar PIN" : "Criar PIN"}</Text></Pressable>
        {msg ? <Text style={[s.lead, { color: msg.ok ? colors.success : colors.error }]} testID="pincfg-msg">{msg.t}</Text> : null}
        {tem ? (rem ? (
          <View style={{ gap: spacing.sm }}>
            <Text style={s.lead}>Remover o PIN? Você ainda entra pelo código no e-mail, Google ou senha.</Text>
            <Pressable testID="pincfg-remover-sim" onPress={remover} style={s.btnO}><Text style={s.btnOT}>Sim, remover</Text></Pressable>
          </View>
        ) : <Pressable testID="pincfg-remover" onPress={() => setRem(true)} style={s.link}><Text style={s.linkT}>Remover PIN</Text></Pressable>) : null}
        <View style={s.sep} />
        <Text style={s.h2}>Senha</Text>
        <Text style={s.lead}>{temSenha ? "Você já tem uma senha. Para trocar, informe a atual." : "Crie uma senha para entrar com CPF e senha, como alternativa ao PIN."}</Text>
        {temSenha ? <TextInput testID="senhacfg-atual" value={senha.atual} onChangeText={(v) => setSenha({ ...senha, atual: v })} placeholder="Senha atual" placeholderTextColor={colors.muted} secureTextEntry autoCapitalize="none" maxLength={72} style={s.inputS} /> : null}
        <TextInput testID="senhacfg-nova" value={senha.nova} onChangeText={(v) => setSenha({ ...senha, nova: v })} placeholder="Nova senha (8 ou mais, letras e números)" placeholderTextColor={colors.muted} secureTextEntry autoCapitalize="none" maxLength={72} style={s.inputS} />
        <TextInput testID="senhacfg-nova2" value={senha.nova2} onChangeText={(v) => setSenha({ ...senha, nova2: v })} placeholder="Repita a nova senha" placeholderTextColor={colors.muted} secureTextEntry autoCapitalize="none" maxLength={72} style={s.inputS} />
        <Pressable testID="senhacfg-salvar" disabled={senha.nova.length < 8} onPress={salvarSenha} style={[s.btn, senha.nova.length < 8 && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.btnT}>{temSenha ? "Trocar senha" : "Criar senha"}</Text></Pressable>
        {msgS ? <Text style={[s.lead, { color: msgS.ok ? colors.success : colors.error }]} testID="senhacfg-msg">{msgS.t}</Text> : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 520, alignSelf: "center" },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, fontSize: 26, letterSpacing: 10, textAlign: "center", color: colors.onSurface, backgroundColor: colors.surface },
  sep: { height: 1, backgroundColor: colors.border, marginVertical: spacing.sm },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  inputS: { minHeight: 52, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.error, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.error },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
});
