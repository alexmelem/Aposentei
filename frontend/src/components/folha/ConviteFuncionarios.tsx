import { useState } from "react";
import { ActivityIndicator, Alert, Platform, Pressable, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { ps } from "./estiloPonto";

/** Convite pelo WhatsApp conectado da empresa: quem ainda não entrou no app recebe o link e o passo a passo para entrar com o CPF. */
export function ConviteFuncionarios({ eid }: { eid: string }) {
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const confirmar = () => {  // envio para todos: pergunta antes
    const t = "Enviar o convite pelo WhatsApp da empresa para os funcionários que ainda não entraram no app? Quem já foi convidado nos últimos 7 dias não recebe de novo.";
    if (Platform.OS === "web") { if (window.confirm(t)) enviar(); }
    else Alert.alert("Enviar convites", t, [{ text: "Cancelar", style: "cancel" }, { text: "Enviar", onPress: enviar }]);
  };
  const enviar = async () => {
    setBusy(true); setErr(null); setR(null);
    try { setR(await api(`/folha/empresas/${eid}/convites-whatsapp`, { method: "POST", body: JSON.stringify({ func_ids: [] }) })); }
    catch (e) { setErr(msgErro(e, "Não foi possível enviar os convites agora.")); }
    finally { setBusy(false); }
  };
  return (
    <View style={ps.card} testID="convite-funcionarios">
      <View style={ps.row}>
        <MaterialCommunityIcons name="whatsapp" size={24} color={colors.success} />
        <Text style={[ps.h, { flex: 1 }]}>Convidar funcionários para o app</Text>
      </View>
      <Text style={ps.p}>Envia pelo WhatsApp da empresa o link para baixar o Aposentei! e entrar com o CPF. Vai só para quem tem celular no cadastro e ainda não entrou.</Text>
      <Pressable testID="convite-enviar" onPress={confirmar} disabled={busy} style={[ps.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrand} /> : <Text style={ps.btnT}>Enviar convites pelo WhatsApp</Text>}
      </Pressable>
      {err ? <Text style={ps.err} testID="convite-erro">{err}</Text> : null}
      {r ? (
        <View testID="convite-resultado" style={{ gap: 2 }}>
          <Text style={ps.ok}>{r.enviados} convite(s) enviado(s).{r.ja_no_app ? ` ${r.ja_no_app} já usa(m) o app.` : ""}{r.ja_convidados ? ` ${r.ja_convidados} já convidado(s) nos últimos 7 dias.` : ""}</Text>
          {r.sem_telefone.length ? <Text style={ps.p}>Sem celular no cadastro: {r.sem_telefone.join(", ")}.</Text> : null}
          {r.falhou.length ? <Text style={ps.err}>Não saiu para: {r.falhou.join(", ")}. Confira o WhatsApp conectado.</Text> : null}
        </View>
      ) : null}
    </View>
  );
}
