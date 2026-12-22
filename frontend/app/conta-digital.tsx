import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { Abertura } from "@/src/components/conta/Abertura";
import { Cobrar } from "@/src/components/conta/Cobrar";
import { Transferir } from "@/src/components/conta/Transferir";
import { Acertos } from "@/src/components/conta/Acertos";
import { EnviarDocAsaas } from "@/src/components/conta/EnviarDocAsaas";
import { Selo, brl, erroTexto, ui } from "@/src/components/conta/ui";
import { api } from "@/src/utils/api";
import { colors, spacing } from "@/src/theme";

const ABAS: [string, string][] = [["conta", "Conta"], ["cobrar", "Cobrar"], ["transferir", "Transferir"], ["extrato", "Extrato"], ["acertos", "Acertos"]];

/** Conta Digital (Asaas): abertura PF/PJ, verificação (KYC), cobranças, transferências e extrato. */
export default function ContaDigital() {
  const [d, setD] = useState<any>(null);
  const [aba, setAba] = useState("conta");
  const [ext, setExt] = useState<any[] | null>(null);
  const [ver, setVer] = useState(false);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const load = useCallback((atualizar = true) => api<any>(`/office/conta-digital${atualizar ? "?atualizar=true" : ""}`).then(setD).catch((e) => setD({ erroCarga: erroTexto(e) })), []);
  const loadExt = useCallback(() => api<any[]>("/office/conta-digital/extrato").then(setExt).catch(() => setExt([])), []);
  useFocusEffect(useCallback(() => { load(); loadExt(); }, [load, loadExt]));
  const pix = async () => {
    setBusy("pix"); setMsg("");
    try { const r = await api<any>("/office/conta-digital/pix-chave", { method: "POST" }); setMsg(`Chave Pix criada: ${r.chave}`); load(); }
    catch (e) { setMsg(erroTexto(e)); } finally { setBusy(""); }
  };
  const aprovada = d?.status === "APPROVED";
  const abas = ABAS.filter(([k]) => (k !== "transferir" && k !== "acertos") || d?.dono);
  return (
    <View style={s.root}>
      <ScreenHeader title="Conta Digital" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled" testID="conta-digital">
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erroCarga ? <Text style={ui.err}>{d.erroCarga}</Text> : !d.aberta ? (
          d.dono ? <Abertura onAberta={(x) => { setD(x); setAba("conta"); }} /> : <View style={ui.card}><Text style={ui.p} testID="cd-so-dono">A Conta Digital ainda não foi aberta. Só o dono do espaço pode abrir.</Text></View>
        ) : (<>
          <View style={s.abas} accessibilityRole="tablist">
            {abas.map(([k, l]) => { const on = aba === k; return (
              <Pressable key={k} testID={`cd-aba-${k}`} onPress={() => setAba(k)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} style={[s.aba, on && s.abaOn]}>
                <Text style={[s.abaT, on && { color: colors.brandPrimary }]}>{l}</Text>
              </Pressable>); })}
          </View>
          {d.bloqueada ? <Text style={ui.err} testID="cd-bloqueada">Conta Digital bloqueada pela equipe do Aposentei!{d.bloqueio_motivo ? `: ${d.bloqueio_motivo}` : ""}. Fale com o suporte.</Text> : null}
          {aba === "acertos" ? <Acertos /> : aba === "conta" ? (
            <View style={ui.card} testID="cd-status">
              <View style={ui.lin}><Text style={[ui.h, { flex: 1 }]}>{d.nome}</Text><Selo st={d.status} /></View>
              {d.dono ? (
                <View style={ui.lin}>
                  <View style={{ flex: 1 }}><Text style={ui.label}>Saldo disponível</Text><Text style={ui.saldo} testID="cd-saldo">{ver ? brl(d.saldo) : "R$ ••••••"}</Text></View>
                  <Pressable onPress={() => setVer(!ver)} testID="cd-ver-saldo" style={s.icone} accessibilityLabel={ver ? "Ocultar saldo" : "Mostrar saldo"}>
                    <MaterialCommunityIcons name={ver ? "eye-off-outline" : "eye-outline"} size={24} color={colors.onSurface} />
                  </Pressable>
                </View>
              ) : null}
              {d.status === "REJECTED" ? <Text style={ui.err}>O Asaas recusou o cadastro. Veja as pendências abaixo ou fale com o suporte do Asaas.</Text> : null}
              {!aprovada ? <Text style={ui.p}>Conta em análise. Cobranças e transferências ficam liberadas quando o Asaas aprovar.</Text> : null}
              {!aprovada && d.status !== "REJECTED" && !(d.documentos || []).some((x: any) => x.url) ? (
                <Text style={ui.p} testID="cd-app-asaas">Se o Asaas pedir selfie ou foto do documento e não aparecer o link aqui, conclua pelo aplicativo oficial do Asaas, entrando com o e-mail da conta. Depois toque em Atualizar status.</Text>
              ) : null}
              {(d.documentos || []).length ? (<>
                <Text style={ui.t}>Documentos para o Asaas validar a conta</Text>
                <Text style={ui.p}>Envie cada documento pedido (PDF, JPG ou PNG, até 10 MB). Os que pedem selfie ou foto do documento abrem pelo link seguro do Asaas.</Text>
                {d.documentos.map((x: any) => (
                  <View key={x.id || x.titulo} style={[ui.lin, { alignItems: "flex-start" }]}>
                    <MaterialCommunityIcons name="file-alert-outline" size={20} color={colors.warning} />
                    <View style={{ flex: 1, gap: 4 }}>
                      <Text style={ui.t}>{x.titulo}</Text>{x.descricao ? <Text style={ui.p}>{x.descricao}</Text> : null}
                      {x.status === "PENDING" && x.enviados ? <Text style={ui.p}>Arquivo enviado: aguardando a análise do Asaas.</Text> : null}
                      {d.dono && !x.url ? <EnviarDocAsaas grupo={x.id} onEnviado={(n) => setD(n)} /> : null}
                    </View>
                  </View>
                ))}
                {d.documentos.filter((x: any) => x.url).map((x: any, i: number) => (
                  <PrimaryButton key={x.id || i} testID={i ? `cd-verificar-${i}` : "cd-verificar"} title={`Enviar pelo link do Asaas: ${x.titulo}`} onPress={() => Linking.openURL(x.url)} />
                ))}
              </>) : null}
              {aprovada && d.dono ? (d.pix_chave ? <Text style={ui.p} selectable>Chave Pix aleatória: {d.pix_chave}</Text>
                : <PrimaryButton testID="cd-pix" title="Gerar chave Pix aleatória" variant="outline" loading={busy === "pix"} onPress={pix} />) : null}
              {msg ? <Text style={ui.p} testID="cd-msg">{msg}</Text> : null}
              {d.erro ? <Text style={ui.err}>{d.erro}</Text> : null}
              <PrimaryButton testID="cd-atualizar" title="Atualizar status" variant="outline" onPress={() => { setD(null); load(); }} />
            </View>
          ) : aba === "cobrar" ? (aprovada ? <Cobrar taxa={d.taxa_pct} onFeita={loadExt} /> : <View style={ui.card}><Text style={ui.p} testID="cd-bloq">Cobranças liberadas depois da aprovação da conta.</Text></View>)
            : aba === "transferir" ? (aprovada ? <Transferir onFeita={() => { load(); loadExt(); }} /> : <View style={ui.card}><Text style={ui.p}>Transferências liberadas depois da aprovação da conta.</Text></View>) : (
            <View style={ui.card} testID="cd-extrato">
              <Text style={ui.h}>Cobranças e transferências</Text>
              {ext === null ? <ActivityIndicator color={colors.brandPrimary} /> : !ext.length ? <Text style={ui.p}>Nada por aqui ainda.</Text> : ext.map((x) => (
                <View key={x.asaas_id || x.em} style={s.linha} testID={`cd-ext-${x.asaas_id}`}>
                  <View style={{ flex: 1 }}>
                    <Text style={ui.t}>{x.tipo === "COBRANCA" ? "Cobrança" : "Transferência"} · {x.forma === "CREDIT_CARD" ? "Cartão" : x.forma === "ASAAS_WALLET" ? "Entre contas" : x.forma}</Text>
                    <Text style={ui.p} numberOfLines={2}>{new Date(x.em).toLocaleDateString("pt-BR")} · {x.contraparte}{x.descricao ? ` · ${x.descricao}` : ""}</Text>
                  </View>
                  <View style={{ alignItems: "flex-end", gap: 4 }}>
                    <Text style={[ui.t, { color: x.tipo === "COBRANCA" ? colors.success : colors.onSurface }]}>{x.tipo === "COBRANCA" ? "+" : "−"} {brl(x.valor)}</Text>
                    <Selo st={x.status} />
                  </View>
                </View>
              ))}
            </View>
          )}
        </>)}
        {d ? <Text style={s.bcb} testID="cd-aviso-bcb">{d.aviso || "Serviços financeiros e conta de pagamento fornecidos por Asaas Gestão Financeira Instituição de Pagamento S.A."}</Text> : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 820, alignSelf: "center", paddingBottom: spacing.xxl },
  abas: { flexDirection: "row", gap: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.divider },
  aba: { flex: 1, minHeight: 48, alignItems: "center", justifyContent: "center", borderBottomWidth: 3, borderBottomColor: "transparent" },
  abaOn: { borderBottomColor: colors.brandPrimary },
  abaT: { fontWeight: "800", color: colors.muted },
  icone: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  bcb: { fontSize: 12, color: colors.muted, textAlign: "center", marginTop: spacing.md },
});
