import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Mapa dos pontos de recurso e teses candidatas (banco de sementes): indicam caminho, nunca fundamentam (BS-01 a BS-10). */
export function PecaApoio({ p, testID }: { p: any; testID: string }) {
  const router = useRouter();
  if (!p.pontos?.length && !p.candidatas?.length) return null;
  const faltam = (p.pontos || []).filter((x: any) => x.estado !== "sustentado");
  return (
    <View style={{ gap: spacing.sm }} testID={`${testID}-apoio`}>
      {p.pontos?.length ? (<>
        <Text style={s.sec}>Pontos de recurso</Text>
        {p.pontos.filter((x: any) => x.estado === "sustentado").map((x: any) => (
          <Text key={x.codigo} style={s.small} testID={`${testID}-ponto-${x.codigo}`}>• {x.ponto}: sustentado ({x.ancora})</Text>
        ))}
        {faltam.length ? <Text style={[s.small, { color: colors.onSurface }]}>{faltam.length} ponto(s) ainda sem documento. Envie para fortalecer o recurso:</Text> : null}
        {faltam.map((x: any) => (
          <View key={x.codigo} style={s.cand} testID={`${testID}-pedido-${x.codigo}`}>
            <Text style={s.t}>Envie: {x.documento || "documento que comprove o ponto"}</Text>
            <Text style={s.small}>Por quê: este documento sustenta o ponto “{x.ponto}”{x.pergunta ? `: ${x.pergunta}` : ""}{/[.?!]$/.test(x.pergunta || "") ? "" : "."}</Text>
            <Text style={s.small}>Sem ele, o ponto fica fora do recurso.</Text>
            <Pressable testID={`${testID}-enviar-${x.codigo}`} onPress={() => router.push("/documents" as any)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Enviar documento</Text></Pressable>
          </View>
        ))}
      </>) : null}
      {p.candidatas?.map((x: any) => (
        <View key={x.codigo} style={s.cand} testID={`${testID}-cand-${x.codigo}`}>
          <Text style={s.tag}>tese candidata, sem enunciado na base</Text>
          <Text style={s.t}>{x.titulo}</Text>
          <Text style={[s.small, { color: colors.onSurface }]}>O que esta tese não afirma: {x.nao_afirma}</Text>
          <Text style={s.small}>Pergunta que responde: {x.pergunta}</Text>
          <Text style={s.small}>Documentos que sustentam: {x.documentos}</Text>
          <Text style={s.small}>Origem: tese {x.codigo}, versão {x.versao}, do banco de sementes</Text>
          {x.resposta ? <Text style={[s.small, { color: colors.onSurface }]} testID={`${testID}-resposta-${x.codigo}`}>{x.resposta}</Text> : null}
        </View>
      ))}
      {p.candidatas?.length ? <Text style={s.small}>Esta tese ainda não tem enunciado na base. O sistema indica o caminho e não fundamenta com ele.</Text> : null}
    </View>
  );
}

/** Teses aprovadas que o documento usou, com o texto e a norma de cada uma. */
export function PecaFundamentos({ p, testID }: { p: any; testID: string }) {
  if (!p.fundamentos?.length) return null;
  return (
    <View style={{ gap: spacing.sm }} testID={`${testID}-fundamentos`}>
      <Text style={s.sec}>Teses e normas usadas neste documento</Text>
      {p.fundamentos.map((f: any, i: number) => (
        <View key={`${f.titulo}-${i}`} style={s.cand} testID={`${testID}-fundamento-${i}`}>
          <Text style={s.tag}>tese aprovada</Text>
          <Text style={s.t}>{f.titulo}</Text>
          {f.decisao ? <Text style={[s.small, { color: colors.onSurface }]}>Decisão: {f.decisao}</Text> : null}
          <Text style={[s.small, { color: colors.onSurface }]}>{f.enunciado}</Text>
          <Text style={s.small}>Norma: {f.norma}</Text>
        </View>
      ))}
    </View>
  );
}

/** Ciclo de vida (CV-01 a CV-11): validar trava a versão; a edição passa a ser no arquivo baixado. */
export function ValidarPeca({ p, url, onDone, onBaixar, testID }: { p: any; url: string; onDone: () => void; onBaixar: () => void; testID: string }) {
  const [aberto, setAberto] = useState(false);
  const [nome, setNome] = useState("");
  const [aceite, setAceite] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  if (p.validada) return (
    <View style={s.cand} testID={`${testID}-validado`}>
      <Text style={s.tag}>validado</Text>
      <Text style={s.t}>Documento validado</Text>
      <Text style={s.small}>Validado em {p.validada.em_txt}, por {p.validada.nome}.</Text>
      <Text style={s.small}>Esta versão não pode mais ser editada aqui. A edição acontece no arquivo baixado.</Text>
      <Text style={s.small}>Carimbo: motor {p.carimbo?.motor || "-"}, base {p.carimbo?.base || "-"}, versão do documento {p.versao}.</Text>
      <Pressable testID={`${testID}-baixar-edicao`} onPress={onBaixar} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Baixar para edição</Text></Pressable>
      <Text style={s.small}>O arquivo baixado é a sua cópia de trabalho. Se ele voltar ao caso, entra como anexo e não substitui esta versão.</Text>
    </View>
  );
  if (!aberto) return (
    <Pressable testID={`${testID}-validar`} onPress={() => setAberto(true)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Validar este documento</Text></Pressable>
  );
  const pode = nome.trim().length >= 3 && aceite && !busy;
  const validar = async () => {
    setBusy(true); setErr("");
    try { await api(url, { method: "POST", body: JSON.stringify({ nome: nome.trim(), aceite }) }); setAberto(false); onDone(); }
    catch { setErr("Não foi possível validar agora. Tente de novo."); } finally { setBusy(false); }
  };
  return (
    <View style={s.cand} testID={`${testID}-validar-form`}>
      <Text style={s.t}>Validar este documento</Text>
      <Text style={s.small}>Ao validar, esta versão fica travada e não pode mais ser editada no sistema.</Text>
      <Text style={s.sec}>Seu nome, como responsável pela validação</Text>
      <TextInput testID={`${testID}-validar-nome`} value={nome} onChangeText={setNome} style={s.input} placeholder="Nome completo" placeholderTextColor={colors.muted} />
      <Pressable style={s.row} onPress={() => setAceite(!aceite)} accessibilityRole="switch" accessibilityState={{ checked: aceite }} testID={`${testID}-validar-aceite-linha`}>
        <Switch testID={`${testID}-validar-aceite`} value={aceite} onValueChange={setAceite} trackColor={{ true: colors.brandPrimary, false: colors.border }} />
        <Text style={[s.small, { flex: 1, color: colors.onSurface }]}>Li o documento e aprovo esta versão.</Text>
      </Pressable>
      {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
      <Pressable testID={`${testID}-validar-ok`} disabled={!pode} onPress={validar} style={[s.btn, !pode && { opacity: 0.5 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Validar e travar</Text>}
      </Pressable>
      <Pressable testID={`${testID}-validar-voltar`} onPress={() => setAberto(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Voltar</Text></Pressable>
      <Text style={s.small}>Depois de validar, você poderá baixar o arquivo para editar fora do sistema.</Text>
    </View>
  );
}

const s = StyleSheet.create({
  sec: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  tag: { alignSelf: "flex-start", fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary, borderWidth: 1, borderColor: colors.brandPrimary, borderRadius: radius.sm, paddingHorizontal: spacing.xs, paddingVertical: 2 },
  cand: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  input: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
