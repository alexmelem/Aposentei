import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Cliente: lê o documento inteiro, decide se altera ou emite; emitido fica travado e só baixa. Junto, a lista do que anexar. */
export function EmitirPeca({ p, nome, onAlterar, onEmitido, onBaixar, testID }: {
  p: any; nome: string; onAlterar: () => void; onEmitido: () => void; onBaixar: (f: "pdf" | "docx") => void; testID: string;
}) {
  const [conf, setConf] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [prazo, setPrazo] = useState<any>(null);
  useEffect(() => { api<any>("/prazos/recurso").then((r) => setPrazo(r?.prazo || null)).catch(() => {}); }, [p.peca_id, p.versao, p.validada]);
  const segundo = p.grau === "segundo_grau";
  const passos = [
    "Entre no Meu INSS (aplicativo ou site meu.inss.gov.br) com a sua conta gov.br.",
    "Toque em “Novo pedido” e digite “recurso” na busca.",
    segundo ? "Escolha “Recurso Especial” (contra a decisão da Junta de Recursos)." : "Escolha “Recurso Ordinário (Inicial)” (contra a decisão do INSS).",
    "Informe o número do benefício ou do pedido que está na carta do INSS.",
    "No campo de texto, escreva “Segue recurso em anexo” e anexe este recurso em PDF.",
    "Anexe também cada documento da lista acima, um por um, em PDF ou foto legível.",
    "Confira tudo, envie e anote o número do protocolo que aparece no final.",
    "Acompanhe em “Consultar pedidos”. Se o INSS pedir algo (exigência), responda dentro do prazo indicado.",
  ];
  const emitir = async () => {
    setBusy(true); setErr("");
    try { await api(`/pecas/${p.peca_id}/validar`, { method: "POST", body: JSON.stringify({ nome: (nome || "Titular").trim().padEnd(3, "."), aceite: true }) }); setConf(false); onEmitido(); }
    catch { setErr("Não foi possível emitir agora. Tente de novo."); } finally { setBusy(false); }  // em erro a confirmação fica aberta com a mensagem
  };
  return (
    <View style={{ gap: spacing.sm }}>
      <View style={s.doc} testID={`${testID}-completo`}>
        <Text style={s.h}>{p.titulo}</Text>
        {p.secoes.map((x: any) => (
          <View key={x.titulo} style={{ gap: spacing.xs }}>
            <Text style={s.sec}>{x.titulo}</Text>
            {x.paragrafos.map((t: string, i: number) => <Text key={i} style={s.par}>{t}</Text>)}
          </View>
        ))}
      </View>
      {p.anexos?.length ? (
        <View style={s.box} testID={`${testID}-anexos`}>
          <Text style={s.t}>Documentos que devem ir junto com o recurso</Text>
          {p.anexos.map((a: any) => (
            <Text key={a.documento} style={[s.small, a.falta && { color: colors.error }]}>• {a.documento}{a.falta ? " (ainda falta enviar)" : ""}</Text>
          ))}
        </View>
      ) : null}
      {prazo && prazo.dias_restantes >= 0 && prazo.dias_restantes <= 10 ? (
        <View style={[s.box, s.alerta]} testID={`${testID}-prazo`}>
          <Text style={s.t}>{prazo.dias_restantes === 0 ? "O prazo para recorrer vence hoje" : `Faltam ${prazo.dias_restantes} dia${prazo.dias_restantes === 1 ? "" : "s"} para o fim do prazo`}</Text>
          <Text style={s.small}>O prazo de 30 dias vai até {prazo.prazo_ate.split("-").reverse().join("/")}. {p.validada ? "Protocole o recurso no Meu INSS o quanto antes." : "Confira e emita o recurso para protocolar a tempo."}</Text>
        </View>
      ) : null}
      {p.validada ? (
        <View style={s.box} testID={`${testID}-emitido`}>
          <Text style={s.t}>Documento emitido</Text>
          <Text style={s.small}>Emitido em {p.validada.em_txt}. Esta versão não pode mais ser alterada; agora só é possível baixar.</Text>
          <View style={s.passos} testID={`${testID}-protocolo`}>
            <Text style={s.t}>Como protocolar no Meu INSS</Text>
            {passos.map((x, i) => <Text key={i} style={s.small}>{i + 1}. {x}</Text>)}
            <Pressable testID={`${testID}-meuinss`} onPress={() => Linking.openURL("https://meu.inss.gov.br")} style={s.btnO} accessibilityRole="link"><Text style={s.btnOT}>Abrir o Meu INSS</Text></Pressable>
          </View>
          <View style={s.row}>
            <Pressable testID={`${testID}-pdf`} onPress={() => onBaixar("pdf")} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Baixar PDF</Text></Pressable>
            <Pressable testID={`${testID}-docx`} onPress={() => onBaixar("docx")} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Baixar Word</Text></Pressable>
          </View>
        </View>
      ) : conf ? (
        <View style={s.box} testID={`${testID}-emitir-conf`}>
          <Text style={s.t}>Emitir o documento?</Text>
          <Text style={s.small}>Depois de emitir, o documento fica travado e não poderá mais ser alterado. Você só poderá baixar.</Text>
          {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
          <Pressable testID={`${testID}-emitir-ok`} disabled={busy} onPress={emitir} style={s.btn} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Sim, emitir</Text>}
          </Pressable>
          <Pressable testID={`${testID}-emitir-voltar`} onPress={() => setConf(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Voltar</Text></Pressable>
        </View>
      ) : (
        <View style={s.box} testID={`${testID}-decidir`}>
          <Text style={s.t}>Leu e conferiu? Quer alterar algo ou emitir?</Text>
          <View style={s.row}>
            <Pressable testID={`${testID}-alterar`} onPress={onAlterar} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Alterar</Text></Pressable>
            <Pressable testID={`${testID}-emitir`} onPress={() => setConf(true)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Emitir</Text></Pressable>
          </View>
        </View>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  passos: { gap: spacing.xs, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  alerta: { borderColor: colors.warning, backgroundColor: colors.surface },
  doc: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  par: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", gap: spacing.sm },
  btn: { flex: 1, minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center", paddingHorizontal: spacing.xs },
  btnO: { flex: 1, minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center", paddingHorizontal: spacing.xs },
});
