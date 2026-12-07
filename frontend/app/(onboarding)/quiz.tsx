import { useCallback, useEffect, useState } from "react";
import { AiNotice } from "@/src/components/AiNotice";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import * as ImagePicker from "expo-image-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useAuth } from "@/src/utils/auth";
import { useConfig } from "@/src/utils/config";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { OfertasPagas } from "@/src/components/home/OfertasPagas";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { UnderstandTools } from "@/src/components/UnderstandTools";
import { ReportAnswer } from "@/src/components/ReportAnswer";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { LaudoCheck, type LaudoCheckData } from "@/src/components/LaudoCheck";

type Step =
  | { tipo: "pergunta"; texto: string; ajuda?: string }
  | { tipo: "foto"; texto: string; documento?: string }
  | { tipo: "deficiencia"; texto: string }
  | { tipo: "atrasados"; texto: string }
  | { tipo: "resultado"; benefit_key: string; benefit_name: string; elegivel?: boolean; explicacao: string; documentos: string[]; proximos_passos: string[]; plano_ideal?: string; regras_cumpridas?: string[]; data_requisitos?: string; deficiencia_desde?: string; motivo_plano?: string;
      orientar_contribuicao?: boolean; contribuicao?: { salario_minimo: number; v11: number; v20: number; v5: number };
    };

const brl = (n: number) => `R$ ${Number(n || 0).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`;

const DEF_TYPES = [
  { key: "Física", icon: "wheelchair-accessibility", desc: "Dificuldade para andar, mexer braços, pernas ou mãos" },
  { key: "Visual", icon: "eye-off", desc: "Cegueira ou enxerga muito pouco" },
  { key: "Auditiva", icon: "ear-hearing-off", desc: "Surdez ou escuta muito pouco" },
  { key: "Intelectual", icon: "head-cog", desc: "Dificuldade para aprender, entender ou decidir" },
  { key: "Mental ou psicológica", icon: "head-heart", desc: "Esquizofrenia, depressão grave, bipolaridade e outras" },
  { key: "Autismo (TEA)", icon: "puzzle", desc: "Transtorno do espectro autista" },
  { key: "Doença grave ou crônica", icon: "hospital-box", desc: "Câncer, HIV, doença do coração, rins e outras" },
] as const;

const CADUNICO_STEPS = [
  "Procure o CRAS ou o setor do CadÚnico da prefeitura da sua cidade.",
  "Leve RG ou certidão e CPF de todas as pessoas que moram na casa, comprovante de endereço e comprovantes de renda.",
  "Quem dá as informações é o responsável pela família (de preferência uma mulher, com 16 anos ou mais).",
  "Informe que alguém da casa vai pedir o BPC/LOAS, e o tipo de deficiência, se houver.",
  "Atualize o cadastro sempre que mudar algo na casa e, no máximo, a cada 2 anos.",
];

export default function Quiz() {
  const insets = useSafeAreaInsets();
  const [quizId, setQuizId] = useState<string | null>(null);
  const [chave, setChave] = useState<string | null>(null);  // análise sem cadastro: chave do visitante
  const { user } = useAuth();
  const qp = useLocalSearchParams<{ resgatar?: string; modo?: string }>();
  const adv = qp.modo === "advogado";  // triagem do advogado: perguntas sobre o caso do cliente, em linguagem técnica
  const [step, setStep] = useState<Step | null>(null);
  const [count, setCount] = useState(0);
  const [busy, setBusy] = useState<string | null>("Preparando as perguntas...");
  const [error, setError] = useState<string | null>(null);
  const [camDenied, setCamDenied] = useState(false);
  const [noLaudo, setNoLaudo] = useState(false);
  const [noCnis, setNoCnis] = useState(false);
  const cnisPrice = Number(useConfig()?.price_cnis_support ?? 100).toFixed(2).replace(".", ",");
  const guiaPrice = Number(useConfig()?.price_guia_support ?? 50).toFixed(2).replace(".", ",");
  const router = useRouter();
  const isLaudo = step?.tipo === "foto" && (step.documento === "laudo" || /laudo|atestado/i.test(step.texto));
  const isCnis = step?.tipo === "foto" && !isLaudo && (step.documento === "cnis" || /cnis/i.test(step.texto));
  const [defSel, setDefSel] = useState<string[]>([]);
  const [laudoCheck, setLaudoCheck] = useState<LaudoCheckData | null>(null);
  const [adEnd, setAdEnd] = useState("");
  const [adErr, setAdErr] = useState<string | null>(null);
  const sendAtrasados = () => {
    const m = adEnd.trim().match(/^(\d{1,2})\/(\d{4})$/);
    if (!m || Number(m[1]) < 1 || Number(m[1]) > 12) return setAdErr("Digite o mês e o ano assim: 05/2023");
    setAdErr(null);
    answer(`fim=${m[1]}/${m[2]}`);
  };
  useEffect(() => { setNoLaudo(false); setNoCnis(false); setDefSel([]); }, [step]);
  const toggleDef = (k: string) => setDefSel((s) => (s.includes(k) ? s.filter((x) => x !== k) : [...s, k]));
  const [perfil, setPerfil] = useState<{ nascimento: string; sexo: "F" | "M" | null; recebe_beneficio: boolean | null; pedido_negado: boolean | null } | null>({ nascimento: "", sexo: null, recebe_beneficio: null, pedido_negado: null });
  const start = useCallback(async (dados?: any) => {
    setError(null); setBusy("Preparando as perguntas...");
    try {
      const r = await api<{ quiz_id: string; step: Step; count: number }>("/ai/quiz/start", { method: "POST", body: JSON.stringify({ ...(dados || {}), ...(adv ? { modo: "advogado" } : {}) }) });
      setQuizId(r.quiz_id); setStep(r.step); setCount(r.count); setChave((r as any).chave || null);
    } catch { setError("Não foi possível começar. Tente de novo."); } finally { setBusy(null); }
  }, [adv]);
  // depois do cadastro: a análise feita como visitante passa para a conta e mostra o resultado
  useEffect(() => {
    if (!user || !qp.resgatar) return;
    AsyncStorage.getItem("quiz_pendente").then(async (raw) => {
      if (!raw) return;
      const p = JSON.parse(raw);
      setPerfil(null); setBusy("Abrindo o seu resultado...");
      try { const r = await api<any>(`/ai/quiz/${p.quiz_id}/resgatar`, { method: "POST", body: JSON.stringify({ answer: "resgatar", chave: p.chave }) }); setQuizId(r.quiz_id); setStep(r.step); setCount(r.count); setChave(null); }
      catch { setError("Não encontramos a análise. Faça de novo, leva poucos minutos."); }
      finally { setBusy(null); AsyncStorage.removeItem("quiz_pendente"); }
    });
  }, [user, qp.resgatar]);
  const entrarParaVer = async () => {
    await AsyncStorage.setItem("quiz_pendente", JSON.stringify({ quiz_id: quizId, chave }));
    await AsyncStorage.setItem("apos_login", `/(onboarding)/quiz?resgatar=1${adv ? "&modo=advogado" : ""}`);
    router.push("/(auth)/pin" as any);
  };
  const nascOk = /^\d{2}\/\d{2}\/\d{4}$/.test(perfil?.nascimento || "");
  const comecar = () => { const d = perfil; setPerfil(null); start({ ...d, nascimento: nascOk ? d?.nascimento : null }); };

  const answer = async (a: string, docId?: string) => {
    if (!quizId) return;
    setError(null); setBusy("Pensando na próxima pergunta...");
    try {
      const r = await api<{ step: Step; count: number }>(`/ai/quiz/${quizId}/answer`, { method: "POST", body: JSON.stringify({ answer: a, doc_id: docId, chave }) });
      setStep(r.step); setCount(r.count);
    } catch { setError("Não foi possível continuar. Tente de novo."); } finally { setBusy(null); }
  };

  const sendPhoto = async (fromCamera: boolean) => {
    if (adv) { setError("Na triagem do cliente, envie os documentos dele no caso, dentro do escritório. Toque em “Não tenho esse documento agora” para seguir."); return; }
    if (!user) { setError("Para enviar a foto do documento, entre ou crie sua conta grátis. Você também pode tocar em “Não tenho esse documento agora” e seguir."); return; }
    if (fromCamera) {
      let perm = await ImagePicker.getCameraPermissionsAsync();
      if (!perm.granted && perm.canAskAgain) perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) { setCamDenied(true); return; }
    }
    setCamDenied(false);
    const r = fromCamera
      ? await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 0.6 })
      : await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.6 });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy("Enviando e lendo a foto...");
    try {
      const token = await getToken();
      const kind = step && step.tipo === "foto" && step.documento ? step.documento : "outros";
      const res = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${token}` }, fields: { kind }, files: { file: { uri: a.uri, name: a.fileName || "foto.jpg", mimeType: a.mimeType || "image/jpeg" } } });
      if (!res.ok) throw new Error();
      const doc = await res.json();
      const an = await api<{ laudo_check?: LaudoCheckData | null; problema?: any }>(`/documents/${doc.doc_id}/analyze`, { method: "POST" }).catch(() => null);
      if (an?.problema) { setBusy(null); setError(`${an.problema.titulo}. ${an.problema.texto}${an.problema.dica ? ` Dica: ${an.problema.dica}` : ""}`); return; }  // aviso antes de seguir
      setLaudoCheck(an?.laudo_check || null);
      await answer("foto", doc.doc_id);
    } catch { setBusy(null); setError("Não foi possível enviar a foto. Tente de novo."); }
  };

  const helpStep = step?.tipo === "resultado" ? "Resultado da triagem" : "Identificar o pedido";

  return (
    <View style={styles.root}>
      <ScreenHeader title={adv ? (step?.tipo === "resultado" ? "Resultado da triagem" : "Triagem do caso do cliente") : step?.tipo === "resultado" ? "Seu resultado" : "Descobrir meu pedido"} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl, flexGrow: 1 }}>
        <AiNotice />
        {step && step.tipo !== "resultado" ? <Text style={styles.counter} testID="quiz-counter">Pergunta {count + 1}</Text> : null}

        {laudoCheck && !busy ? <LaudoCheck check={laudoCheck} testID="quiz-laudo-check" /> : null}
        {perfil ? (
          <View style={{ gap: spacing.md }} testID="quiz-perfil">
            <Text style={styles.question} accessibilityRole="header">Antes de começar</Text>
            <Text style={styles.help}>{adv ? "Dados do cliente que definem a regra aplicável: idade e sexo (regras de transição), benefício ativo (revisão) e indeferimento anterior (recurso ou ação)." : "Estes dados mudam as regras do INSS para você: idade e sexo definem a aposentadoria, e o benefício atual ou um pedido negado abrem revisão e recurso."}</Text>
            <Text style={styles.help}>{adv ? "Data de nascimento do cliente" : "Data de nascimento"}</Text>
            <TextInput testID="quiz-nascimento" style={styles.input} value={perfil.nascimento} placeholder="dd/mm/aaaa" placeholderTextColor={colors.muted} keyboardType="number-pad" maxLength={10}
              onChangeText={(v) => { const d = v.replace(/\D/g, "").slice(0, 8); setPerfil({ ...perfil, nascimento: d.length > 4 ? `${d.slice(0, 2)}/${d.slice(2, 4)}/${d.slice(4)}` : d.length > 2 ? `${d.slice(0, 2)}/${d.slice(2)}` : d }); }} />
            {([[adv ? "Sexo do cliente" : "Sexo", "sexo", [["F", "Feminino"], ["M", "Masculino"]]], [adv ? "O cliente já recebe benefício do INSS?" : "Você já recebe algum benefício do INSS?", "recebe_beneficio", [[true, "Sim"], [false, "Não"]]], [adv ? "O cliente teve pedido indeferido pelo INSS?" : "Algum pedido seu foi negado pelo INSS?", "pedido_negado", [[true, "Sim"], [false, "Não"]]]] as const).map(([t, k, ops]) => (
              <View key={k} style={{ gap: spacing.xs }}>
                <Text style={styles.help}>{t}</Text>
                <View style={{ flexDirection: "row", gap: spacing.sm }}>
                  {ops.map(([v, l]) => (
                    <Pressable key={String(v)} testID={`quiz-${k}-${String(v)}`} accessibilityRole="radio" accessibilityState={{ selected: (perfil as any)[k] === v }} onPress={() => setPerfil({ ...perfil, [k]: v } as any)}
                      style={[styles.smallBtn, { flex: 1, borderWidth: 1, borderColor: (perfil as any)[k] === v ? colors.brandPrimary : colors.border, borderRadius: radius.sm, backgroundColor: (perfil as any)[k] === v ? colors.brandTertiary : colors.surface }]}>
                      <Text style={styles.smallText}>{l}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
            ))}
            <PrimaryButton testID="quiz-perfil-continuar" title={adv ? "Começar a triagem" : "Começar as perguntas"} disabled={!nascOk || !perfil.sexo} onPress={comecar} />
          </View>
        ) : busy ? (
          <View style={styles.busy} testID="quiz-busy"><ActivityIndicator size="large" color={colors.brandPrimary} /><Text style={styles.busyText}>{busy}</Text></View>
        ) : step?.tipo === "pergunta" ? (
          <View style={{ gap: spacing.md }}>
            <Text style={styles.question} testID="quiz-question" accessibilityRole="header">{step.texto}</Text>
            {step.ajuda ? <Text style={styles.help}>{step.ajuda}</Text> : null}
            <ReportAnswer screen="Perguntas da triagem" content={`${step.texto}${step.ajuda ? "\n" + step.ajuda : ""}`} testID={`quiz-report-${count}`} />
            <Pressable testID="quiz-yes" accessibilityRole="button" accessibilityLabel="Responder sim" style={[styles.bigBtn, { backgroundColor: colors.brandSecondary }]} onPress={() => answer("sim")}>
              <MaterialCommunityIcons name="check-bold" size={36} color={colors.onBrandSecondary} /><Text style={styles.bigText}>Sim</Text>
            </Pressable>
            <Pressable testID="quiz-no" accessibilityRole="button" accessibilityLabel="Responder não" style={[styles.bigBtn, { backgroundColor: colors.brandPrimary }]} onPress={() => answer("nao")}>
              <MaterialCommunityIcons name="close-thick" size={36} color={colors.onBrandPrimary} /><Text style={styles.bigText}>Não</Text>
            </Pressable>
            <Pressable testID="quiz-dont-know" accessibilityRole="button" style={styles.smallBtn} onPress={() => answer("nao_sei")}><Text style={styles.smallText}>Não sei</Text></Pressable>
            <UnderstandTools key={step.texto} text={step.texto} extra={step.ajuda} helpStep={step.texto} testID="quiz-understand" />
          </View>
        ) : step?.tipo === "deficiencia" ? (
          <View style={{ gap: spacing.md }} testID="quiz-def">
            <Text style={styles.question} testID="quiz-def-question" accessibilityRole="header">{step.texto || "Qual é o tipo da sua deficiência?"}</Text>
            <Text style={styles.help}>Toque em um ou mais tipos e depois em Continuar.</Text>
            <ListenButton text={`${step.texto || "Qual é o tipo da sua deficiência?"} ${DEF_TYPES.map((d) => d.key).join(", ")}.`} testID="quiz-def-listen" />
            {DEF_TYPES.map((d) => {
              const on = defSel.includes(d.key);
              return (
                <Pressable key={d.key} testID={`quiz-def-${d.key}`} accessibilityRole="checkbox" accessibilityState={{ checked: on }} accessibilityLabel={`${d.key}. ${d.desc}`}
                  style={[styles.defItem, on && styles.defItemOn]} onPress={() => toggleDef(d.key)}>
                  <MaterialCommunityIcons name={d.icon as any} size={34} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.defTitle, on && { color: colors.onBrandPrimary }]}>{d.key}</Text>
                    <Text style={[styles.defDesc, on && { color: colors.onBrandPrimary }]}>{d.desc}</Text>
                  </View>
                  <MaterialCommunityIcons name={on ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={on ? colors.onBrandPrimary : colors.muted} />
                </Pressable>
              );
            })}
            <PrimaryButton testID="quiz-def-continue" title="Continuar" disabled={!defSel.length} onPress={() => answer(defSel.join(", "))} />
            <Pressable testID="quiz-def-unknown" accessibilityRole="button" style={styles.smallBtn} onPress={() => answer("Não sei dizer o tipo")}><Text style={styles.smallText}>Não sei dizer</Text></Pressable>
          </View>
        ) : step?.tipo === "atrasados" ? (
          <View style={{ gap: spacing.md }} testID="quiz-atrasados">
            <Text style={styles.question} accessibilityRole="header">{step.texto || "Em que mês e ano terminou o auxílio-doença?"}</Text>
            <ListenButton text="Diga o mês e o ano em que terminou o auxílio-doença." testID="quiz-atrasados-listen" />
            <Text style={styles.help}>Mês e ano em que terminou</Text>
            <TextInput testID="quiz-ad-end" style={styles.input} value={adEnd} onChangeText={(v) => { setAdEnd(v); setAdErr(null); }} placeholder="05/2023" placeholderTextColor={colors.muted} keyboardType="numbers-and-punctuation" maxLength={7} />
            {adErr ? <Text style={styles.err} testID="quiz-ad-error">{adErr}</Text> : null}
            <PrimaryButton testID="quiz-ad-send" title="Continuar" onPress={sendAtrasados} />
            <Pressable testID="quiz-ad-unknown" accessibilityRole="button" style={styles.smallBtn} onPress={() => answer("nao_lembra")}><Text style={styles.smallText}>Não lembro quando terminou</Text></Pressable>
          </View>
        ) : step?.tipo === "foto" ? (
          <View style={{ gap: spacing.md }}>
            <View style={styles.photoHead}><MaterialCommunityIcons name="camera-document" size={48} color={colors.brandPrimary} /><Text style={styles.question} testID="quiz-photo-request">{step.texto}</Text></View>
            <ListenButton text={step.texto} testID="quiz-photo-listen" />
            <PrimaryButton testID="quiz-take-photo" title="Tirar foto" onPress={() => sendPhoto(true)} icon={<MaterialCommunityIcons name="camera" size={28} color={colors.onBrandPrimary} />} />
            <PrimaryButton testID="quiz-pick-photo" title="Escolher da galeria" variant="secondary" onPress={() => sendPhoto(false)} icon={<MaterialCommunityIcons name="image" size={28} color={colors.onBrandSecondary} />} />
            {isLaudo ? null : <Pressable testID="quiz-skip-photo" style={styles.smallBtn} onPress={() => answer("pular_foto")}><Text style={styles.smallText}>Não tenho esse documento agora</Text></Pressable>}
            {isLaudo ? (
              noLaudo ? (
                <View style={styles.noLaudo} testID="quiz-no-laudo-info">
                  <View style={styles.photoHead}><MaterialCommunityIcons name="stethoscope" size={36} color={colors.brandPrimary} /><Text style={styles.noLaudoH}>O INSS exige laudo médico</Text></View>
                  <Text style={styles.noLaudoT}>Para auxílio-doença, auxílio-acidente, aposentadoria por invalidez e BPC por deficiência, o INSS pede um laudo médico recente, com o CID da doença, assinado pelo médico. Sem laudo, o pedido costuma ser negado.</Text>
                  <Text style={styles.noLaudoT}>Um bom laudo tem: seu nome, o CID da doença, como ela atrapalha o trabalho ou o dia a dia, data de até 6 meses, assinatura e CRM do médico.</Text>
                  <Text style={styles.noLaudoT}>Peça o laudo ao médico que acompanha você.</Text>
                  <ListenButton text="O INSS exige laudo médico. Peça o laudo ao médico que acompanha você." testID="quiz-no-laudo-listen" />
                  <PrimaryButton testID="quiz-no-laudo-continue" title="Continuar as perguntas" variant="outline" onPress={() => answer("sem_laudo")} />
                </View>
              ) : (
                <PrimaryButton testID="quiz-no-laudo" title="Não tenho laudo médico!" variant="outline" onPress={() => setNoLaudo(true)}
                  icon={<MaterialCommunityIcons name="file-question" size={26} color={colors.brandPrimary} />} />
              )
            ) : null}
            {isCnis ? (
              noCnis ? (
                <View style={styles.noLaudo} testID="quiz-no-cnis-info">
                  <View style={styles.photoHead}><MaterialCommunityIcons name="file-document-outline" size={36} color={colors.brandPrimary} /><Text style={styles.noLaudoH}>Como emitir o CNIS</Text></View>
                  <Text style={styles.noLaudoT}>O CNIS é o extrato do INSS com todo o seu tempo de trabalho e contribuições. Ele é gratuito:</Text>
                  {["Abra o app ou o site Meu INSS (meu.inss.gov.br) e entre com a sua conta gov.br.", "Toque em \"Extrato de Contribuição (CNIS)\".", "Toque em \"Baixar PDF\" e depois tire uma foto ou um print da tela."].map((t, i) => (
                    <Text key={t} style={styles.noLaudoT}>{i + 1}. {t}</Text>
                  ))}
                  <PrimaryButton testID="quiz-no-cnis-meuinss" title="Abrir o Meu INSS" variant="secondary" onPress={() => Linking.openURL("https://meu.inss.gov.br")}
                    icon={<MaterialCommunityIcons name="open-in-new" size={26} color={colors.onBrandSecondary} />} />
                  <View style={styles.photoHead}><MaterialCommunityIcons name="account-tie" size={36} color={colors.brandPrimary} /><Text style={styles.noLaudoH}>Ou a nossa equipe emite para você</Text></View>
                  <Text style={styles.noLaudoT}>Nossa equipe entra no seu Meu INSS, emite e analisa o CNIS para você por R$ {cnisPrice} (boleto, cartão ou PIX).</Text>
                  <ListenButton text={`Nossa equipe pode emitir o seu CNIS por ${cnisPrice} reais.`} testID="quiz-no-cnis-listen" />
                  <PrimaryButton testID="quiz-no-cnis-order" title="Quero que a equipe emita meu CNIS" onPress={() => router.push({ pathname: "/cnis", params: { apoio: "1" } })}
                    icon={<MaterialCommunityIcons name="file-document-check" size={26} color={colors.onBrandPrimary} />} />
                  <PrimaryButton testID="quiz-no-cnis-continue" title="Continuar as perguntas" variant="outline" onPress={() => answer("sem_cnis")} />
                </View>
              ) : (
                <PrimaryButton testID="quiz-no-cnis" title="Não sei emitir este documento" variant="outline" onPress={() => setNoCnis(true)}
                  icon={<MaterialCommunityIcons name="help-circle" size={26} color={colors.brandPrimary} />} />
              )
            ) : null}
            <UnderstandTools key={step.texto} text={step.texto} helpStep={step.texto} testID="quiz-photo-understand" />
            {camDenied ? (
              <View style={styles.perm} testID="quiz-camera-denied">
                <Text style={styles.permText}>Precisamos da câmera para fotografar o documento. Libere nas configurações ou escolha da galeria.</Text>
                <PrimaryButton testID="quiz-open-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} />
              </View>
            ) : null}
          </View>
        ) : (step as any)?.tipo === "resultado_bloqueado" ? (
          <View style={{ gap: spacing.md }} testID="quiz-bloqueado">
            <MaterialCommunityIcons name="lock-open-variant-outline" size={48} color={colors.brandPrimary} />
            <Text style={{ fontSize: 24, fontWeight: "800", color: colors.onSurface }}>Sua análise está pronta</Text>
            <Text style={{ fontSize: fontSize.base, lineHeight: 24, color: colors.muted }}>{adv ? "Entre ou crie a conta do escritório para ver o resultado da triagem. A triagem continua grátis." : "Entre ou crie sua conta grátis para ver o resultado. É rápido: só o e-mail e um código."}</Text>
            <PrimaryButton testID="quiz-ver-resultado" title={adv ? "Ver o resultado da triagem" : "Ver meu resultado"} onPress={entrarParaVer} />
          </View>
        ) : step?.tipo === "resultado" ? (
          <View style={{ gap: spacing.md }} testID="quiz-result">
            <View style={styles.benefit}>
              <MaterialCommunityIcons name="star-circle" size={40} color={colors.onBrandPrimary} />
              <View style={{ flex: 1 }}>
                <Text style={styles.benefitLabel}>{adv ? (step.elegivel === false ? "Pelas respostas, o cliente ainda não preenche os requisitos de" : "Pelas respostas, o caso do cliente se enquadra em") : step.elegivel === false ? "Pelas suas respostas, ainda não cumpre as regras de" : "Pelas suas respostas, está de acordo com as regras de"}</Text>
                <Text style={styles.benefitName} testID="quiz-benefit">{step.benefit_name}</Text>
              </View>
            </View>
            <View style={styles.card}>
              <Text style={styles.body}>{step.explicacao}</Text>
              <Text style={styles.note}>{adv ? "Triagem preliminar do enquadramento: confirme os requisitos com os documentos do cliente (CNIS, PPP, laudos). Não calcula data nem valor." : "Análise preliminar: diz se as suas respostas estão de acordo com as regras do benefício. Não é parecer jurídico e não calcula data nem valor."}</Text>
              {adv ? <PrimaryButton testID="quiz-adv-espaco" title="Seguir com o caso no escritório" variant="outline" onPress={() => router.push("/escritorio" as any)}
                icon={<MaterialCommunityIcons name="briefcase-outline" size={26} color={colors.brandPrimary} />} /> : <PrimaryButton testID="quiz-guia-meuinss" title="Como dar entrada no Meu INSS" variant="outline" onPress={() => router.push("/govbr")}
                icon={<MaterialCommunityIcons name="map-marker-path" size={26} color={colors.brandPrimary} />} />}
              <ListenButton text={`${step.benefit_name}. ${step.explicacao}`} autoPlay testID="quiz-result-listen" />
            </View>
            {step.contribuicao && !adv ? (
              <View style={styles.legalIdeal} testID="quiz-contribuicao">
                <View style={styles.photoHead}><MaterialCommunityIcons name="cash-check" size={36} color={colors.brandPrimary} /><Text style={styles.noLaudoH}>Pague o INSS antes do bebê nascer</Text></View>
                <Text style={styles.noLaudoT}>Como você não trabalhou nem pagou o INSS nos últimos 12 meses, precisa voltar a ser segurada ANTES do parto. Basta pagar uma contribuição em dia. Não é preciso ter 10 meses pagos.</Text>
                {[
                  `Pague como segurada facultativa (quem não trabalha fora): 11% do salário mínimo = ${brl(step.contribuicao.v11)} (código 1473).`,
                  `Se for de família de baixa renda, sem renda própria, com CadÚnico atualizado: 5% = ${brl(step.contribuicao.v5)} (código 1929).`,
                  "Gere a guia (GPS) no site ou app Meu INSS ou no SAL da Receita Federal e pague até o dia 15 do mês seguinte.",
                  "Pague antes do bebê nascer. Pagamento feito depois do parto não vale para este benefício.",
                  "Guarde o comprovante: vamos usar no pedido.",
                ].map((t, i) => <Text key={t} style={styles.noLaudoT}>{i + 1}. {t}</Text>)}
                <ListenButton text={`Pague o INSS antes do bebê nascer. Uma contribuição de ${brl(step.contribuicao.v11)}, como segurada facultativa, já basta. Guarde o comprovante.`} testID="quiz-contribuicao-listen" />
                <PrimaryButton testID="quiz-contribuicao-link" title="Gerar a guia no site do governo" variant="outline" onPress={() => Linking.openURL("https://sal.rfb.gov.br/home")}
                  icon={<MaterialCommunityIcons name="open-in-new" size={26} color={colors.brandPrimary} />} />
                <PrimaryButton testID="quiz-contribuicao-send" title="Já paguei: enviar o comprovante" variant="secondary" onPress={() => router.push({ pathname: "/documents", params: { kind: "guia_inss" } })}
                  icon={<MaterialCommunityIcons name="upload" size={26} color={colors.onBrandSecondary} />} />
                <PrimaryButton testID="quiz-contribuicao-team" title={`Quero que a equipe gere a guia (R$ ${guiaPrice})`} variant="outline" onPress={() => router.push("/guia")}
                  icon={<MaterialCommunityIcons name="account-tie" size={26} color={colors.brandPrimary} />} />
                <Text style={styles.small}>Na dúvida, a nossa equipe ajuda a gerar a guia certa.</Text>
              </View>
            ) : null}
            {adv ? null : <OfertasPagas slugs={step.elegivel === false ? ["simulacao-beneficio", "relatorio-caso", "recurso-negativa"] : ["simulacao-beneficio", "relatorio-caso", "pagamento-nao-recebido", "preparacao-pericia"]} testID="quiz-ofertas" />}
            {step.benefit_key === "bpc" && !adv ? (
              <View style={styles.govCard} testID="quiz-cadunico">
                <View style={styles.photoHead}><MaterialCommunityIcons name="home-account" size={36} color={colors.brandPrimary} /><Text style={styles.noLaudoH}>Faça ou atualize o CadÚnico</Text></View>
                <Text style={styles.noLaudoT}>Para o BPC/LOAS, o INSS exige que a família esteja no CadÚnico, com o cadastro atualizado nos últimos 2 anos. Sem isso o pedido é negado.</Text>
                {CADUNICO_STEPS.map((t, i) => <Text key={t} style={styles.noLaudoT}>{i + 1}. {t}</Text>)}
                <ListenButton text={`Faça ou atualize o CadÚnico. ${CADUNICO_STEPS.join(" ")}`} testID="quiz-cadunico-listen" />
                <PrimaryButton testID="quiz-family" title="Montar minha família e calcular a renda" onPress={() => router.push("/familia")}
                  icon={<MaterialCommunityIcons name="account-group" size={26} color={colors.onBrandPrimary} />} />
                <PrimaryButton testID="quiz-cadunico-link" title="Ver informações oficiais do CadÚnico" variant="outline" onPress={() => Linking.openURL("https://www.gov.br/mds/pt-br/acoes-e-programas/cadastro-unico")}
                  icon={<MaterialCommunityIcons name="open-in-new" size={26} color={colors.brandPrimary} />} />
              </View>
            ) : null}
            {step.plano_ideal === "juridico" && !adv ? (
              <View style={styles.legalIdeal} testID="quiz-legal-ideal">
                <View style={styles.photoHead}><MaterialCommunityIcons name="scale-balance" size={36} color={colors.brandPrimary} /><Text style={styles.noLaudoH}>Casos assim costumam precisar de um advogado</Text></View>
                <Text style={styles.noLaudoT}>{step.motivo_plano || "Na sua casa moram pessoas que não entram no grupo familiar do BPC. O INSS costuma somar a renda delas e negar o pedido. Um advogado prova quem não entra na conta, no INSS ou na Justiça."}</Text>
                <ListenButton text={`Casos assim costumam precisar de um advogado. ${step.motivo_plano || ""}`} testID="quiz-legal-ideal-listen" />
                <Text style={styles.noLaudoT}>Se quiser, leve o caso a um advogado de sua confiança: em Meu caso você gera um código e escolhe o que compartilhar.</Text>
              </View>
            ) : null}
            <Text style={styles.note}>É uma orientação. Quem decide é o INSS. Simulação feita por software, sem parecer jurídico.</Text>
          </View>
        ) : null}

        {error ? (
          <View style={{ gap: spacing.sm }}>
            <Text style={styles.err} testID="quiz-error">{error}</Text>
            <PrimaryButton testID="quiz-retry" title="Tentar de novo" variant="outline" onPress={() => (quizId && step ? setError(null) : start())} />
          </View>
        ) : null}
        <View style={{ flex: 1 }} />
        <HelpButton step={helpStep} testID="quiz-help" />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  counter: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  busy: { alignItems: "center", gap: spacing.md, padding: spacing.xl, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  busyText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  question: { flex: 1, fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface, lineHeight: 42 },
  help: { fontSize: fontSize.lg, color: colors.muted, lineHeight: 30 },
  bigBtn: { minHeight: 88, borderRadius: radius.lg, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.sm },
  bigText: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  smallBtn: { minHeight: 56, alignItems: "center", justifyContent: "center", borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  smallText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  photoHead: { flexDirection: "row", gap: spacing.md, alignItems: "center" },
  noLaudo: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  noLaudoH: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  noLaudoT: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
  atrTotal: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.brandPrimary },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  legalIdeal: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  defItem: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 72, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  defItemOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  defTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  defDesc: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  perm: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning, gap: spacing.sm },
  permText: { fontSize: fontSize.base, color: colors.onSurface },
  benefit: { flexDirection: "row", gap: spacing.md, alignItems: "center", backgroundColor: colors.brandPrimary, padding: spacing.lg, borderRadius: radius.lg },
  benefitLabel: { color: colors.brandTertiary, fontSize: fontSize.sm, fontWeight: "600" },
  benefitName: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "stretch" },
  cardTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32 },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  rowText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  note: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  govCard: { padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  pending: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, minHeight: 56, borderRadius: radius.md, borderWidth: 1, borderColor: colors.warning },
  legal: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary, gap: spacing.sm },
});
