import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { BotaoAcao } from "@/src/components/BotaoAcao";

/** Depois de emitido: como protocolar e, se o INSS fizer exigência, a resposta pronta. Texto e passos mudam conforme o perfil. */
export function Protocolo({ p, profissional, onNova, testID }: { p: any; profissional: boolean; onNova: () => void; testID: string }) {
  const segundo = p.grau === "segundo_grau";
  const passos = profissional ? [
    "Entre no Meu INSS com a conta gov.br do titular ou pela Central de Serviços do INSS, se o escritório tiver acesso.",
    segundo ? "Em “Novo pedido”, escolha “Recurso Especial” (contra a decisão da Junta de Recursos)." : "Em “Novo pedido”, escolha “Recurso Ordinário (Inicial)” (contra a decisão do INSS).",
    "Informe o número do benefício ou do requerimento indicado na carta.",
    "Anexe o recurso em PDF, a procuração e cada documento da lista acima.",
    "Envie, guarde o comprovante e registre no caso o número do protocolo.",
    "Acompanhe em “Consultar pedidos”. Havendo exigência, use a resposta abaixo.",
  ] : [
    "Entre no Meu INSS (aplicativo ou site meu.inss.gov.br) com a sua conta gov.br.",
    "Toque em “Novo pedido” e digite “recurso” na busca.",
    segundo ? "Escolha “Recurso Especial” (contra a decisão da Junta de Recursos)." : "Escolha “Recurso Ordinário (Inicial)” (contra a decisão do INSS).",
    "Informe o número do benefício ou do pedido que está na carta do INSS.",
    "No campo de texto, escreva “Segue recurso em anexo” e anexe este recurso em PDF.",
    "Anexe também cada documento da lista acima, um por um, em PDF ou foto legível.",
    "Confira tudo, envie e anote o número do protocolo que aparece no final.",
    "Acompanhe em “Consultar pedidos”. Se o INSS pedir algo (exigência), responda dentro do prazo indicado.",
  ];
  return (
    <View style={s.passos} testID={`${testID}-protocolo`}>
      <Text style={s.t}>Como protocolar no Meu INSS</Text>
      {passos.map((x, i) => <Text key={i} style={s.small}>{i + 1}. {x}</Text>)}
      <Pressable testID={`${testID}-meuinss`} onPress={() => Linking.openURL("https://meu.inss.gov.br")} style={s.btnO} accessibilityRole="link"><Text style={s.btnOT}>Abrir o Meu INSS</Text></Pressable>
      <Exigencia p={p} profissional={profissional} onNova={onNova} testID={`${testID}-exig`} />
    </View>
  );
}

function prazoTxt(x: any): string {
  if (x.cumprida_em) return "Exigência respondida. Os lembretes de prazo foram desligados.";
  if (!x.prazo_ate) return `Prazo para cumprir: ${x.prazo_dias} dias da ciência da exigência.`;
  const [a, m, d] = x.prazo_ate.split("-").map(Number);
  const hoje = new Date(); hoje.setHours(0, 0, 0, 0);
  const resta = Math.round((new Date(a, m - 1, d).getTime() - hoje.getTime()) / 86400000);
  const data = `${String(d).padStart(2, "0")}/${String(m).padStart(2, "0")}/${a}`;
  if (resta < 0) return `O prazo terminou em ${data}. Fale com o suporte para ver o que ainda dá para fazer.`;
  if (resta === 0) return `O prazo para cumprir vence hoje (${data}).`;
  return `Faltam ${resta} dia${resta > 1 ? "s" : ""} para cumprir (até ${data}). Vamos te avisar quando faltarem 10, 5, 2 e 1 dia.`;
}

function Exigencia({ p, profissional, onNova, testID }: { p: any; profissional: boolean; onNova: () => void; testID: string }) {
  const [aberto, setAberto] = useState(false);
  const [texto, setTexto] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [copiado, setCopiado] = useState(false);
  const [ok, setOk] = useState("");
  const lista: any[] = p.exigencias || [];
  const ult = lista[lista.length - 1];
  const enviar = async (comArquivo: boolean) => {
    setErr("");
    let files: any;
    if (comArquivo) {
      const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
      if (r.canceled || !r.assets?.[0]) return;
      const a = r.assets[0];
      files = { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined } };
    } else if (texto.trim().length < 10) { setErr("Escreva o que o INSS pediu (pelo menos uma frase)."); return; }
    setBusy(true);
    try {
      const url = `${API_URL}/api/${profissional ? "office/" : ""}pecas/${p.peca_id}/exigencia`;
      const res = await uploadForm(url, { files: files || {}, fields: { texto }, headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.detail?.texto || "Não consegui montar a resposta agora.");
      setAberto(false); setTexto(""); onNova();
    } catch (e: any) { setErr(String(e?.message || "Falha no envio.")); } finally { setBusy(false); }
  };
  const marcar = async (id: string) => {
    setErr("");
    try { await api(`/pecas/${p.peca_id}/exigencia/${id}/cumprida`, { method: "POST" }); setOk("Registrado: os lembretes desta exigência foram desligados."); onNova(); }
    catch { setErr("Não foi possível registrar agora. Tente de novo."); }
  };
  const copiar = async () => { await Clipboard.setStringAsync(ult.resposta); setCopiado(true); setTimeout(() => setCopiado(false), 2000); };
  return (
    <View style={s.box} testID={testID}>
      <Text style={s.t}>{profissional ? "O INSS fez exigência neste recurso?" : "O INSS fez uma exigência?"}</Text>
      {lista.slice(0, -1).filter((x) => !x.cumprida_em).map((x) => (
        <View key={x.id} style={s.antiga} testID={`${testID}-antiga-${x.id}`}>
          <Text style={s.small}>Exigência anterior: {x.resumo}</Text>
          <Text style={[s.small, { color: colors.warning, fontWeight: "700" }]}>{prazoTxt(x)}</Text>
          {profissional ? null : <Pressable testID={`${testID}-cumprida-${x.id}`} onPress={() => marcar(x.id)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Já respondi esta</Text></Pressable>}
        </View>
      ))}
      {ult ? (
        <View style={{ gap: spacing.xs }} testID={`${testID}-resultado`}>
          <Text style={s.small}>{ult.resumo}</Text>
          <Text style={[s.small, { color: ult.cumprida_em ? colors.success : colors.warning, fontWeight: "700" }]} testID={`${testID}-prazo`}>{prazoTxt(ult)}</Text>
          <Text style={s.sec}>O que anexar</Text>
          {ult.itens.map((x: any, i: number) => (
            <Text key={i} style={s.small}>• {x.documento || x.pedido}{x.ja_enviado ? " (você já enviou; mande de novo)" : ""}{x.como_cumprir ? `: ${x.como_cumprir}` : ""}</Text>
          ))}
          <Text style={s.sec}>Resposta para colar no Meu INSS</Text>
          <Text style={s.doc} testID={`${testID}-texto`} selectable>{ult.resposta}</Text>
          <Pressable testID={`${testID}-copiar`} onPress={copiar} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>{copiado ? "Copiado" : "Copiar resposta"}</Text></Pressable>
          <Text style={s.sec}>Como responder</Text>
          {ult.passos.map((x: string, i: number) => <Text key={i} style={s.small}>{i + 1}. {x}</Text>)}
          {!profissional && !ult.cumprida_em ? (
            <Pressable testID={`${testID}-cumprida`} onPress={() => marcar(ult.id)} style={s.btnO} accessibilityRole="button">
              <Text style={s.btnOT}>Já respondi no Meu INSS</Text>
            </Pressable>
          ) : null}
        </View>
      ) : <Text style={s.small}>Envie a carta ou o print da exigência e eu monto a resposta e a lista do que anexar. Já está incluído no recurso.</Text>}
      {ok ? <Text style={[s.small, { color: colors.success }]} testID={`${testID}-ok`}>{ok}</Text> : null}
      {!aberto && err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro-marcar`}>{err}</Text> : null}
      {aberto ? (
        <View style={{ gap: spacing.sm }}>
          <TextInput testID={`${testID}-input`} value={texto} onChangeText={setTexto} multiline placeholder="Se preferir, escreva o que o INSS pediu (ou uma observação para a carta)" placeholderTextColor={colors.muted} style={s.input} />
          {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
          {busy ? <ActivityIndicator color={colors.brandPrimary} /> : (
            <View style={{ gap: spacing.sm }}>
              <BotaoAcao testID={`${testID}-arquivo`} onPress={() => enviar(true)} icon="send-outline" title="Enviar carta ou print" />
              <Pressable testID={`${testID}-enviar-texto`} onPress={() => enviar(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Usar o texto</Text></Pressable>
            </View>
          )}
        </View>
      ) : (
        <Pressable testID={`${testID}-abrir`} onPress={() => setAberto(true)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>{ult ? "Responder outra exigência" : "Responder exigência"}</Text></Pressable>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  antiga: { gap: spacing.xs, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm },
  passos: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  box: { gap: spacing.sm, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, marginTop: spacing.sm, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  doc: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, backgroundColor: colors.surfaceSecondary },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, minHeight: 72, color: colors.onSurface, fontSize: fontSize.sm, textAlignVertical: "top" },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center" },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
