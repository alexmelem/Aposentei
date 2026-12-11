import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { FichaDocumentos } from "@/src/components/office/FichaDocumentos";
import { Folha, Opcoes } from "./Folha";
import { cs, type Termos } from "./estilo";


const VAZIO = { name: "", cpf: "", whatsapp: "", email: "", area: "", processo: "", honorarios: "", status: "", responsavel: "" };

/** Cadastro de cliente e caso em 3 passos (modelo enviado): dados pessoais, caso e documentos. */
export function CrmNovoCliente({ visivel, etapa, equipe, veTudo, eu, areas, termos: T, onFechar, onCriado }: {
  visivel: boolean; etapa: string; equipe: any[]; veTudo: boolean; eu: string; areas: string[]; termos: Termos; onFechar: () => void; onCriado: () => void;
}) {
  const [passo, setPasso] = useState(0);
  const PASSOS = ["Dados pessoais", T.caso, "Documentos"];
  const [f, setF] = useState({ ...VAZIO });
  const [comHon, setComHon] = useState(false);
  const [cid, setCid] = useState<string | null>(null);
  const [ficha, setFicha] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const set = (k: keyof typeof VAZIO) => (v: string) => setF({ ...f, [k]: v });
  const fechar = () => { setPasso(0); setF({ ...VAZIO }); setComHon(false); setCid(null); setFicha(null); setErr(null); onFechar(); };
  const carregarFicha = (id: string) => api<any>(`/office/clients/${id}/ficha`).then(setFicha).catch(() => setFicha({ checklist: null }));

  const salvar = async () => {
    setBusy(true); setErr(null);
    try {
      const r = await api<any>("/office/crm/clientes", { method: "POST", body: JSON.stringify({
        ...f, area: f.area || areas[0] || "", etapa, honorarios: comHon && f.honorarios ? Number(f.honorarios.replace(/\./g, "").replace(",", ".")) || null : null, responsavel: f.responsavel || null,
      }) });
      setCid(r.client_id); setPasso(2); carregarFicha(r.client_id); onCriado();
    } catch (e) { setErr(msgErro(e, "Não foi possível salvar. Confira os dados.")); } finally { setBusy(false); }
  };

  return (
    <Folha visivel={visivel} titulo={`Novo ${T.pessoa.toLowerCase()}`} sub={`Cadastro em 3 passos`} onFechar={fechar} testID="crm-novo">
      <View style={[cs.row, { justifyContent: "space-between", marginBottom: spacing.xs }]}>
        {PASSOS.map((p, i) => (
          <View key={p} style={{ flex: 1, alignItems: "center", gap: 4 }}>
            <View style={[cs.icone, { width: 32, height: 32, borderWidth: 2, borderColor: i <= passo ? colors.accent : colors.border, backgroundColor: i < passo ? colors.accent : colors.surface }]}>
              {i < passo ? <MaterialCommunityIcons name="check" size={18} color={colors.onAccent} /> : <Text style={cs.countT}>{i + 1}</Text>}
            </View>
            <Text style={[cs.p, { textAlign: "center", color: i === passo ? colors.warning : colors.muted, fontWeight: i === passo ? "800" : "500" }]}>{p}</Text>
          </View>
        ))}
      </View>
      <View style={cs.card}>
        {passo === 0 ? <>
          <Text style={cs.label}>Nome completo</Text>
          <TextInput testID="crm-novo-nome" style={cs.input} value={f.name} onChangeText={set("name")} placeholder="Nome completo" placeholderTextColor={colors.muted} />
          <Text style={cs.label}>CPF</Text>
          <TextInput testID="crm-novo-cpf" style={cs.input} value={f.cpf} onChangeText={set("cpf")} keyboardType="number-pad" placeholder="000.000.000-00" placeholderTextColor={colors.muted} />
          <Text style={cs.label}>WhatsApp</Text>
          <TextInput testID="crm-novo-whatsapp" style={cs.input} value={f.whatsapp} onChangeText={set("whatsapp")} keyboardType="phone-pad" placeholder="(11) 98765-4321" placeholderTextColor={colors.muted} />
          <Text style={cs.label}>E-mail (opcional)</Text>
          <TextInput testID="crm-novo-email" style={cs.input} value={f.email} onChangeText={set("email")} autoCapitalize="none" keyboardType="email-address" placeholder="nome@email.com" placeholderTextColor={colors.muted} />
        </> : passo === 1 ? <>
          <Text style={cs.label}>Área</Text>
          <Opcoes itens={areas.map((a) => [a, a])} valor={f.area || areas[0] || ""} onMudar={set("area")} prefixo="crm-novo-area" />
          <Text style={cs.p}>Escolha a área que melhor descreve o atendimento.</Text>
          <Text style={cs.label}>{T.processo} (opcional)</Text>
          <TextInput testID="crm-novo-processo" style={cs.input} value={f.processo} onChangeText={set("processo")} placeholder={T.processo_ex} placeholderTextColor={colors.muted} />
          <Text style={cs.label}>Situação (opcional)</Text>
          <TextInput testID="crm-novo-status" style={cs.input} value={f.status} onChangeText={set("status")} placeholder={T.status_ex} placeholderTextColor={colors.muted} />
          {veTudo && equipe.length > 1 ? <>
            <Text style={cs.label}>Responsável</Text>
            <Opcoes itens={equipe.map((e) => [e.user_id, e.nome])} valor={f.responsavel || eu} onMudar={set("responsavel")} prefixo="crm-novo-resp" />
          </> : null}
          <Pressable testID="crm-novo-hon" onPress={() => setComHon(!comHon)} style={[cs.row, { minHeight: 44 }]} accessibilityRole="checkbox" accessibilityState={{ checked: comHon }}>
            <MaterialCommunityIcons name={comHon ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={colors.brandPrimary} />
            <Text style={cs.t}>Informar {T.valor.toLowerCase()} agora?</Text>
          </Pressable>
          {comHon ? <TextInput testID="crm-novo-honorarios" style={cs.input} value={f.honorarios} onChangeText={set("honorarios")} keyboardType="decimal-pad" placeholder="Valor em R$ (ex.: 4.500,00)" placeholderTextColor={colors.muted} /> : null}
        </> : (
          cid ? <>
            <Text style={cs.t}>{T.pessoa} salvo. Envie agora os documentos por foto ou arquivo, ou deixe para depois na ficha.</Text>
            {ficha ? <FichaDocumentos cid={cid} checklist={ficha.checklist} onMudou={() => carregarFicha(cid)} /> : null}
          </> : null
        )}
        {err ? <Text style={cs.err}>{err}</Text> : null}
      </View>
      {passo === 0 ? <PrimaryButton testID="crm-novo-avancar" title="Avançar" disabled={f.name.trim().length < 2} onPress={() => setPasso(1)} /> : null}
      {passo === 1 ? <View style={cs.row}>
        <View style={{ flex: 1 }}><PrimaryButton testID="crm-novo-voltar" title="Voltar" variant="outline" onPress={() => setPasso(0)} /></View>
        <View style={{ flex: 2 }}><PrimaryButton testID="crm-novo-salvar" title="Salvar e avançar" loading={busy} onPress={salvar} /></View>
      </View> : null}
      {passo === 2 ? <PrimaryButton testID="crm-novo-concluir" title="Concluir" onPress={fechar} /> : null}
    </Folha>
  );
}
