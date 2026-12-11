import { useCallback, useEffect, useState } from "react";
import { Pressable, Switch, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { cs } from "./estilo";

/** Aviso automático pelo WhatsApp quando o cliente muda de etapa (texto por etapa; vazio = não avisa). */
export function CrmAvisos() {
  const [d, setD] = useState<any>(null);
  const [aberto, setAberto] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => api<any>("/office/crm/avisos").then(setD).catch(() => setD(null)), []);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const salvar = async (ativo = d.ativo) => {
    setBusy(true); setMsg(null);
    try {
      await api("/office/crm/avisos", { method: "PUT", body: JSON.stringify({ ativo, textos: Object.fromEntries(d.etapas.map((e: any) => [e.key, e.texto])) }) });
      setD({ ...d, ativo }); setMsg({ ok: true, t: "Avisos salvos." });
    } catch { setMsg({ ok: false, t: "Não foi possível salvar os avisos." }); } finally { setBusy(false); }
  };
  return (
    <View style={cs.card} testID="crm-avisos">
      <View style={cs.row}>
        <MaterialCommunityIcons name="bell-ring-outline" size={22} color={colors.warning} />
        <View style={{ flex: 1 }}>
          <Text style={[cs.nome, { fontSize: 16 }]}>Aviso automático de etapa</Text>
          <Text style={cs.p}>{d.ativo ? "Ligado: o cliente recebe uma mensagem quando muda de etapa." : "Desligado."}</Text>
        </View>
        <View style={{ minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" }}><Switch testID="crm-avisos-ativo" value={d.ativo} disabled={busy || !d.pode_editar} onValueChange={(v) => salvar(v)} trackColor={{ true: colors.brandPrimary, false: colors.border }} /></View>
      </View>
      {d.pode_editar ? <Pressable testID="crm-avisos-editar" onPress={() => setAberto(!aberto)} style={[cs.mover, { marginLeft: 0 }]} accessibilityRole="button">
        <Text style={cs.moverT}>{aberto ? "Fechar textos" : "Editar textos por etapa"}</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={20} color={colors.onSurface} />
      </Pressable> : null}
      {aberto ? <View style={{ gap: spacing.sm }}>
        <Text style={cs.p}>Use {"{nome}"}, {"{etapa}"} e {"{espaco}"}. Deixe em branco para não avisar naquela etapa.</Text>
        {d.etapas.map((e: any, i: number) => (
          <View key={e.key} style={{ gap: 4 }}>
            <Text style={cs.label}>{e.funil} · {e.label}</Text>
            <TextInput testID={`crm-aviso-${e.key}`} style={[cs.input, { minHeight: 70, textAlignVertical: "top", paddingTop: 10 }]} multiline maxLength={1000} value={e.texto}
              placeholder="Sem aviso nesta etapa" placeholderTextColor={colors.muted}
              onChangeText={(v) => setD({ ...d, etapas: d.etapas.map((x: any, j: number) => (j === i ? { ...x, texto: v } : x)) })} />
          </View>
        ))}
        <PrimaryButton testID="crm-avisos-salvar" title="Salvar textos" loading={busy} onPress={() => salvar()} />
      </View> : null}
      {msg ? <Text style={[cs.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
    </View>
  );
}
