import { useState } from "react";
import { Linking, Pressable, Text, TextInput, View } from "react-native";
import { compartilhar } from "@/src/utils/compartilhar";
import * as Clipboard from "expo-clipboard";
import { colors } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./crm/estilo";

const FORMAS: [string, string][] = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];
const PAGO = ["RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"];

/** Cobrar uma conta a receber pela Conta Digital; quando o Asaas avisar o pagamento, a conta é baixada sozinha. */
export function CobrarLanc({ l, onMudou }: { l: any; onMudou: () => void }) {
  const [aberto, setAberto] = useState(false);
  const [forma, setForma] = useState("PIX");
  const [doc, setDoc] = useState("");
  const [nome, setNome] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [copiado, setCopiado] = useState(false);
  const cb = l.cobranca;
  if (l.tipo !== "receber" || l.pago_em) {
    return l.pago_em && ["conta_digital", "asaas"].includes(l.baixa) ? <Text style={[cs.p, { color: colors.success }]} testID="gest-baixa-auto">Baixa automática {l.baixa === "asaas" ? "pela conta Asaas" : "pela Conta Digital"}</Text> : null;
  }
  if (cb && !["CANCELLED", "DELETED", "REFUNDED"].includes(cb.status)) {
    const codigo = cb.copia_cola || cb.linha || cb.link;
    return (
      <View style={{ width: "100%", gap: 4 }} testID="gest-cobranca">
        <Text style={cs.p}>Cobrança {cb.forma === "CREDIT_CARD" ? "por cartão" : cb.forma === "BOLETO" ? "por boleto" : "por Pix"} enviada · {PAGO.includes(cb.status) ? "paga" : cb.status === "OVERDUE" ? "vencida" : "aguardando pagamento"}. A conta é baixada sozinha quando pagar.</Text>
        <View style={[cs.row, { flexWrap: "wrap" }]}>
          {codigo ? <Pressable testID="gest-cob-copiar" onPress={async () => { await Clipboard.setStringAsync(codigo); setCopiado(true); }} style={cs.chip}><Text style={cs.chipT}>{copiado ? "Copiado" : cb.copia_cola ? "Copiar Pix" : cb.linha ? "Copiar linha" : "Copiar link"}</Text></Pressable> : null}
          {cb.link ? <Pressable testID="gest-cob-compartilhar" onPress={() => compartilhar(`Pagamento: ${cb.link}`, "Cobrança")} style={cs.chip}><Text style={cs.chipT}>Enviar link</Text></Pressable> : null}
          {cb.pdf ? <Pressable testID="gest-cob-pdf" onPress={() => Linking.openURL(cb.pdf)} style={cs.chip}><Text style={cs.chipT}>Boleto PDF</Text></Pressable> : null}
        </View>
      </View>
    );
  }
  const cobrar = async () => {
    setBusy(true); setErr("");
    try { await api(`/office/gestao/lancamentos/${l.lanc_id}/cobrar`, { method: "POST", body: JSON.stringify({ forma, cpfCnpj: doc, nome }) }); setAberto(false); onMudou(); }
    catch (e) { setErr(msgErro(e, "Não foi possível gerar a cobrança agora.")); } finally { setBusy(false); }
  };
  if (!aberto) return <Pressable testID="gest-lanc-cobrar" onPress={() => setAberto(true)} style={cs.chip}><Text style={cs.chipT}>Cobrar pela Conta Digital</Text></Pressable>;
  return (
    <View style={{ width: "100%", gap: 6 }} testID="gest-cobrar-form">
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        {FORMAS.map(([k, t]) => (
          <Pressable key={k} testID={`gest-cob-forma-${k}`} onPress={() => setForma(k)} accessibilityRole="radio" accessibilityState={{ checked: forma === k }} style={[cs.chip, forma === k && cs.chipOn]}>
            <Text style={[cs.chipT, forma === k && cs.chipTOn]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      {!l.client_id ? <TextInput testID="gest-cob-nome" value={nome} onChangeText={setNome} placeholder="Nome do pagador" placeholderTextColor={colors.muted} style={cs.input} /> : null}
      <TextInput testID="gest-cob-doc" value={doc} onChangeText={setDoc} keyboardType="number-pad" placeholder={l.client_id ? "CPF/CNPJ (se não estiver no cadastro)" : "CPF/CNPJ do pagador"} placeholderTextColor={colors.muted} style={cs.input} />
      {err ? <Text style={cs.err} testID="gest-cob-erro">{err}</Text> : null}
      <View style={cs.row}>
        <Pressable testID="gest-cob-gerar" disabled={busy} onPress={cobrar} style={[cs.chip, cs.chipOn]}><Text style={[cs.chipT, cs.chipTOn]}>{busy ? "Gerando…" : "Gerar cobrança"}</Text></Pressable>
        <Pressable testID="gest-cob-cancelar" onPress={() => setAberto(false)} style={cs.chip}><Text style={cs.chipT}>Cancelar</Text></Pressable>
      </View>
    </View>
  );
}
