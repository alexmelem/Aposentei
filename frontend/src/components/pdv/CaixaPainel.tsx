import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "@/src/components/office/crm/estilo";
import { parseNum } from "@/src/utils/numero";

const num = (t: string) => parseNum(t);

/** Turno do caixa: abrir com o troco, sangria/suprimento e fechar conferindo dinheiro, Pix e cartão. */
export function CaixaPainel({ caixa, onMudou }: { caixa: any; onMudou: (c: any) => void }) {
  const [valor, setValor] = useState("");
  const [motivo, setMotivo] = useState("");
  const [fechar, setFechar] = useState(false);
  const [aberto, setAberto] = useState(false); // controles do caixa recolhidos: a venda fica no topo
  const [cont, setCont] = useState({ dinheiro: "", pix: "", cartao: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const run = async (f: () => Promise<any>, ok?: string) => {
    setMsg(null);
    try { const r = await f(); onMudou(r.caixa); if (ok) setMsg({ ok: true, t: ok }); } catch (e) { setMsg({ ok: false, t: msgErro(e) }); }
  };
  if (!caixa) {
    return (
      <View style={s.card} testID="caixa-fechado">
        <Text style={s.h}>Abrir o caixa</Text>
        <Text style={s.p}>Informe o troco que está na gaveta para começar a vender.</Text>
        <TextInput testID="caixa-abertura" style={s.in} value={valor} onChangeText={setValor} placeholder="Troco inicial (R$)" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
        <Pressable testID="caixa-abrir" style={s.btnOn} onPress={() => run(() => api("/office/pdv/caixa/abrir", { method: "POST", body: JSON.stringify({ abertura: num(valor) }) }).then((r) => { setValor(""); return r; }))} accessibilityRole="button">
          <Text style={s.btnOnT}>Abrir caixa</Text>
        </Pressable>
        {msg ? <Text style={msg.ok ? s.ok : s.err} testID="caixa-msg">{msg.t}</Text> : null}
      </View>
    );
  }
  const e = caixa.esperado || {};
  const mov = (tipo: string) => run(() => api("/office/pdv/caixa/mov", { method: "POST", body: JSON.stringify({ tipo, valor: num(valor), motivo }) }).then((r) => { setValor(""); setMotivo(""); return r; }),
    tipo === "sangria" ? "Sangria registrada." : "Suprimento registrado.");
  return (
    <View style={s.card} testID="caixa-aberto">
      <Pressable testID="caixa-controles" onPress={() => setAberto(!aberto)} style={s.topo} accessibilityRole="button" accessibilityState={{ expanded: aberto }}
        accessibilityLabel={aberto ? "Recolher controles do caixa" : "Abrir controles do caixa: sangria, suprimento e fechamento"}>
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={s.h}>Caixa aberto desde {caixa.aberto_em}</Text>
          <Text style={s.p} testID="caixa-resumo">{caixa.vendas} venda(s) · {money(caixa.total_vendido)} · gaveta {money(caixa.dinheiro_gaveta)}</Text>
        </View>
        <Text style={s.btnT}>{aberto ? "Recolher ▴" : "Sangria, fechar ▾"}</Text>
      </Pressable>
      {aberto ? (<>
      <Text style={s.p}>Pix {money(e.pix)} · Crédito {money(e.credito)} · Débito {money(e.debito)} · Crediário {money(e.crediario)}</Text>
      <View style={s.row}>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={s.lb}>Valor (R$)</Text>
          <TextInput testID="caixa-mov-valor" style={s.in} value={valor} onChangeText={setValor} placeholder="0,00" keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
        </View>
        <View style={{ flex: 1.4, gap: 4 }}>
          <Text style={s.lb}>Motivo</Text>
          <TextInput testID="caixa-mov-motivo" style={s.in} value={motivo} onChangeText={setMotivo} placeholder="Ex.: depósito no banco" placeholderTextColor={colors.muted} />
        </View>
      </View>
      <View style={s.row}>
        <Pressable testID="caixa-sangria" disabled={!num(valor)} onPress={() => mov("sangria")} style={[s.btn, !num(valor) && { opacity: 0.5 }]}><Text style={s.btnT}>− Sangria</Text></Pressable>
        <Pressable testID="caixa-suprimento" disabled={!num(valor)} onPress={() => mov("suprimento")} style={[s.btn, !num(valor) && { opacity: 0.5 }]}><Text style={s.btnT}>+ Suprimento</Text></Pressable>
        <Pressable testID="caixa-fechar-abrir" onPress={() => setFechar(!fechar)} style={s.btn}><Text style={[s.btnT, { color: colors.error }]}>Fechar caixa</Text></Pressable>
      </View>
      {fechar ? (
        <View style={{ gap: spacing.sm }} testID="caixa-fechamento">
          <Text style={s.p}>Conte o que está na gaveta e confira o Pix e as maquininhas. O app mostra a diferença de cada um.</Text>
          {([["dinheiro", "Dinheiro contado"], ["pix", "Pix recebido (opcional)"], ["cartao", "Cartões na maquininha (opcional)"]] as const).map(([k, t]) => (
            <TextInput key={k} testID={`caixa-cont-${k}`} style={s.in} value={cont[k]} onChangeText={(v) => setCont({ ...cont, [k]: v })} placeholder={t} keyboardType="decimal-pad" placeholderTextColor={colors.muted} />
          ))}
          <Pressable testID="caixa-fechar" disabled={!cont.dinheiro} style={[s.btnOn, !cont.dinheiro && { opacity: 0.5 }]} accessibilityRole="button"
            onPress={() => run(() => api("/office/pdv/caixa/fechar", { method: "POST", body: JSON.stringify({ dinheiro: num(cont.dinheiro), pix: cont.pix ? num(cont.pix) : null, cartao: cont.cartao ? num(cont.cartao) : null }) })
              .then((r) => { const c = r.caixa.conferencia; setMsg({ ok: Object.values(c).every((v: any) => v.diferenca === 0), t: `Caixa fechado. ${Object.entries(c).map(([k, v]: any) => `${k}: ${v.diferenca === 0 ? "confere" : `${v.diferenca > 0 ? "sobra" : "falta"} ${money(Math.abs(v.diferenca))}`}`).join(" · ")}` }); setFechar(false); setCont({ dinheiro: "", pix: "", cartao: "" }); return { caixa: null }; }))}>
            <Text style={s.btnOnT}>Conferir e fechar</Text>
          </Pressable>
        </View>
      ) : null}
      </>) : null}
      {msg ? <Text style={msg.ok ? s.ok : s.err} testID="caixa-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.divider, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lb: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  in: { minHeight: 48, borderWidth: 1, borderColor: colors.divider, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  btn: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  btnOn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
});
