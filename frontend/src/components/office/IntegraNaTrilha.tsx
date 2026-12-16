import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Op = { servico: string; nome: string; tipo: string };
type Info = { operacoes: Op[]; pronto: boolean; falta?: string | null; documento?: string; procuracao?: string };

const msg = (e: any) => {
  try { const d = JSON.parse(String(e?.message)); return String(d?.texto || e?.message); } catch { return String(e?.message || "Não foi possível consultar agora."); }
};

/** Consulta na Receita pelo Integra Contador, usando a procuração eletrônica do e-CAC do cliente deste caso. Emitir pede confirmação. */
export function IntegraNaTrilha({ casoId, codigo }: { casoId: string; codigo: string }) {
  const [info, setInfo] = useState<Info | null>(null);
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState("");
  const [conf, setConf] = useState<Op | null>(null);
  const [res, setRes] = useState<{ nome: string; status: number; texto: string } | null>(null);
  useEffect(() => {
    api<Info>(`/casos/${encodeURIComponent(casoId)}/servicos/${encodeURIComponent(codigo)}/integra`).then(setInfo).catch((e) => { setInfo(null); setErro(msg(e)); });
  }, [casoId, codigo]);
  if (!info && !erro) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!info?.operacoes?.length) return erro ? <Text style={s.falta} testID="ic-trilha-erro">{erro}</Text> : null;
  const chamar = async (op: Op, confirmar = false) => {
    if ((op.tipo === "Emitir" || op.tipo === "Declarar") && !confirmar) { setConf(op); return; }
    setConf(null); setBusy(op.servico); setErro(""); setRes(null);
    try {
      const r = await api<any>(`/casos/${encodeURIComponent(casoId)}/servicos/${encodeURIComponent(codigo)}/integra`, { method: "POST", body: JSON.stringify({ servico: op.servico, dados: {}, confirmar }) });
      const txt = (r?.mensagens || []).map((m: any) => m?.texto || m).filter(Boolean).slice(0, 3).join(" · ") || (r?.status_http === 200 ? "Consulta feita. Documentos emitidos vão para a pasta do cliente." : "A Receita não confirmou a consulta.");
      setRes({ nome: op.nome, status: r?.status_http || 0, texto: txt });
    } catch (e) { setErro(msg(e)); } finally { setBusy(""); }
  };
  return (
    <View style={s.box} testID="ic-trilha">
      <Text style={s.t}>Consultar na Receita (procuração e-CAC)</Text>
      {info.documento ? <Text style={s.p}>Contribuinte {info.documento} · procuração {info.procuracao || "não informada"}</Text> : null}
      {info.falta ? <Text style={s.falta} testID="ic-trilha-falta">{info.falta}</Text> : null}
      {info.operacoes.map((op) => (
        <Pressable key={op.servico} disabled={!info.pronto || !!busy} onPress={() => chamar(op)} testID={`ic-trilha-${op.servico}`} accessibilityRole="button"
          style={[s.btn, (!info.pronto || !!busy) && { opacity: 0.5 }]}>
          {busy === op.servico ? <ActivityIndicator color={colors.brandPrimary} /> : null}
          <Text style={s.btnT}>{op.nome}</Text>
        </Pressable>
      ))}
      {conf ? (
        <View style={s.conf} testID="ic-trilha-conf">
          <Text style={s.p}>Confirmar a emissão de “{conf.nome}” na Receita para este cliente? Correções depois dependem de retificação ou cancelamento no órgão.</Text>
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <Pressable onPress={() => setConf(null)} style={[s.btn, { flex: 1 }]} testID="ic-trilha-cancelar" accessibilityRole="button"><Text style={s.btnT}>Cancelar</Text></Pressable>
            <Pressable onPress={() => chamar(conf, true)} style={[s.btn, s.btnOn, { flex: 1 }]} testID="ic-trilha-confirmar" accessibilityRole="button"><Text style={[s.btnT, { color: colors.onBrandPrimary }]}>Confirmar</Text></Pressable>
          </View>
        </View>
      ) : null}
      {erro ? <Text style={s.falta} testID="ic-trilha-erro">{erro}</Text> : null}
      {res ? <Text style={s.p} testID="ic-trilha-res">{res.nome}: {res.texto}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  falta: { fontSize: fontSize.sm, color: colors.warning, fontWeight: "700" },
  btn: { minHeight: 44, flexDirection: "row", gap: spacing.xs, alignItems: "center", justifyContent: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, paddingHorizontal: spacing.sm },
  btnOn: { backgroundColor: colors.brandPrimary },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textAlign: "center", flexShrink: 1 },
  conf: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
});
