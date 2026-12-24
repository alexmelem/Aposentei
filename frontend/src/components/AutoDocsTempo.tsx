import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { DocLampada } from "@/src/components/DocLampada";
import { Dica } from "@/src/components/ui/Dica";
import { SaldoLeituras } from "@/src/components/servico/SaldoLeituras";
import { PppQuestionario } from "@/src/components/servico/PppQuestionario";

type Arq = { doc_id: string; arquivo: string; lido: boolean; aplicado: boolean; resumo: string; nao_recomendado?: string };
type Item = { kind: string; nome: string; arquivos: Arq[] };
type Lista = { cnis_aplicado: boolean; itens: Item[] };
const erroTxt = (e: any) => { try { return String(JSON.parse(String(e?.message)).texto); } catch { return String(e?.message || "Não foi possível ler o documento."); } };
const NOMES: Record<string, string> = { ppp: "PPP (um por empresa)", ltcat: "LTCAT (um por empresa)", dts: "DTS · Declaração de Tempo de Serviço", dtc: "DTC · Declaração de Tempo de Contribuição", ctc: "CTC · Certidão de Tempo de Contribuição", ctps: "CTPS · Carteira de Trabalho", laudos: "Laudo médico" };

/** Autopreenchimento do tempo, recolhido: um espaço por documento (CNIS, PPP, LTCAT, DTS, DTC, CTC, CTPS, laudo), com lâmpada em cada.
 * O documento lido já muda o tempo (normal, especial ou da pessoa com deficiência) e vale para todas as telas do caso. */
export function AutoDocsTempo({ casoId, onAplicado, texto, abertoInicial = false, origem = "tempo", so }: { casoId: string; onAplicado: (periodos: any) => void; texto?: string; abertoInicial?: boolean; origem?: "tempo" | "media"; so?: string[] }) {
  const [cumprido, setCumprido] = useState("");
  const cumprir = async () => {  // vincula a análise ao serviço mais completo e registra como realizado
    setErro(""); setCumprido("");
    try {
      const r = await api<any>(`/office/casos/${encodeURIComponent(casoId)}/cumprir`, { method: "POST", body: JSON.stringify({ origem }) });
      setCumprido(r.ja ? "Serviço já registrado como realizado." : r.ok ? `Registrado como realizado: ${r.nome}.` : "Este perfil não tem um serviço para esta análise.");
    } catch (e) { setErro(erroTxt(e)); }
  };
  const [exc, setExc] = useState("");
  const excluir = async (docId: string) => {
    setLendo(docId); setErro(""); setAviso(""); setExc("");
    try { const r = await api<{ periodos: any }>(`${base}/tempo-docs/${encodeURIComponent(docId)}`, { method: "DELETE" }); onAplicado(r.periodos); setAviso("Documento excluído e o que ele mudou foi desfeito."); await carregar(); }
    catch (e) { setErro(erroTxt(e)); } finally { setLendo(""); }
  };
  const [aberto, setAberto] = useState(abertoInicial);
  const [l, setL] = useState<Lista | null>(null);
  const [lendo, setLendo] = useState("");
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");
  const base = `/casos/${encodeURIComponent(casoId)}`;
  const carregar = useCallback(() => api<Lista>(`${base}/tempo-docs`).then(setL).catch((e) => setErro(erroTxt(e))), [base]);
  useEffect(() => { if (aberto) carregar(); }, [aberto, carregar]);
  const ler = async (docId: string, forcar = false) => {
    setLendo(docId); setErro(""); setAviso("");
    try {
      const r = await api<{ resumo: string; periodos: any }>(`${base}/tempo-docs/${encodeURIComponent(docId)}/ler${forcar ? "?forcar=true" : ""}`, { method: "POST" });
      setAviso(r.resumo); onAplicado(r.periodos); await carregar();
    } catch (e) { setErro(erroTxt(e)); } finally { setLendo(""); }
  };
  const reanalisar = async (docId: string) => {
    setLendo(docId); setErro(""); setAviso("");
    try {
      const r = await api<{ resumo: string; periodos: any }>(`${base}/tempo-docs/${encodeURIComponent(docId)}/reanalisar`, { method: "POST" });
      setAviso(`Reanalisado: ${r.resumo}`); onAplicado(r.periodos); await carregar();
    } catch (e) { setErro(erroTxt(e)); } finally { setLendo(""); }
  };
  const [subst, setSubst] = useState("");
  const substituir = async (docId: string) => {
    setLendo(docId); setErro(""); setAviso(""); setSubst("");
    try {
      const r = await api<{ periodos: any }>(`${base}/tempo-docs/${encodeURIComponent(docId)}`, { method: "DELETE" });
      onAplicado(r.periodos); setAviso("Arquivo retirado e o que ele mudou no tempo foi desfeito. Envie o novo arquivo no mesmo espaço, logo abaixo."); await carregar();
    } catch (e) { setErro(erroTxt(e)); } finally { setLendo(""); }
  };
  const cnisEnviado = async () => { setErro(""); try { onAplicado(await api(`${base}/periodos`)); setAviso("CNIS lido: os vínculos entraram no Tempo de contribuição e os salários na Média e rendimentos."); await carregar(); } catch (e) { setErro(erroTxt(e)); } };

  return (
    <View style={s.card} testID="autodocs">
      <Pressable onPress={() => setAberto(!aberto)} style={s.cab} testID="autodocs-abrir" accessibilityRole="button" accessibilityState={{ expanded: aberto }}>
        <MaterialCommunityIcons name="file-document-multiple-outline" size={22} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={s.h}>Importar dos documentos (autopreenchimento)</Text>
          <Text style={s.p}>{texto || "Anexe cada documento no seu espaço. A leitura já ajusta o tempo e vale para todas as telas do caso."}</Text>
        </View>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.onSurface} />
      </Pressable>
      {aberto ? (
        <View style={{ gap: spacing.sm }}>
          <Dica termos={["CNIS", "PPP", "LTCAT", "CTC", "CTPS", "Leitura de documento"]} testID="autodocs-gl" />
          <Text style={s.p} testID="autodocs-creditos">A leitura com IA usa o saldo de leituras: 1 crédito cobre várias leituras (o mesmo arquivo não conta de novo). O CNIS em PDF do Meu INSS é lido pelo motor do app (sem IA); escaneado ou foto, pela IA.</Text>
          <SaldoLeituras escritorio={casoId !== "meu-caso"} testID="autodocs-saldo" />
          {aviso ? <Text style={s.ok} testID="autodocs-aviso">{aviso}</Text> : null}
          {erro ? <Text style={s.erro} testID="autodocs-erro">{erro}</Text> : null}
          <View style={s.slot} testID="autodocs-cnis">
            <View style={s.slotCab}><Text style={s.lab}>CNIS · Extrato previdenciário</Text>{l?.cnis_aplicado ? <Text style={s.tag}>✓ Já aplicado</Text> : null}</View>
            <DocLampada kind="cnis" testID="autodocs-lamp-cnis" />
            <EnviarDoc kind="cnis" caso={casoId} onSent={(r) => (!r || r.lido ? cnisEnviado() : undefined)} testID="autodocs-enviar-cnis" />
          </View>
          {!l ? <ActivityIndicator color={colors.brandPrimary} /> : l.itens.filter((it) => !so || so.includes(it.kind)).map((it) => (
            <View key={it.kind} style={s.slot} testID={`autodocs-${it.kind}`}>
              <View style={s.slotCab}><Text style={s.lab}>{NOMES[it.kind] || it.nome}</Text>{it.arquivos.length ? <Text style={s.tag}>{it.arquivos.length} anexado(s)</Text> : null}</View>
              <DocLampada kind={it.kind} nome={it.nome} testID={`autodocs-lamp-${it.kind}`} />
              {it.arquivos.map((a) => (
                <View key={a.doc_id} style={[s.arq, { flexWrap: "wrap" }]} testID={`autodocs-arq-${a.doc_id}`}>
                  <MaterialCommunityIcons name={a.aplicado ? "check-circle" : "file-outline"} size={20} color={a.aplicado ? colors.success : colors.muted} />
                  <View style={{ flex: 1, minWidth: 200 }}>
                    <Text style={[s.p, { color: colors.onSurface }]} numberOfLines={1}>{a.arquivo}</Text>
                    {a.resumo ? <Text style={[s.p, a.nao_recomendado ? { color: colors.warning, fontWeight: "700" } : null]} testID={a.nao_recomendado ? `autodocs-nao-usar-${a.doc_id}` : undefined}>{a.resumo}</Text> : null}
                    {a.nao_recomendado && !a.aplicado ? (
                      <Pressable onPress={() => ler(a.doc_id, true)} disabled={!!lendo} style={[s.bt2, { alignSelf: "flex-start", marginTop: 4 }]} testID={`autodocs-forcar-${a.doc_id}`} accessibilityRole="button"><Text style={s.bt2T}>Usar mesmo assim</Text></Pressable>
                    ) : null}
                  </View>
                  {a.lido ? (
                    <View style={{ gap: 4, flexDirection: "row", flexWrap: "wrap" }}>
                      <Pressable onPress={() => reanalisar(a.doc_id)} disabled={!!lendo} style={s.bt2} testID={`autodocs-reanalisar-${a.doc_id}`} accessibilityRole="button">
                        {lendo === a.doc_id ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.bt2T}>Reanalisar</Text>}
                      </Pressable>
                      {subst === a.doc_id ? (
                        <>
                          <Pressable onPress={() => substituir(a.doc_id)} disabled={!!lendo} style={[s.bt2, { borderColor: colors.error }]} testID={`autodocs-substituir-ok-${a.doc_id}`} accessibilityRole="button"><Text style={[s.bt2T, { color: colors.error }]}>Confirmar</Text></Pressable>
                          <Pressable onPress={() => setSubst("")} style={s.bt2} testID={`autodocs-substituir-cancelar-${a.doc_id}`} accessibilityRole="button"><Text style={s.bt2T}>Cancelar</Text></Pressable>
                        </>
                      ) : (
                        <Pressable onPress={() => setSubst(a.doc_id)} disabled={!!lendo} style={s.bt2} testID={`autodocs-substituir-${a.doc_id}`} accessibilityRole="button"><Text style={s.bt2T}>Substituir</Text></Pressable>
                      )}
                    </View>
                  ) : null}
                  {exc === a.doc_id ? (
                    <Pressable onPress={() => excluir(a.doc_id)} disabled={!!lendo} style={[s.bt2, { borderColor: colors.error }]} testID={`autodocs-excluir-ok-${a.doc_id}`} accessibilityRole="button"><Text style={[s.bt2T, { color: colors.error }]}>Excluir?</Text></Pressable>
                  ) : (
                    <Pressable onPress={() => setExc(a.doc_id)} disabled={!!lendo} style={[s.bt2, { minWidth: 44 }]} testID={`autodocs-excluir-${a.doc_id}`} accessibilityRole="button" accessibilityLabel="Excluir documento"><MaterialCommunityIcons name="trash-can-outline" size={20} color={colors.error} /></Pressable>
                  )}
                  {(!a.lido || !a.aplicado) && !a.nao_recomendado && !a.lido ? (
                    <Pressable onPress={() => ler(a.doc_id)} disabled={!!lendo} style={s.bt2} testID={`autodocs-ler-${a.doc_id}`} accessibilityRole="button">
                      {lendo === a.doc_id ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.bt2T}>Analisar</Text>}
                    </Pressable>
                  ) : null}
                </View>
              ))}
              <EnviarDoc kind={it.kind} caso={casoId} onSent={(r) => (r?.doc_id ? ler(r.doc_id) : carregar())} testID={`autodocs-enviar-${it.kind}`} />
              {it.kind === "ppp" ? <PppQuestionario casoId={casoId} /> : null}
            </View>
          ))}
          {casoId !== "meu-caso" ? (
            <View style={{ gap: 4 }}>
              <Pressable onPress={cumprir} style={[s.bt2, { alignSelf: "stretch" }]} testID="autodocs-cumprir" accessibilityRole="button"><Text style={s.bt2T}>✓ Registrar o serviço como realizado</Text></Pressable>
              {cumprido ? <Text style={s.ok} testID="autodocs-cumprido">{cumprido}</Text> : null}
              {erro ? <Text style={s.erro} testID="autodocs-cumprir-erro">{erro}</Text> : null}
            </View>
          ) : null}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lab: { flex: 1, fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  slot: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  slotCab: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  tag: { fontSize: 12, fontWeight: "800", color: colors.success },
  arq: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, padding: spacing.xs, borderRadius: radius.sm, backgroundColor: colors.surface },
  bt2: { minHeight: 44, minWidth: 88, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary },
  bt2T: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  ok: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandTertiary },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
});
