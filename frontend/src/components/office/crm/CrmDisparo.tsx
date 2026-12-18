import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { PassoTitulo } from "@/src/components/ui/Etapas";
import { cs } from "./estilo";
import { CrmAvisos } from "./CrmAvisos";
import { ModelosChips, preencherModelo, useModelos } from "./CrmRespostas";

const STATUS: Record<string, string> = { enviando: "Enviando", concluido: "Concluído", cancelado: "Cancelado", pausado: "Pausado: WhatsApp desconectado" };

/** Disparo em massa pelo WhatsApp para as pessoas das etapas escolhidas, enviado aos poucos. */
export function CrmDisparo() {
  const [funil, setFunil] = useState<any>(null);
  const [ets, setEts] = useState<string[]>([]);
  const [texto, setTexto] = useState("");
  const { d: modelos } = useModelos();
  const [previa, setPrevia] = useState<any>(null);
  const [lista, setLista] = useState<any[]>([]);
  const [confirmar, setConfirmar] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const loadLista = useCallback(() => api<any[]>("/office/crm/disparos").then(setLista).catch(() => {}), []);
  useEffect(() => { api<any>("/office/crm/funil").then(setFunil).catch((e) => setMsg({ ok: false, t: msgErro(e) })); loadLista(); }, [loadLista]);
  useEffect(() => {
    setConfirmar(false);
    if (!ets.length) { setPrevia(null); return; }
    api<any>(`/office/crm/disparos/previa?etapas=${ets.join(",")}`).then(setPrevia).catch(() => setPrevia(null));
  }, [ets]);
  const andamento = lista.some((d) => d.status === "enviando");
  useEffect(() => { if (!andamento && msg?.ok) setMsg(null); }, [andamento]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (andamento) { const t = setInterval(loadLista, 5000); return () => clearInterval(t); } }, [andamento, loadLista]);
  const enviar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/crm/disparos", { method: "POST", body: JSON.stringify({ texto, etapas: ets }) });
      setMsg({ ok: true, t: `Disparo iniciado para ${r.total} pessoa(s)${r.sem_conta ? ` (${r.sem_conta} sem conta em aberto ficaram de fora)` : ""}. Você pode sair desta tela; o envio continua.` });
      setTexto(""); setEts([]); setConfirmar(false); loadLista();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const retomar = async (id: string) => { try { await api(`/office/crm/disparos/${id}/retomar`, { method: "POST" }); loadLista(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } };
  const cancelar = async (id: string) => { try { await api(`/office/crm/disparos/${id}/cancelar`, { method: "POST" }); loadLista(); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } };
  if (!funil) return msg ? <Text style={cs.err}>{msg.t}</Text> : <ActivityIndicator color={colors.brandPrimary} />;
  const minutos = previa ? Math.max(1, Math.ceil((previa.total * 9) / 60)) : 0;

  return (
    <View style={{ gap: spacing.md }} testID="crm-disparo">
      <CrmAvisos />
      <View style={cs.card}>
        <PassoTitulo n={1}>Para quem</PassoTitulo>
        {funil.funis.map((f: any) => (
          <View key={f.key} style={{ gap: 4 }}>
            <Text style={cs.p}>{f.label}</Text>
            <View style={cs.chips}>
              {f.etapas.map((e: any) => {
                const on = ets.includes(e.key);
                return (
                  <Pressable key={e.key} testID={`disp-etapa-${e.key}`} onPress={() => setEts(on ? ets.filter((x) => x !== e.key) : [...ets, e.key])}
                    style={[cs.chip, { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48 }, on && { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary }]} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
                    <MaterialCommunityIcons name={on ? "checkbox-marked" : "checkbox-blank-outline"} size={24} color={colors.brandPrimary} />
                    <Text style={cs.chipT}>{e.label} ({e.count})</Text>
                  </Pressable>
                );
              })}
            </View>
          </View>
        ))}
        {previa ? <Text style={[cs.t, { fontWeight: "700" }]} testID="disp-previa">
          {previa.total} pessoa(s) com WhatsApp{previa.sem_whatsapp ? ` · ${previa.sem_whatsapp} sem número válido ficam de fora` : ""}
        </Text> : null}
        {previa?.nomes?.length ? <Text style={cs.p} numberOfLines={2}>{previa.nomes.join(", ")}{previa.total > previa.nomes.length ? "…" : ""}</Text> : null}
      </View>
      <View style={cs.card}>
        <PassoTitulo n={2}>Mensagem</PassoTitulo>
        {modelos?.respostas?.length ? <ModelosChips testID="disp-modelo" modelos={modelos.respostas} onUsar={(m) => setTexto(preencherModelo(m.texto, modelos.espaco, null, null, m.categoria === "cobrancas"))} /> : null}
        <TextInput testID="disp-texto" style={[cs.input, { minHeight: 110, textAlignVertical: "top", paddingTop: 12 }]} multiline maxLength={2000} value={texto} onChangeText={setTexto}
          placeholder="Ex.: Olá, {nome}! Passando para lembrar que…" placeholderTextColor={colors.muted} />
        <Text style={cs.p}>Use {"{nome}"} para o primeiro nome de cada pessoa. Troque o que estiver entre colchetes, como [data] e [valor], antes de enviar.</Text>
        {/\{(valor|data)\}/.test(texto) ? <Text testID="disp-conta-aviso" style={[cs.p, { color: colors.brandPrimary }]}>{"{valor}"} e {"{data}"} saem da próxima conta em aberto de cada pessoa no Financeiro. Quem não tem conta em aberto fica de fora.</Text> : null}
      </View>
      <View style={[cs.card, cs.row, { alignItems: "flex-start", backgroundColor: "#FFF4D6", borderColor: colors.accent }]}>
        <MaterialCommunityIcons name="shield-alert-outline" size={22} color={colors.warning} />
        <Text style={[cs.p, { flex: 1, color: colors.warning }]}>Para proteger o número, as mensagens saem uma a uma, com 6 a 12 segundos entre elas (até 300 por vez). Envie só para quem já é seu cliente.</Text>
      </View>
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="disp-msg">{msg.t}</Text> : null}
      {!confirmar ? <PrimaryButton testID="disp-revisar" title={!previa?.total ? "Escolha as etapas" : /\[(data|valor|link|documento)\]/.test(texto) ? "Complete o que está entre colchetes" : `Enviar para ${previa.total} pessoa(s)`} disabled={!previa?.total || texto.trim().length < 5 || /\[(data|valor|link|documento)\]/.test(texto) || andamento}
        onPress={() => setConfirmar(true)} /> : <View style={cs.card}>
        <Text style={cs.t}>Confirma o envio para <Text style={cs.b}>{previa.total} pessoa(s)</Text>? Leva cerca de {minutos} minuto(s).</Text>
        <PrimaryButton testID="disp-confirmar" title="Confirmar e enviar" loading={busy} onPress={enviar} />
        <PrimaryButton testID="disp-voltar" title="Voltar" variant="outline" onPress={() => setConfirmar(false)} />
      </View>}
      {andamento ? <Text style={cs.p}>Há um disparo em andamento. Espere terminar para iniciar outro.</Text> : null}
      {lista.length ? <Text style={cs.label}>Disparos recentes</Text> : null}
      {lista.map((d) => (
        <View key={d.disparo_id} style={cs.card} testID={`disp-${d.disparo_id}`}>
          <View style={cs.row}>
            <Text style={[cs.nome, { fontSize: 16 }]} numberOfLines={1}>{d.etapas_nomes.join(", ")}</Text>
            <Text style={[cs.p, { fontWeight: "700", color: d.status === "concluido" && !d.enviados ? colors.error : d.status === "concluido" ? colors.success : d.status === "enviando" ? colors.warning : colors.muted }]}>{d.status === "concluido" && !d.enviados && d.falhas ? "Não enviado" : d.status === "pausado" ? `Pausado: ${d.motivo === "whatsapp_vencido" ? "conexão vencida" : d.motivo === "provedor_fora" ? "WhatsApp sem resposta" : "WhatsApp desconectado"}` : STATUS[d.status] || d.status}</Text>
          </View>
          <Text style={cs.p} numberOfLines={2}>{d.texto}</Text>
          <View style={{ height: 8, borderRadius: 4, backgroundColor: colors.surfaceTertiary, overflow: "hidden" }}>
            <View style={{ height: 8, width: `${Math.round(((d.enviados + d.falhas) / Math.max(1, d.total)) * 100)}%`, backgroundColor: colors.accent }} />
          </View>
          <Text style={cs.p}>{d.enviados} de {d.total} enviadas{d.falhas ? ` · ${d.falhas} falharam` : ""} · {new Date(d.criado_em).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}</Text>
          {d.falhas_nomes?.length ? <Text style={cs.p} numberOfLines={2}>Falharam: {d.falhas_nomes.join(", ")}</Text> : null}
          {d.status === "pausado" ? <PrimaryButton testID={`disp-retomar-${d.disparo_id}`} title={`Retomar (${d.pendentes} faltam)`} variant="outline" onPress={() => retomar(d.disparo_id)} /> : null}
          {d.status === "enviando" && d.motivo === "provedor_fora" ? <Text style={[cs.p, { color: colors.warning }]}>O WhatsApp não respondeu. Nova tentativa em alguns minutos.</Text> : null}
          {d.status === "enviando" || d.status === "pausado" ? <Pressable testID={`disp-cancelar-${d.disparo_id}`} onPress={() => cancelar(d.disparo_id)} style={[cs.mover, { marginLeft: 0 }]}>
            <MaterialCommunityIcons name="stop-circle-outline" size={20} color={colors.error} /><Text style={[cs.moverT, { color: colors.error }]}>Parar envio</Text>
          </Pressable> : null}
        </View>
      ))}
    </View>
  );
}
