import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

/** Pagamento automático da folha: no dia escolhido o líquido de cada funcionário vai por Pix pela Conta Digital (só o dono liga). */
export function FolhaPagAuto({ eid, empresa }: { eid: string; empresa?: any }) {
  const atual = empresa?.pagamento_auto || {};
  const [ativo, setAtivo] = useState(!!atual.ativo);
  const [dia, setDia] = useState(String(atual.dia || 5));
  const [conf, setConf] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const salvar = async (liga: boolean) => {
    setMsg(null);
    const n = Number(dia);
    if (liga && (!n || n < 1 || n > 28)) return setMsg({ ok: false, t: "Escolha um dia entre 1 e 28." });
    try { await api(`/folha/empresas/${eid}/pagamento-auto`, { method: "PUT", body: JSON.stringify({ ativo: liga, dia: n || 5, confirmo: conf }) }); setAtivo(liga); setMsg({ ok: true, t: liga ? `Ligado: todo dia ${n}, os salários da folha fechada saem por Pix.` : "Pagamento automático desligado." }); }
    catch (e) { setMsg({ ok: false, t: msgErro(e, "Não foi possível salvar agora.") }); }
  };
  return (
    <View style={s.card} testID="folha-pag-auto">
      <Text style={s.h}>Pagamento automático dos salários</Text>
      <Text style={s.p}>{ativo ? `Ligado: todo dia ${atual.dia || dia}, entre 10h e 17h, o líquido de cada funcionário da folha fechada do mês anterior vai por Pix pela Conta Digital, e o contracheque segue sozinho por e-mail e WhatsApp.` : "Com a folha fechada, o líquido de cada funcionário vai sozinho por Pix pela Conta Digital no dia escolhido. Cadastre a chave Pix de cada funcionário."}</Text>
      {!ativo ? (<>
        <Text style={s.lbl}>Dia do pagamento (1 a 28)</Text>
        <TextInput testID="folha-pag-dia" value={dia} onChangeText={setDia} keyboardType="number-pad" style={s.input} />
        <Pressable testID="folha-pag-confirmo" onPress={() => setConf(!conf)} style={s.lin} accessibilityRole="checkbox" accessibilityState={{ checked: conf }} aria-checked={conf}>
          <Text style={[s.box, conf && { backgroundColor: colors.brandPrimary, color: colors.onBrandPrimary }]}>{conf ? "✓" : ""}</Text>
          <Text style={[s.p, { flex: 1 }]}>Confirmo que os salários sairão sozinhos da Conta Digital, sem nova confirmação.</Text>
        </Pressable>
        <Pressable testID="folha-pag-ligar" disabled={!conf} onPress={() => salvar(true)} style={[s.bt, !conf && { opacity: 0.5 }]} accessibilityRole="button"><Text style={s.btT}>Ligar pagamento automático</Text></Pressable>
      </>) : <Pressable testID="folha-pag-desligar" onPress={() => salvar(false)} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Desligar</Text></Pressable>}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="folha-pag-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  box: { width: 26, height: 26, borderRadius: 6, borderWidth: 2, borderColor: colors.brandPrimary, textAlign: "center", fontWeight: "800", lineHeight: 22 },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { color: colors.error, fontWeight: "800" },
});
