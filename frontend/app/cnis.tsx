import { useCallback, useEffect, useRef, useState } from "react";
import { AiNotice } from "@/src/components/AiNotice";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { GovConsent } from "@/src/components/GovConsent";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { useConfig } from "@/src/utils/config";
import { uploadForm } from "@/src/utils/upload";
import { streamSSE } from "@/src/utils/stream";
import { PreviewNotice } from "@/src/components/PreviewNotice";
import { SpecialWorkQuestion, SpecialWork } from "@/src/components/SpecialWorkQuestion";
import { ReportAnswer } from "@/src/components/ReportAnswer";
import { GovWarning } from "@/src/components/GovWarning";

const STEPS = [
  "Abra o aplicativo ou o site Meu INSS (meu.inss.gov.br).",
  "Toque em “Entrar com gov.br” e digite o seu CPF e a sua senha. Não tem senha? Toque em “Criar conta” e siga as instruções.",
  "Na tela inicial, toque em “Extrato de Contribuição (CNIS)”. Se não achar, escreva “CNIS” na busca.",
  "Escolha “Relações Previdenciárias e Remunerações” — é a versão completa, com todos os seus trabalhos e salários.",
  "Toque em “Baixar PDF”. O arquivo fica guardado no seu celular, na pasta Downloads (ou Arquivos, no iPhone).",
  "Volte aqui e toque em “Enviar meu CNIS”. Escolha o arquivo que você acabou de baixar.",
];

type Vinculo = { empresa: string; inicio: string; fim: string; ocupacao: string; possivel_especial: boolean; motivo: string; funcao: string; confirmado: boolean };

/** Aposentadoria por tempo de contribuição: envio do CNIS, confirmação das funções e análise das regras. */
export default function Cnis({ embedded = false }: { embedded?: boolean }) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [busy, setBusy] = useState<"up" | "calc" | "pay" | "book" | "auth" | null>(null);
  const [authOk, setAuthOk] = useState(false);
  const [status, setStatus] = useState<any>(null);
  const [docId, setDocId] = useState<string | null>(null);
  const [vinculos, setVinculos] = useState<Vinculo[] | null>(null);
  const [sexo, setSexo] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [showGov, setShowGov] = useState(false);
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [has2fa, setHas2fa] = useState<boolean | null>(null);
  const [consent, setConsent] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [special, setSpecial] = useState<SpecialWork | null>(null);
  const saveSpecial = (v: SpecialWork) => { setSpecial(v); setErr(null); api("/special-work", { method: "POST", body: JSON.stringify(v) }).catch(() => {}); };
  const cnisPrice = Number(useConfig()?.price_cnis_support ?? 100).toFixed(2).replace(".", ",");
  const { apoio } = useLocalSearchParams<{ apoio?: string }>();
  const scrollRef = useRef<ScrollView>(null);
  const [helpY, setHelpY] = useState<number | null>(null);
  useEffect(() => { if (apoio === "1") setShowGov(true); }, [apoio]);
  const scrolled = useRef(false);
  useEffect(() => {
    if (apoio === "1" && helpY != null && !scrolled.current) { scrolled.current = true; setTimeout(() => scrollRef.current?.scrollTo({ y: helpY, animated: true }), 300); }
  }, [apoio, helpY]);

  useFocusEffect(useCallback(() => {
    api<any>("/cnis/support").then((s) => { setStatus(s); setSexo((x) => x ?? s.sexo); setSpecial((x) => x ?? s.special_work ?? null); if (s.gov_login) setLogin(s.gov_login); }).catch(() => {});
  }, []));

  const readPeriods = async (id: string) => {
    setBusy("up"); setErr(null); setText(""); setVinculos(null); setDocId(id);
    try {
      const r = await api<any>(`/cnis/periods/${id}`, { method: "POST" });
      setSexo((x) => x ?? r.sexo);
      setVinculos(r.vinculos.map((v: any) => ({ ...v, funcao: v.ocupacao || "", confirmado: false })));
    } catch (e: any) {
      setErr(e.message === "cnis_ilegivel" ? "Não consegui ler esse PDF. Envie o CNIS baixado do Meu INSS (não foto)." : "Não foi possível ler o CNIS agora. Tente de novo.");
    } finally { setBusy(null); }
  };

  const send = async () => {
    setErr(null);
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const f = r.assets[0];
    setBusy("up");
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${t}` }, fields: { kind: "cnis" }, files: { file: { uri: f.uri, name: f.name || "cnis.pdf", mimeType: "application/pdf" } } });
      const doc = await res.json();
      if (!res.ok) throw new Error();
      await readPeriods(doc.doc_id);
    } catch { setErr("Não foi possível enviar o arquivo. Tente de novo."); setBusy(null); }
  };

  const calc = async () => {
    if (!docId) return;
    if (!sexo) return setErr("Escolha se você é homem ou mulher — as regras mudam.");
    if (!special) return setErr("Responda se você já trabalhou com risco à saúde (Sim ou Não).");
    const vs = vinculos || [];
    if (special.has && vs.length > 1 && !vs.some((v) => v.confirmado)) return setErr("Toque em qual trabalho foi com risco à saúde.");
    const funcao = special.has ? [...special.professions, special.other].filter(Boolean).join("; ") : "";
    setBusy("calc"); setErr(null); setText("");
    try {
      await streamSSE(`/cnis/analyze/${docId}`, { sexo, vinculos: vs.map(({ empresa, inicio, fim, confirmado }) => { const on = special.has && (vs.length === 1 || confirmado); return { empresa, inicio, fim, funcao: on ? funcao : "", confirmado: on }; }) }, (d) => setText((x) => x + d));
    } catch { setErr("Não foi possível calcular agora. Tente de novo."); }
    finally { setBusy(null); api<any>("/cnis/support").then(setStatus).catch(() => {}); }
  };

  const upd = (i: number, p: Partial<Vinculo>) => setVinculos((vs) => (vs || []).map((v, j) => (j === i ? { ...v, ...p } : v)));

  const support = async () => {
    setErr(null);
    if (!status?.gov_saved) {
      if (!login.trim() || !password) return setErr("Digite o CPF e a senha do Meu INSS (gov.br).");
      if (has2fa === null) return setErr("Responda se sua conta pede código no celular.");
      if (!consent) return setErr("Marque que você concorda com a guarda e o uso dos seus dados.");
    }
    setBusy("pay");
    try {
      if (!status?.gov_saved) {
        await api("/gov-credentials", { method: "POST", body: JSON.stringify({ login: login.trim(), password, has_2fa: has2fa, consent }) });
        setPassword("");
        setStatus((s: any) => ({ ...s, gov_saved: true, gov_login: login.trim() }));
      }
      const r = await api<any>("/cnis/support", { method: "POST" });
      setStatus((s: any) => ({ ...s, gov_saved: true, support: r }));
      setShowGov(false);
      if (r.invoice_url) Linking.openURL(r.invoice_url);
    } catch (e: any) {
      setErr(({ cpf_obrigatorio: "Cadastre seu CPF no Perfil antes de pedir o apoio.", gov_obrigatorio: "Informe o login do Meu INSS." } as any)[e.message] || "Pagamento indisponível agora. Tente mais tarde.");
    } finally { setBusy(null); }
  };

  const authorize = async () => {
    setBusy("auth"); setErr(null);
    try {
      const a = await api<any>("/cnis/support/authorize", { method: "POST", body: JSON.stringify({ accepted: true }) });
      setStatus((s: any) => ({ ...s, auth_text: null, support: { ...s.support, authorization: a } }));
    } catch { setErr("Não foi possível assinar agora. Tente de novo."); } finally { setBusy(null); }
  };

  const removeGov = async () => {
    if (!confirmDel) return setConfirmDel(true);
    setErr(null); setConfirmDel(false);
    try { await api("/gov-credentials", { method: "DELETE" }); setStatus((s: any) => ({ ...s, gov_saved: false, gov_login: null })); setLogin(""); setConsent(false); setShowGov(true); }
    catch { setErr("Não foi possível excluir. Tente de novo."); }
  };

  const prebook = async () => {
    setErr(null); setBusy("book");
    try {
      const r = await api<any>("/retirement/prebook", { method: "POST" });
      setStatus((s: any) => ({ ...s, alert: { ...s.alert, prebooked: true, has_adhesion: r.has_adhesion } }));
      if (!r.has_adhesion) router.push("/profissionais" as any);
    } catch { setErr("Não foi possível reservar agora. Tente de novo."); }
    finally { setBusy(null); }
  };

  const sup = status?.support;
  const alert = status?.alert;
  const alertDate = alert?.date ? alert.date.split("-").reverse().join("/") : "";
  const clean = text.replace(/\*\*/g, "").replace(/^#+\s*/gm, "").replace(/DATA_REGRA:.*$/m, "").trim();
  return (
    <View style={styles.root}>
      {embedded ? null : <ScreenHeader title="Aposentadoria por tempo" />}
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView ref={scrollRef} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
        <Text style={styles.lead}>Envie o seu CNIS (extrato do INSS). O app calcula seu tempo de contribuição, verifica tempo especial pela sua profissão e mostra a regra de aposentadoria mais perto para você.</Text>
        <AiNotice />

        {alert?.future && busy !== "calc" ? (
          <View style={styles.dateBox} testID="cnis-probable-date">
            <MaterialCommunityIcons name="calendar-star" size={36} color={colors.onBrandPrimary} />
            <Text style={styles.dateLabel}>Data provável da sua aposentadoria</Text>
            <Text style={styles.dateValue} testID="cnis-probable-date-value">{alertDate}</Text>
            {alert.rule ? <Text style={styles.dateLabel}>Regra: {alert.rule}</Text> : null}
            <Text style={styles.dateFine}>Você ainda não completou a regra. Esta data é uma previsão, contando que você continue contribuindo, e pode mudar conforme a documentação.</Text>
            {!alert.prebooked ? (
              <>
                <Text style={styles.dateFine}>Quer deixar tudo pronto? Escolha um advogado cadastrado ou use o pedido automatizado no dia em que você completar.</Text>
                <Pressable testID="cnis-prebook" onPress={prebook} disabled={busy === "book"} style={styles.dateBtn} accessibilityRole="button">
                  {busy === "book" ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={styles.dateBtnT}>Deixar meu pedido contratado para {alertDate}</Text>}
                </Pressable>
              </>
            ) : alert.has_adhesion ? (
              <Text style={styles.dateOk} testID="cnis-prebooked">✅ Pedido contratado. No dia {alertDate} vamos avisar você e apresentar o seu pedido.</Text>
            ) : (
              <Pressable testID="cnis-prebook-plan" onPress={() => router.push("/profissionais" as any)} style={styles.dateBtn} accessibilityRole="button">
                <Text style={styles.dateBtnT}>Escolher um advogado cadastrado para o pedido</Text>
              </Pressable>
            )}
          </View>
        ) : null}

        {sup?.status === "cnis_anexado" && sup.doc_id && !vinculos ? (
          <View style={styles.okBox} testID="cnis-team-ready">
            <MaterialCommunityIcons name="file-check" size={32} color={colors.success} />
            <Text style={styles.t}>O seu CNIS foi emitido.</Text>
            <PrimaryButton testID="cnis-team-analyze" title="Analisar meu CNIS" loading={busy === "up"} onPress={() => readPeriods(sup.doc_id)} />
          </View>
        ) : null}

        {!vinculos ? (
          <>
            <View style={styles.card} testID="cnis-guide">
              <Text style={styles.h}>Como baixar o seu CNIS, passo a passo</Text>
              <Text style={[styles.t, { flex: 0 }]}>O CNIS é o extrato do INSS com todos os seus trabalhos e contribuições. É de graça e leva uns 5 minutos.</Text>
              {STEPS.map((s, i) => (
                <View key={i} style={[styles.row, { alignItems: "flex-start" }]}><View style={styles.num}><Text style={styles.numT}>{i + 1}</Text></View><Text style={styles.t}>{s}</Text></View>
              ))}
              <PrimaryButton testID="cnis-open-meuinss" title="Abrir Meu INSS" variant="outline" onPress={() => Linking.openURL("https://meu.inss.gov.br")} />
            </View>
            <Text style={styles.h}>Já baixou? Envie aqui</Text>
            <PrimaryButton testID="cnis-send" title="Enviar meu CNIS (PDF)" loading={busy === "up"} onPress={send}
              icon={<MaterialCommunityIcons name="file-upload" size={26} color={colors.onBrandPrimary} />} />
            {busy === "up" ? <View style={styles.row}><ActivityIndicator color={colors.brandPrimary} /><Text style={styles.t}>Lendo seus vínculos no CNIS...</Text></View> : null}
          </>
        ) : (
          <View style={styles.card} testID="cnis-periods">
            <Text style={styles.h}>Só mais um pouco</Text>
            <Text style={styles.t}>Lemos {vinculos.length} trabalho(s) no seu CNIS. O CNIS não mostra qual era a sua profissão, por isso precisamos perguntar.</Text>
            <Text style={styles.label}>Você é:</Text>
            <View style={styles.row}>
              {[{ v: "F", l: "Mulher" }, { v: "M", l: "Homem" }].map((o) => (
                <Pressable key={o.v} testID={`cnis-sexo-${o.v}`} onPress={() => setSexo(o.v)} style={[styles.opt, sexo === o.v && styles.optOn]}>
                  <Text style={[styles.optText, sexo === o.v && { color: colors.onBrandPrimary }]}>{o.l}</Text>
                </Pressable>
              ))}
            </View>
            <SpecialWorkQuestion testID="cnis-special" initial={special} onDone={saveSpecial} />
            {special?.has && vinculos.length > 1 ? (
              <>
                <Text style={styles.label}>Em qual trabalho foi isso? Toque em um ou mais.</Text>
                {vinculos.map((v, i) => (
                  <Pressable key={i} testID={`cnis-vinculo-${i}`} onPress={() => upd(i, { confirmado: !v.confirmado })} style={[styles.vinc, styles.check, v.confirmado && { borderColor: colors.brandPrimary }]} accessibilityRole="checkbox" accessibilityState={{ checked: v.confirmado }}>
                    <MaterialCommunityIcons name={v.confirmado ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
                    <View style={{ flex: 1 }}>
                      <Text style={styles.vt}>{v.empresa || "Trabalho"}</Text>
                      <Text style={styles.fine2}>{v.inicio || "?"} até {v.fim || "hoje"}</Text>
                    </View>
                  </Pressable>
                ))}
              </>
            ) : null}
            <PrimaryButton testID="cnis-calc" title="Calcular minha aposentadoria" loading={busy === "calc"} onPress={calc}
              icon={<MaterialCommunityIcons name="calculator" size={26} color={colors.onBrandPrimary} />} />
            <PrimaryButton testID="cnis-restart" title="Enviar outro CNIS" variant="outline" onPress={() => { setVinculos(null); setText(""); setDocId(null); }} />
          </View>
        )}

        {err && !(showGov || status?.gov_saved) ? <Text style={styles.err} testID="cnis-error">{err}</Text> : null}
        {busy === "calc" && !clean ? <View style={styles.row}><ActivityIndicator color={colors.brandPrimary} /><Text style={styles.t}>Calculando todas as regras...</Text></View> : null}
        {clean ? (
          <View style={styles.card} testID="cnis-result">
            <Text style={styles.h}>Resultado (prévia)</Text>
            <Text style={styles.t}>{clean}</Text>
            {!busy ? <ListenButton text={clean} testID="cnis-listen" /> : null}
            {!busy ? <ReportAnswer screen="Resultado do CNIS" content={clean} testID="cnis-report" /> : null}
            {!busy && status?.alert?.date && !status.alert.notified ? (
              <View style={[styles.row, { alignItems: "flex-start" }]} testID="cnis-alert">
                <MaterialCommunityIcons name="bell-ring" size={26} color={colors.brandPrimary} />
                <Text style={styles.t}>Vamos te avisar no app e por e-mail no dia {status.alert.date.split("-").reverse().join("/")}, quando você completar a regra{status.alert.rule ? ` “${status.alert.rule}”` : ""}.</Text>
              </View>
            ) : null}
            <PreviewNotice testID="cnis-preview-notice" />
            <Text style={styles.fine}>Tempo especial considerado só pela profissão que você informou (Decretos 53.831/64 e 83.080/79), para períodos até 28/04/1995.</Text>
            {!busy && special?.has ? (
              <View style={styles.help} testID="cnis-ppp-offer">
                <Text style={styles.h}>Seu trabalho pode valer mais tempo</Text>
                <Text style={styles.t}>Você informou trabalho com risco à saúde. Com o PPP (documento da empresa) dá para saber se esse tempo conta a mais, inclusive depois de 1995.</Text>
                <PrimaryButton testID="cnis-go-ppp" title="Ver a análise do PPP" variant="secondary" onPress={() => router.push("/(tabs)/ppp")} />
              </View>
            ) : null}
          </View>
        ) : null}

        <View style={[styles.help, apoio === "1" && { borderColor: colors.brandPrimary, borderWidth: 3 }]} testID="cnis-help" onLayout={(e) => setHelpY(e.nativeEvent.layout.y)}>
          <Text style={styles.h}>{apoio === "1" ? "Emissão do CNIS pelo app" : "Não conseguiu emitir o CNIS?"}</Text>
          {sup ? (
            <>
              <Text style={styles.t} testID="cnis-support-status">Emissão do CNIS: {sup.status === "pago" && !sup.authorization ? "paga — falta assinar a autorização abaixo" : ({ aguardando_pagamento: "aguardando pagamento", pago: "paga — o seu CNIS será emitido e colocado aqui", cnis_anexado: "CNIS já emitido" } as any)[sup.status] || sup.status}.</Text>
              {sup.status === "pago" && !sup.authorization && status?.auth_text ? (
                <View style={styles.auth} testID="cnis-auth">
                  <Text style={styles.label}>Autorização de uso do Meu INSS em seu nome</Text>
                  <Text style={styles.authText} testID="cnis-auth-text">{status.auth_text}</Text>
                  <Pressable testID="cnis-auth-check" onPress={() => setAuthOk(!authOk)} style={styles.authCheck} accessibilityRole="checkbox" accessibilityState={{ checked: authOk }}>
                    <MaterialCommunityIcons name={authOk ? "checkbox-marked" : "checkbox-blank-outline"} size={36} color={colors.brandPrimary} />
                    <Text style={[styles.t, { flex: 1 }]}>Li e assino esta autorização. Sei que a data, a hora e o meu IP ficam registrados.</Text>
                  </Pressable>
                  <PrimaryButton testID="cnis-auth-sign" title="Assinar a autorização" disabled={!authOk} loading={busy === "auth"} onPress={authorize} />
                </View>
              ) : null}
              {sup.authorization ? <Text style={styles.fine2} testID="cnis-auth-done">Autorização assinada em {new Date(sup.authorization.at).toLocaleString("pt-BR")}.</Text> : null}
              {sup.status === "aguardando_pagamento" && sup.invoice_url ? <PrimaryButton testID="cnis-support-pay" title={`Abrir pagamento (R$ ${cnisPrice})`} variant="secondary" onPress={() => Linking.openURL(sup.invoice_url)} /> : null}
            </>
          ) : (
            <>
              <Text style={styles.t}>O app emite e analisa o CNIS pelo seu Meu INSS, com a sua autorização, por R$ {cnisPrice} — pague por boleto, cartão ou PIX.</Text>
              {showGov && !status?.gov_saved ? (
                <View style={{ gap: spacing.sm }} testID="cnis-gov-form">
                  <GovWarning testID="cnis-gov-warning" />
                  <Text style={styles.label}>CPF (login do Meu INSS / gov.br)</Text>
                  <TextInput testID="cnis-gov-login" style={styles.input} value={login} onChangeText={setLogin} keyboardType="number-pad" placeholder="000.000.000-00" placeholderTextColor={colors.muted} />
                  <Text style={styles.label}>Senha do Meu INSS (gov.br)</Text>
                  <PasswordInput testID="cnis-gov-password" style={styles.input} value={password} onChangeText={setPassword} placeholder="Sua senha" placeholderTextColor={colors.muted} />
                  <Text style={styles.label}>Sua conta pede um código no celular para entrar?</Text>
                  <View style={styles.row}>
                    {[{ v: true, l: "Sim" }, { v: false, l: "Não" }].map((o) => (
                      <Pressable key={o.l} testID={`cnis-2fa-${o.v ? "yes" : "no"}`} onPress={() => setHas2fa(o.v)} style={[styles.opt, has2fa === o.v && styles.optOn]}>
                        <Text style={[styles.optText, has2fa === o.v && { color: colors.onBrandPrimary }]}>{o.l}</Text>
                      </Pressable>
                    ))}
                  </View>
                  <GovConsent testID="cnis-gov-consent" value={consent} onChange={setConsent} />
                  <Text style={styles.fine}>Guardado com criptografia. Só a equipe vê.</Text>
                </View>
              ) : null}
              {status?.gov_saved ? (
                <View style={styles.row}>
                  <Text style={styles.fine2}>Login do Meu INSS já cadastrado ({status.gov_login}).</Text>
                  <Pressable testID="cnis-gov-delete" onPress={removeGov} style={styles.link} accessibilityRole="button"><Text style={styles.linkT}>{confirmDel ? "Confirmar exclusão" : "Excluir"}</Text></Pressable>
                </View>
              ) : null}
              {err && (showGov || status?.gov_saved) ? <Text style={styles.err} testID="cnis-support-error">{err}</Text> : null}
              <PrimaryButton testID="cnis-support" title={showGov || status?.gov_saved ? `Pagar R$ ${cnisPrice} e pedir a emissão` : `Pedir a emissão automatizada do CNIS (R$ ${cnisPrice})`} variant="secondary" loading={busy === "pay"}
                onPress={() => (showGov || status?.gov_saved ? support() : setShowGov(true))} />
            </>
          )}
        </View>
      </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  auth: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  authText: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  authCheck: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", minHeight: 56 },
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  okBox: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.success },
  help: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  num: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { color: colors.onBrandPrimary, fontWeight: "800" },
  t: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  vinc: { gap: 6, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  vt: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
  opt: { flex: 1, minHeight: 56, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  optOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  optText: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  fine: { fontSize: 12, color: colors.muted, fontStyle: "italic" },
  fine2: { flex: 1, fontSize: fontSize.sm, color: colors.muted },
  link: { minHeight: 44, paddingHorizontal: spacing.sm, justifyContent: "center" },
  linkT: { color: colors.error, fontWeight: "800", fontSize: fontSize.base, textDecorationLine: "underline" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
  dateBox: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center" },
  dateLabel: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center" },
  dateValue: { fontSize: fontSize.xxl, fontWeight: "900", color: colors.accent },
  dateFine: { fontSize: fontSize.sm, color: colors.onBrandPrimary, lineHeight: 22, textAlign: "center" },
  dateOk: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center", lineHeight: 26 },
  dateBtn: { alignSelf: "stretch", minHeight: 56, borderRadius: radius.md, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  dateBtnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },
});
