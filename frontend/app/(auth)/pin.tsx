import { useEffect, useState } from "react";
import { OfficialBanner } from "@/src/components/OfficialNotice";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Logo } from "@/src/components/Logo";
import { TERMS_URL, openPrivacy } from "@/src/components/AiNotice";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

type Modo = "entrar" | "criar" | "pedir" | "confirmar";
const ERRO = "Não foi possível entrar com esses dados. Confira o CPF e o PIN. Ainda não tem conta? Toque em “Criar meu acesso”.";
const TITULO: Record<Modo, string> = { entrar: "Entrar com CPF e PIN", criar: "Criar meu acesso", pedir: "Esqueci o PIN", confirmar: "Escolher um PIN novo" };
const LEAD_SENHA: Record<Modo, string> = {
  entrar: "Use o CPF da sua conta e a sua senha.",
  criar: "",
  pedir: "Enviamos um código para o e-mail cadastrado. Ele serve só para trocar a senha, nunca para entrar.",
  confirmar: "Digite o código do e-mail e escolha a senha nova.",
};
const LEAD: Record<Modo, string> = {
  entrar: "Use o CPF da sua conta e o PIN de 4 a 6 números.",
  criar: "Primeiro acesso: informe CPF, nome e escolha um PIN. Sem código e sem senha.",
  pedir: "Enviamos um código para o e-mail cadastrado. Ele serve só para trocar o PIN, nunca para entrar.",
  confirmar: "Digite o código do e-mail e escolha o PIN novo.",
};
const PERFIS = [["consumidor", "Para mim ou família"], ["escritorio", "Aposentei! Jurídico"], ["contabil", "Aposentei! Contador"], ["empresa", "Aposentei! Empresa"], ["cliente", "Cliente de escritório"], ["funcionario", "Funcionário de empresa"]] as const;
const ERROS: Record<string, string> = {
  cpf_invalido: "CPF inválido. Confira os números.", cpf_ja_cadastrado: "Já existe conta com este CPF. Entre com o PIN ou toque em “Esqueci o PIN”.",
  email_invalido: "E-mail inválido. Ele é opcional: deixe em branco se preferir.", email_em_uso: "Este e-mail já está em outra conta.",
  muitas_tentativas: "Muitas tentativas. Tente de novo em uma hora.", aceite_termos_obrigatorio: "Aceite os termos de uso para continuar.",
};

/** Entrada única: CPF + PIN. Primeiro acesso cria a conta na mesma tela. Esqueceu: código no e-mail só para trocar o PIN, ou suporte. */
export default function EntrarPin() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signIn } = useAuth();
  const { modo: modoParam } = useLocalSearchParams<{ modo?: string }>();
  const [modo, setModo] = useState<Modo>(modoParam === "criar" ? "criar" : "entrar");
  const [cpf, setCpf] = useState("");
  const [pin, setPin] = useState("");
  const [pin2, setPin2] = useState("");
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [convEmail, setConvEmail] = useState("");
  useEffect(() => { AsyncStorage.getItem("convite_email").then((e) => { if (e) { setConvEmail(e); setEmail(e); } }); }, []);  // convite exige o e-mail convidado
  const [aceite, setAceite] = useState(false);
  const [perfil, setPerfil] = useState<string | null>(null);  // perfil escolhido antes do cadastro (aplicado à conta nova)
  const [trocar, setTrocar] = useState(false);
  useEffect(() => { AsyncStorage.getItem("perfil_visitante").then(setPerfil); }, []);
  const mudarPerfil = (k: string) => { setPerfil(k); setTrocar(false); AsyncStorage.setItem("perfil_visitante", k).catch(() => {}); };
  const [codigo, setCodigo] = useState("");
  const [comSenha, setComSenha] = useState(false);  // entrar com CPF + PIN ou CPF + senha
  const [senha, setSenha] = useState("");
  const [senha2, setSenha2] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const so = (v: string, n: number) => v.replace(/\D/g, "").slice(0, n);
  const ir = (m: Modo) => { setMsg(null); setPin(""); setPin2(""); setSenha2(""); if (m === "criar") setComSenha(false); setModo(m); };

  const entrar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = comSenha ? await api<any>("/auth/senha/entrar", { method: "POST", body: JSON.stringify({ cpf, senha }) })
        : await api<any>("/auth/pin/entrar", { method: "POST", body: JSON.stringify({ cpf, pin }) });
      await signIn(r.session_token, r.user);
    }
    catch (e: any) {
      setMsg({ ok: false, t: String(e?.message || "").includes("muitas_tentativas") ? "Muitas tentativas. Aguarde 15 minutos e tente de novo."
        : String(e?.message || "").includes("conta_bloqueada") ? "Sua conta está bloqueada. Fale com a equipe pelo e-mail de suporte."
        : comSenha ? "Não foi possível entrar com esses dados. Confira o CPF e a senha. Sem senha? Entre com o PIN." : ERRO });
    } finally { setBusy(false); }
  };
  const criar = async () => {
    if (pin !== pin2) { setMsg({ ok: false, t: "Os dois PINs não são iguais." }); return; }
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/auth/pin/criar-conta", { method: "POST", body: JSON.stringify({ cpf, nome: nome.trim(), pin, email: email.trim() || null, aceite }) });
      await signIn(r.session_token, r.user);
    } catch (e: any) { const k = Object.keys(ERROS).find((x) => String(e?.message || "").includes(x)); setMsg({ ok: false, t: k ? ERROS[k] : "Não foi possível criar o acesso agora." }); }
    finally { setBusy(false); }
  };
  const pedir = async () => {
    setBusy(true); setMsg(null);
    await api("/auth/pin/redefinir/pedir", { method: "POST", body: JSON.stringify({ cpf, email: email.trim() || null, para: comSenha ? "senha" : "pin" }) }).catch(() => {});
    setBusy(false); setModo("confirmar"); setPin("");
    setMsg({ ok: true, t: "Se houver uma conta com este CPF e e-mail cadastrado, enviamos um código de 6 dígitos. Ele vale 10 minutos. Sem e-mail na conta? Fale com o suporte." });
  };
  const confirmar = async () => {
    if (comSenha) {  // senha esquecida: mesmo código do e-mail, nova senha
      if (senha !== senha2) { setMsg({ ok: false, t: "As duas senhas não são iguais." }); return; }
      setBusy(true); setMsg(null);
      try { await api("/auth/senha/redefinir/confirmar", { method: "POST", body: JSON.stringify({ cpf, codigo, senha }) }); setModo("entrar"); setCodigo(""); setSenha(""); setSenha2(""); setMsg({ ok: true, t: "Senha salva. Agora entre com o seu CPF e a senha." }); }
      catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("senha_fraca") ? "Use pelo menos 8 caracteres, com letras e números." : "Código inválido ou expirado. Peça um novo código." }); }
      finally { setBusy(false); }
      return;
    }
    if (pin !== pin2) { setMsg({ ok: false, t: "Os dois PINs não são iguais." }); return; }
    setBusy(true); setMsg(null);
    try { await api("/auth/pin/redefinir/confirmar", { method: "POST", body: JSON.stringify({ cpf, codigo, pin, email: email.trim() || null }) }); setModo("entrar"); setCodigo(""); setPin(""); setMsg({ ok: true, t: "PIN salvo. Agora entre com o seu CPF e o PIN." }); }
    catch { setMsg({ ok: false, t: "Código inválido ou expirado. Peça um novo código." }); } finally { setBusy(false); }
  };
  const cpfOk = cpf.replace(/\D/g, "").length === 11;
  const pode = modo === "entrar" ? cpfOk && (comSenha ? senha.length >= 8 : pin.length >= 4) : modo === "criar" ? cpfOk && nome.trim().length >= 3 && pin.length >= 4 && pin2.length >= 4 && aceite
    : modo === "pedir" ? cpfOk : cpfOk && codigo.length === 6 && (comSenha ? senha.length >= 8 && senha2.length >= 8 : pin.length >= 4 && pin2.length >= 4);
  const acao = { entrar, criar, pedir, confirmar }[modo];
  const rot = { entrar: "Entrar", criar: "Criar acesso e entrar", pedir: "Enviar código para o e-mail", confirmar: comSenha ? "Salvar senha" : "Salvar PIN" }[modo];
  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.root}>
      <ScrollView contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Logo size={44} horizontal />
        <OfficialBanner testID="pin-official-banner" />
        <Text style={s.h1} accessibilityRole="header" testID="pin-titulo">{comSenha && modo !== "criar" ? { entrar: "Entrar com CPF e senha", pedir: "Esqueci a senha", confirmar: "Escolher uma senha nova", criar: "" }[modo] : TITULO[modo]}</Text>
        <Text style={s.lead}>{comSenha && modo !== "criar" ? LEAD_SENHA[modo] : LEAD[modo]}</Text>
        {modo === "entrar" ? (
          <Pressable testID="pin-gratis-destaque" onPress={() => router.push("/gratis" as any)} style={s.gratis} accessibilityRole="button">
            <Text style={s.gratisT}>Usar grátis, sem conta</Text>
            <Text style={s.gratisS}>Descobrir o seu direito, aprender a usar o Meu INSS e conhecer os serviços, sem cadastro.</Text>
          </Pressable>
        ) : null}
        <Text style={s.label}>CPF</Text>
        <TextInput testID="pin-cpf" value={cpf} onChangeText={(v) => { const d = v.replace(/\D/g, "").slice(0, 11); setCpf(d.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2")); }} placeholder="000.000.000-00" placeholderTextColor={colors.muted} keyboardType="number-pad" style={s.input} />
        {modo === "criar" && !convEmail ? (
          <View style={s.perfilBox} testID="pin-perfil">
            <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.sm }}>
              <View style={{ flex: 1 }}>
                <Text style={s.small}>Perfil da conta</Text>
                <Text style={s.perfilT} testID="pin-perfil-nome">{PERFIS.find(([k]) => k === perfil)?.[1] || "Escolha o perfil"}</Text>
              </View>
              <Pressable testID="pin-perfil-trocar" onPress={() => setTrocar(!trocar)} style={s.link} accessibilityRole="button"><Text style={s.linkT}>{perfil ? "Trocar" : "Escolher"}</Text></Pressable>
            </View>
            {trocar || !perfil ? (
              <View style={s.modos} accessibilityRole="radiogroup">
                {PERFIS.map(([k, t]) => (
                  <Pressable key={k} testID={`pin-perfil-${k}`} onPress={() => mudarPerfil(k)} style={[s.chip, perfil === k && s.modoOn]} accessibilityRole="radio" accessibilityState={{ checked: perfil === k }}>
                    <Text style={[s.modoT, { fontSize: 16, textAlign: "center" }, perfil === k && { color: colors.onBrandPrimary }]}>{t}</Text>
                  </Pressable>
                ))}
              </View>
            ) : null}
            <Text style={s.small}>Define os serviços que você vai ver. Depois de criada a conta, o perfil não muda.</Text>
          </View>
        ) : null}
        {modo === "criar" ? (<>
          <Text style={s.label}>Nome completo</Text>
          <TextInput testID="pin-nome" value={nome} onChangeText={setNome} placeholder="Como está no documento" placeholderTextColor={colors.muted} autoCapitalize="words" style={s.input} />
          <Text style={s.label}>{convEmail ? "E-mail do convite (precisa ser este para entrar no escritório)" : "E-mail (opcional)"}</Text>
          <TextInput testID="pin-email" value={email} onChangeText={setEmail} placeholder="Para recibos e para recuperar o PIN" placeholderTextColor={colors.muted} keyboardType="email-address" autoCapitalize="none" style={s.input} />
        </>) : null}
        {modo === "pedir" ? (<>
          <Text style={s.label}>E-mail (só se a sua conta é antiga e ainda não tem CPF)</Text>
          <TextInput testID="pin-email-antiga" value={email} onChangeText={setEmail} placeholder="O e-mail que você usava para entrar" placeholderTextColor={colors.muted} keyboardType="email-address" autoCapitalize="none" style={s.input} />
        </>) : null}
        {modo === "confirmar" ? (<>
          <Text style={s.label}>Código do e-mail</Text>
          <TextInput testID="pin-codigo" value={codigo} onChangeText={(v) => setCodigo(so(v, 6))} keyboardType="number-pad" maxLength={6} textContentType="oneTimeCode" style={s.input} />
        </>) : null}
        {modo === "entrar" ? (
          <View style={s.modos} accessibilityRole="radiogroup">
            {([[false, "Com PIN"], [true, "Com senha"]] as const).map(([v, t]) => (
              <Pressable key={t} testID={v ? "pin-modo-senha" : "pin-modo-pin"} onPress={() => { setComSenha(v); setMsg(null); }} style={[s.modo, comSenha === v && s.modoOn]} accessibilityRole="radio" accessibilityState={{ checked: comSenha === v }}>
                <Text style={[s.modoT, comSenha === v && { color: colors.onBrandPrimary }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
        ) : null}
        {modo === "confirmar" && comSenha ? (<>
          <Text style={s.label}>Nova senha (8 ou mais, letras e números)</Text>
          <TextInput testID="pin-senha-nova" value={senha} onChangeText={setSenha} secureTextEntry autoCapitalize="none" autoCorrect={false} maxLength={72} style={s.input} />
          <Text style={s.label}>Repita a nova senha</Text>
          <TextInput testID="pin-senha-nova2" value={senha2} onChangeText={setSenha2} secureTextEntry autoCapitalize="none" autoCorrect={false} maxLength={72} style={s.input} />
        </>) : modo === "entrar" && comSenha ? (<>
          <Text style={s.label}>Senha</Text>
          <TextInput testID="pin-senha" value={senha} onChangeText={setSenha} secureTextEntry autoCapitalize="none" autoCorrect={false} maxLength={72} style={s.input} onSubmitEditing={entrar} />
          <Text style={s.small}>Ainda não tem senha? Entre com o PIN e crie em Conta {">"} PIN e senha.</Text>
        </>) : modo !== "pedir" ? (<>
          <Text style={s.label}>{modo === "entrar" ? "PIN" : "Escolha o PIN (4 a 6 números)"}</Text>
          <TextInput testID="pin-pin" value={pin} onChangeText={(v) => setPin(so(v, 6))} keyboardType="number-pad" secureTextEntry maxLength={6} style={[s.input, s.pin]} onSubmitEditing={modo === "entrar" ? entrar : undefined} />
        </>) : null}
        {modo === "criar" || (modo === "confirmar" && !comSenha) ? (<>
          <Text style={s.label}>Repita o PIN</Text>
          <TextInput testID="pin-pin2" value={pin2} onChangeText={(v) => setPin2(so(v, 6))} keyboardType="number-pad" secureTextEntry maxLength={6} style={[s.input, s.pin]} />
        </>) : null}
        {modo === "criar" ? (<>
          <Pressable testID="pin-aceite" onPress={() => setAceite(!aceite)} style={s.aceite} accessibilityRole="checkbox" accessibilityState={{ checked: aceite }}>
            <View style={[s.box, aceite && s.boxOn]}>{aceite ? <Text style={s.check}>✓</Text> : null}</View>
            <Text style={[s.small, { flex: 1 }]}>Li e aceito os <Text style={s.linkIn} onPress={() => Linking.openURL(TERMS_URL)}>termos de uso</Text> e a <Text style={s.linkIn} onPress={openPrivacy}>política de privacidade</Text>.</Text>
          </Pressable>
        </>) : null}
        <Pressable testID="pin-acao" disabled={!pode || busy} onPress={acao} style={[s.btn, (!pode || busy) && { opacity: 0.5 }]} accessibilityRole="button">
          <Text style={s.btnT}>{busy ? "Aguarde..." : rot}</Text>
        </Pressable>
        {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID="pin-msg">{msg.t}</Text> : null}
        {modo === "entrar" ? (<>
          <Pressable testID="pin-criar" onPress={() => ir("criar")} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Criar meu acesso</Text></Pressable>
          <Pressable testID="pin-esqueci" onPress={() => ir("pedir")} style={s.link}><Text style={s.linkT}>{comSenha ? "Esqueci a senha" : "Esqueci o PIN"}</Text></Pressable>
        </>) : (
          <Pressable testID="pin-voltar-entrar" onPress={() => ir("entrar")} style={s.link}><Text style={s.linkT}>Voltar para entrar</Text></Pressable>
        )}
        {modo === "pedir" || modo === "confirmar" ? (
          <Pressable testID="pin-suporte" onPress={() => router.push("/(auth)/ajuda" as any)} style={s.link}><Text style={s.linkT}>Sem acesso ao e-mail? Falar com o suporte</Text></Pressable>
        ) : null}
        <Pressable testID="pin-gratis" onPress={() => router.push("/gratis" as any)} style={s.link}><Text style={s.linkT}>Usar os serviços grátis sem conta</Text></Pressable>
        <Pressable testID="go-admin-login" onPress={() => router.push("/(auth)/admin-login" as any)} style={s.link}><Text style={s.equipe}>Acesso da equipe</Text></Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  modos: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { flexGrow: 1, flexBasis: "45%", minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  perfilBox: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  perfilT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  modo: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  modoOn: { backgroundColor: colors.brandPrimary },
  modoT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { flexGrow: 1, gap: spacing.md, paddingHorizontal: spacing.lg, width: "100%", maxWidth: 520, alignSelf: "center" },
  h1: { fontSize: 30, lineHeight: 38, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginBottom: -spacing.xs },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  pin: { fontSize: 28, letterSpacing: 10, textAlign: "center" },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  small: { fontSize: 16, lineHeight: 20, color: colors.muted },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  gratis: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.success, backgroundColor: colors.surfaceSecondary, minHeight: 72, justifyContent: "center" },
  gratisT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.success },
  gratisS: { fontSize: fontSize.sm, lineHeight: 20, color: colors.onSurface },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary, textAlign: "center" },
  linkIn: { color: colors.brandPrimary, fontWeight: "700" },
  equipe: { fontSize: 16, color: colors.muted },
  aceite: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  box: { width: 28, height: 28, borderRadius: 6, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary },
  check: { color: colors.onBrandPrimary, fontWeight: "800" },
});
