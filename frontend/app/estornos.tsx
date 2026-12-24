import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";

const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",")}`;

/** Meus serviços e estornos: pedir estorno pelos gatilhos da política e acompanhar estado, valor e prazo. */
export default function Estornos() {
  const [peds, setPeds] = useState<any[] | null>(null);
  const [ests, setEsts] = useState<any[]>([]);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [cont, setCont] = useState<Record<string, string>>({});
  const [conf, setConf] = useState<string | null>(null);  // confirmação em dois toques
  const load = useCallback(() => {
    api<any[]>("/servicos/pedidos").then(setPeds).catch(() => setPeds([]));
    api<any[]>("/estornos").then(setEsts).catch(() => setEsts([]));
  }, []);
  useFocusEffect(load);
  const pedir = async (pedido_id: string, gatilho: string, extra: any = {}) => {
    setMsg(null);
    try { await api("/estornos", { method: "POST", body: JSON.stringify({ pedido_id, gatilho, ...extra }) }); setMsg({ ok: true, t: "Estorno solicitado. Você acompanha o andamento por aqui." }); load(); }
    catch (e: any) {
      let t = "Não foi possível pedir o estorno agora.";
      try { const d = JSON.parse(String(e?.message)); t = d.texto || t; if (d.codigo === "TE-02") t += " Você pode enviar de novo em Meus documentos, ou tocar em “Quero o valor de volta”."; } catch { if (String(e?.message) === "estorno_duplicado") t = "Este serviço já tem um estorno."; }
      setMsg({ ok: false, t });
    }
  };
  const contestar = async (id: string) => { try { await api(`/estornos/${id}/contestar`, { method: "POST", body: JSON.stringify({ motivo: cont[id] || "" }) }); load(); } catch { setMsg({ ok: false, t: "Escreva o motivo da contestação." }); } };
  const recibo = async (id: string) => Linking.openURL(`${API_URL}/api/estornos/${id}/comprovante?token=${encodeURIComponent((await getToken()) || "")}`);
  const pagos = (peds || []).filter((p) => p.status === "pago" && p.centavos > 0 && !p.estorno);
  return (
    <View style={s.root}>
      <ScreenHeader title="Meus serviços e estornos" />
      <ScrollView contentContainerStyle={s.scroll}>
        {msg ? <Text style={[s.lead, { color: msg.ok ? colors.success : colors.error }]} testID="estorno-msg">{msg.t}</Text> : null}
        {ests.map((e) => {
          const a = e.acompanhamento;
          return (
            <View key={e.estorno_id} style={s.card} testID={`estorno-${e.estorno_id}`}>
              <Text style={s.h2}>{a.titulo}: {e.servico}</Text>
              <Text style={s.state}>{a.estado}</Text>
              <Text style={s.t}>{a.valor}</Text>
              {a.prazo ? <Text style={s.small}>{a.prazo}</Text> : null}
              {a.motivo ? <Text style={s.small}>{a.motivo}</Text> : null}
              {e.memoria ? <Text style={s.small}>Conta: {e.memoria.conta}</Text> : null}
              {a.aviso ? <Text style={[s.small, { color: colors.error }]}>{a.aviso}</Text> : null}
              {a.acao_primaria ? <Pressable testID={`estorno-recibo-${e.estorno_id}`} onPress={() => recibo(e.estorno_id)} style={s.btn}><Text style={s.btnT}>{a.acao_primaria}</Text></Pressable> : null}
              {e.estado === "recusado" ? (<>
                <TextInput value={cont[e.estorno_id] || ""} onChangeText={(v) => setCont({ ...cont, [e.estorno_id]: v })} placeholder="Por que você não concorda?" placeholderTextColor={colors.muted} style={s.input} multiline />
                <Pressable testID={`estorno-contestar-${e.estorno_id}`} onPress={() => contestar(e.estorno_id)} style={s.btnO}><Text style={s.btnOT}>Contestar</Text></Pressable>
              </>) : null}
              {e.estado === "falhou" ? <Pressable onPress={() => api(`/estornos/${e.estorno_id}/tentar-de-novo`, { method: "POST" }).then(load).catch(load)} style={s.btnO}><Text style={s.btnOT}>Tentar de novo</Text></Pressable> : null}
              <Text style={s.small}>{a.apoio}</Text>
            </View>
          );
        })}
        <Text style={s.h2}>Serviços pagos</Text>
        {peds === null ? <ActivityIndicator color={colors.brandPrimary} /> : !pagos.length ? <Text style={s.small}>Nenhum serviço pago sem estorno.</Text> : pagos.map((p) => (
          <View key={p.pedido_id} style={s.card} testID={`pedido-${p.pedido_id}`}>
            <Text style={s.t}>{p.nome}</Text>
            <Text style={s.small}>Valor pago {brl(p.centavos)}</Text>
            {p.pode_desistir ? (<>
              <Text style={s.small}>Você pode desistir em até 7 dias da compra e receber o valor integral.</Text>
              <Pressable testID={`pedido-desistir-${p.pedido_id}`} onPress={() => (conf === `d-${p.pedido_id}` ? (setConf(null), pedir(p.pedido_id, "arrependimento")) : setConf(`d-${p.pedido_id}`))} style={s.btnO}>
                <Text style={s.btnOT}>{conf === `d-${p.pedido_id}` ? "Toque de novo para confirmar a desistência" : "Desistir e receber o valor"}</Text></Pressable>
            </>) : null}
            {p.pode_cancelar ? (conf === `c-${p.pedido_id}` ? (<>
              <Text style={s.small}>Cancelamento após 7 dias: devolvemos o período não usado, descontada a multa de 30% sobre esse residual.</Text>
              <Pressable testID={`pedido-cancelar-sim-${p.pedido_id}`} onPress={() => { setConf(null); pedir(p.pedido_id, "cancelamento"); }} style={s.btnO}><Text style={s.btnOT}>Confirmar cancelamento</Text></Pressable>
            </>) : <Pressable testID={`pedido-cancelar-${p.pedido_id}`} onPress={() => setConf(`c-${p.pedido_id}`)} style={s.btnO}><Text style={s.btnOT}>Cancelar assinatura</Text></Pressable>) : null}
            <Pressable testID={`pedido-ilegivel-${p.pedido_id}`} onPress={() => pedir(p.pedido_id, "documento_nao_verificavel")} style={s.btnO}><Text style={s.btnOT}>O documento não pôde ser lido</Text></Pressable>
            <Pressable testID={`pedido-valor-volta-${p.pedido_id}`} onPress={() => pedir(p.pedido_id, "documento_nao_verificavel", { recusou_recaptura: true })} style={s.link}><Text style={s.linkT}>Quero o valor de volta em vez de enviar de novo</Text></Pressable>
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  state: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.xs },
  input: { minHeight: 72, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.xs },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  btnO: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.xs, paddingHorizontal: spacing.sm },
  btnOT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.sm, fontWeight: "600", color: colors.brandPrimary, textDecorationLine: "underline" },
});
