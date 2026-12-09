import { useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Precos = { planos: Record<string, number>; descontos: Record<string, number>; usuario_extra: number; extras: Record<string, { nome: string; valor: number }>; pacotes_ia: Record<string, number> };
const CREDITOS: Record<string, number> = { "Básico": 5, "Intermediário": 10, "Pró": 20 };
const brl = (n: number) => (isFinite(n) ? n : 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
// aceita 49,90 · 49.90 · 1.439,04 · vazio vira inválido
const num = (v: string) => {
  const t = String(v ?? "").trim();
  if (!t) return NaN;
  return Number(t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t);
};
const txt = (n: number) => String(n.toFixed(2)).replace(".", ",");

/** Página de valores: só assinaturas (mensal, semestral e anual) e os extras, todos editáveis. */
export function PrecosAssinatura() {
  const [p, setP] = useState<Precos | null>(null);
  const [f, setF] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);

  const preencher = (x: Precos) => {
    setP(x);
    const o: Record<string, string> = { usuario_extra: txt(x.usuario_extra) };
    Object.entries(x.planos).forEach(([k, v]) => (o[`plano:${k}`] = txt(v)));
    Object.entries(x.extras).forEach(([k, v]) => (o[`extra:${k}`] = txt(v.valor)));
    Object.entries(x.pacotes_ia).forEach(([k, v]) => (o[`ia:${k}`] = txt(v)));
    setF(o);
  };
  useEffect(() => { api<Precos>("/admin/precos").then(preencher).catch(() => setMsg({ ok: false, t: "Não foi possível carregar os valores." })); }, []);

  const salvar = async () => {
    if (!p) return;
    const pega = (pre: string) => Object.fromEntries(Object.keys(f).filter((k) => k.startsWith(pre)).map((k) => [k.slice(pre.length), num(f[k])]));
    const body = { planos: pega("plano:"), extras: pega("extra:"), pacotes_ia: pega("ia:"), usuario_extra: num(f.usuario_extra) };
    const positivos = [...Object.values(body.planos), ...Object.values(body.pacotes_ia)];
    const podeZero = [...Object.values(body.extras), body.usuario_extra];
    if (positivos.some((n) => !isFinite(n) || n <= 0) || podeZero.some((n) => !isFinite(n) || n < 0) || [...positivos, ...podeZero].some((n) => n > 100000)) {
      setMsg({ ok: false, t: "Confira os valores: preencha todos os campos com números, como 49,90. Planos e pacotes não podem ser zero." }); return;
    }
    setBusy(true); setMsg(null);
    try { preencher(await api<Precos>("/admin/precos", { method: "PUT", body: JSON.stringify(body) })); setMsg({ ok: true, t: "Valores salvos. Novos pedidos já usam esses preços." }); }
    catch { setMsg({ ok: false, t: "Erro ao salvar os valores." }); } finally { setBusy(false); }
  };

  if (!p) return <View style={s.card}><Text style={s.h}>Valores da assinatura</Text>{msg ? <Text style={s.err}>{msg.t}</Text> : <Text style={s.muted}>Carregando…</Text>}</View>;
  const campo = (k: string, label: string, sub?: string) => (
    <View style={s.row} key={k}>
      <View style={{ flex: 1 }}><Text style={s.label}>{label}</Text>{sub ? <Text style={s.muted}>{sub}</Text> : null}</View>
      <View style={s.inpBox}><Text style={s.rs}>R$</Text><TextInput testID={`preco-${k.replace(/[:\s]/g, "-")}`} value={f[k] ?? ""} onChangeText={(v) => setF({ ...f, [k]: v.replace(/[^\d.,]/g, "") })} keyboardType="decimal-pad" style={s.inp} /></View>
    </View>
  );
  const sem = p.descontos.semestral, an = p.descontos.anual;
  return (
    <View style={s.card} testID="cfg-precos">
      <Text style={s.h}>Valores da assinatura</Text>
      <Text style={s.muted}>Só existem assinaturas, iguais para todos os perfis. Serviços sem IA ficam liberados; cada serviço com IA gasta 1 crédito.</Text>
      <Text style={s.sec}>Planos (valor mensal)</Text>
      {Object.keys(p.planos).map((n) => {
        const m = num(f[`plano:${n}`] || "0");
        return (
          <View key={n} style={{ gap: 2 }}>
            {campo(`plano:${n}`, n, `${CREDITOS[n] ?? ""} créditos de IA por mês, sem acumular`)}
            <Text style={s.calc} testID={`preco-calc-${n}`}>Semestral (−{sem}%): {brl(m * 6 * (100 - sem) / 100)} · Anual (−{an}%): {brl(m * 12 * (100 - an) / 100)}</Text>
          </View>
        );
      })}
      <Text style={s.sec}>Extras</Text>
      {campo("usuario_extra", "Usuários extras", "por usuário, por mês (perfis profissionais)")}
      {Object.entries(p.extras).map(([k, v]) => campo(`extra:${k}`, v.nome, k === "marca_propria" || k === "peca" ? "por mês · já incluído no Pró" : "por mês"))}
      <Text style={s.sec}>Pacotes de créditos de IA</Text>
      {Object.keys(p.pacotes_ia).map((n) => campo(`ia:${n}`, `Pacote de ${n} créditos`, "vale no mês da compra"))}
      <PrimaryButton testID="preco-salvar" title="Salvar valores" onPress={salvar} loading={busy} />
      {msg ? <Text style={msg.ok ? s.ok : s.err} testID="preco-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sec: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, marginTop: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  calc: { fontSize: fontSize.sm, color: colors.onBrandTertiary },
  inpBox: { flexDirection: "row", alignItems: "center", width: 140, minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, backgroundColor: colors.surface },
  rs: { fontSize: fontSize.base, color: colors.muted, marginRight: 4 },
  inp: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, minHeight: 48 },
  ok: { color: colors.success, fontWeight: "700", textAlign: "center" },
  err: { color: colors.error, fontWeight: "700", textAlign: "center" },
});
