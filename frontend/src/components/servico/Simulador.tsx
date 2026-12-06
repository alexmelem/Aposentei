import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (c: number) => (c / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const dt = (iso: string) => { const [a, m] = iso.split("-"); return `${MESES[+m - 1]}/${a}`; };  // mês e ano: a projeção é mensal
const num = (v: string) => v.replace(/\D/g, "").slice(0, 2);

/** Simulação de aposentadoria (EC 103/2019): quando cada regra é cumprida e o percentual da média. Serve ao consumidor e ao escritório. */
export function Simulador({ url, headers, caseId, ultima, testID }: { url: string; headers?: Record<string, string>; caseId?: string; ultima?: string; testID: string }) {
  const [f, setF] = useState({ sexo: "F", nascimento: "", tc_anos: "", tc_meses: "", tc_ec_anos: "", tc_ec_meses: "", media: "", continua: true });
  const [r, setR] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => {
    if (!ultima) return;
    api<any>(ultima).then((u) => {
      if (!u?.entrada) return;
      const e = u.entrada;
      setF({ sexo: e.sexo, nascimento: e.nascimento.split("-").reverse().join("/"), tc_anos: String(e.tc_anos), tc_meses: String(e.tc_meses || ""), tc_ec_anos: String(e.tc_ec_anos),
        tc_ec_meses: String(e.tc_ec_meses || ""), media: e.media_centavos ? String(e.media_centavos / 100) : "", continua: e.continua });
      setR(u.resultado);
    }).catch(() => {});
  }, [ultima]);
  const simular = async () => {
    setErr("");
    const [d, m, a] = f.nascimento.split("/");
    if (!(d && m && a?.length === 4)) { setErr("Digite a data de nascimento como dd/mm/aaaa."); return; }
    if (!f.tc_anos || !f.tc_ec_anos) { setErr("Informe o tempo de contribuição de hoje e o de 13/11/2019."); return; }
    setBusy(true);
    try {
      const media = parseFloat(f.media.replace(/\./g, "").replace(",", "."));
      setR(await api<any>(url, { method: "POST", headers, body: JSON.stringify({ sexo: f.sexo, nascimento: `${a}-${m.padStart(2, "0")}-${d.padStart(2, "0")}`, tc_anos: +f.tc_anos, tc_meses: +(f.tc_meses || 0),
        tc_ec_anos: +f.tc_ec_anos, tc_ec_meses: +(f.tc_ec_meses || 0), continua: f.continua, media_centavos: media > 0 ? Math.round(media * 100) : null, case_id: caseId || null }) }));
    } catch (e: any) { let t = String(e?.message || "Não foi possível simular agora."); try { t = JSON.parse(t).texto || t; } catch {} setErr(t === "saldo_insuficiente" ? "Créditos insuficientes." : t); }
    finally { setBusy(false); }
  };
  const In = (k: keyof typeof f, rot: string, ph: string, w = 1) => (
    <View style={{ flex: w, gap: 4 }}>
      <Text style={s.lbl}>{rot}</Text>
      <TextInput testID={`${testID}-${k}`} value={String(f[k])} placeholder={ph} placeholderTextColor={colors.muted} keyboardType="number-pad" style={s.input}
        onChangeText={(v) => setF({ ...f, [k]: k === "nascimento" ? v.replace(/[^\d/]/g, "").slice(0, 10) : k === "media" ? v.replace(/[^\d,.]/g, "") : num(v) })} />
    </View>
  );
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.t}>Simulação da aposentadoria</Text>
      <Text style={s.small}>Use o tempo de contribuição do seu CNIS. O app mostra quando você cumpre cada regra da Reforma da Previdência e quanto da média recebe em cada uma.</Text>
      <View style={s.row}>
        {(["F", "M"] as const).map((x) => (
          <Pressable key={x} testID={`${testID}-sexo-${x}`} onPress={() => setF({ ...f, sexo: x })} style={[s.chip, f.sexo === x && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: f.sexo === x }}>
            <Text style={[s.chipT, f.sexo === x && { color: colors.onBrandPrimary }]}>{x === "F" ? "Mulher" : "Homem"}</Text>
          </Pressable>
        ))}
      </View>
      {In("nascimento", "Data de nascimento", "dd/mm/aaaa")}
      <Text style={s.sec}>Tempo de contribuição hoje</Text>
      <View style={s.row}>{In("tc_anos", "Anos", "ex.: 28")}{In("tc_meses", "Meses", "ex.: 4")}</View>
      <Text style={s.sec}>Tempo em 13/11/2019 (dia da Reforma)</Text>
      <View style={s.row}>{In("tc_ec_anos", "Anos", "ex.: 21")}{In("tc_ec_meses", "Meses", "ex.: 0")}</View>
      {In("media", "Média dos seus salários (opcional, R$)", "ex.: 3.000,00")}
      <View style={s.row}>
        <Text style={[s.small, { flex: 1 }]}>Vou continuar contribuindo todo mês</Text>
        <Switch testID={`${testID}-continua`} value={f.continua} onValueChange={(v) => setF({ ...f, continua: v })} trackColor={{ true: colors.brandPrimary }} style={{ transform: [{ scale: 1.2 }] }} />
      </View>
      {err ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-erro`}>{err}</Text> : null}
      <Pressable testID={`${testID}-simular`} onPress={simular} disabled={busy} style={s.btn} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>{r ? "Simular de novo" : "Simular"}</Text>}
      </Pressable>
      {r ? (
        <View style={{ gap: spacing.sm }} testID={`${testID}-resultado`}>
          {r.primeira ? <Text style={s.destaque}>Primeira regra: {r.primeira.nome}, {r.primeira.ja_cumpre ? "você já cumpre hoje" : `em ${dt(r.primeira.cumpre_em)}`}.</Text>
            : <Text style={s.destaque}>Com esses dados, nenhuma regra é cumprida nos próximos 45 anos.</Text>}
          {r.regras.map((x: any) => (
            <View key={x.regra} style={[s.regra, x === r.regras[0] && x.cumpre_em && { borderColor: colors.success }]} testID={`${testID}-regra-${x.regra}`}>
              <Text style={s.rt}>{x.nome}</Text>
              <Text style={s.small}>{x.detalhe}</Text>
              {x.cumpre_em ? <Text style={s.rv}>{x.ja_cumpre ? "Já cumpre hoje" : `Cumpre em ${dt(x.cumpre_em)}`} · {x.idade} de idade · {x.contribuicao} de contribuição</Text>
                : <Text style={s.rv}>Não cumpre com esses dados.</Text>}
              {x.cumpre_em ? <Text style={s.small}>{x.percentual ? `Recebe ${x.percentual}% da média${x.valor_estimado_centavos ? `: cerca de ${brl(x.valor_estimado_centavos)} por mês` : ""}.` : "Valor com o fator previdenciário (pode ser menor que a média)."}</Text> : null}
              {x.obs ? <Text style={[s.small, { color: colors.warning }]}>{x.obs}</Text> : null}
            </View>
          ))}
          {r.avisos.map((a: string, i: number) => <Text key={i} style={s.small}>• {a}</Text>)}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  lbl: { fontSize: 14, fontWeight: "600", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  chip: { flex: 1, minHeight: 48, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  destaque: { fontSize: fontSize.base, fontWeight: "800", color: colors.success },
  regra: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  rt: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  rv: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
});
