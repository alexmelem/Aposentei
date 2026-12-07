import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { s } from "@/app/folha/index";

const TIPOS: [string, string][] = [["incapacidade", "Auxílio-doença (B31)"], ["acidente", "Acidente do trabalho (B91)"], ["maternidade", "Salário-maternidade"], ["outro", "Outro benefício"]];
const iso = (v: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(v) ? v.split("/").reverse().join("-") : v);
const dmy = (v?: string) => (v ? v.split("-").reverse().join("/") : "");
const ERR: Record<string, string> = { fim_antes_do_inicio: "O retorno é antes do início.", data_antes_admissao: "O início é antes da admissão.", afastamento_sobreposto: "Já existe um afastamento nesse período.", data_invalida: "Data inexistente." };

/** Contrato suspenso por benefício do INSS: registrar o afastamento, a alta e desfazer um lançamento errado. */
export function Afastamentos({ eid, f, onChange }: { eid: string; f: any; onChange: () => void }) {
  const [p, setP] = useState({ tipo: "incapacidade", inicio: "", fim: "", beneficio: "" });
  const [ret, setRet] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const [apagar, setApagar] = useState<string | null>(null);
  const base = `/folha/empresas/${eid}/funcionarios/${f.func_id}/afastamentos`;
  const go = async (fn: () => Promise<any>) => { setErr(null); try { await fn(); onChange(); } catch (e: any) { setErr(ERR[String(e?.message)] || "Confira as datas (dd/mm/aaaa)."); } };
  const lista = f.afastamentos || [];
  return (
    <View style={{ gap: spacing.sm }} testID={`fafast-${f.func_id}`}>
      {lista.map((a: any) => (
        <View key={a.afast_id} style={s.card} testID={`fafast-item-${a.afast_id}`}>
          <Text style={s.t}>{TIPOS.find(([k]) => k === a.tipo)?.[1]}{a.beneficio ? ` · NB ${a.beneficio}` : ""}</Text>
          <Text style={s.small}>Desde {dmy(a.inicio)}{a.fim ? ` até ${dmy(a.fim)}` : " · sem data de retorno"}{a.tipo === "incapacidade" || a.tipo === "acidente" ? " · a empresa paga os 15 primeiros dias" : a.tipo === "maternidade" ? " · a empresa paga e deduz na DCTFWeb" : ""}</Text>
          <View style={s.row}>
            <View style={{ minWidth: 150, flexGrow: 1 }}><TextInput testID={`fafast-ret-${a.afast_id}`} value={ret[a.afast_id] || ""} onChangeText={(x) => setRet({ ...ret, [a.afast_id]: x })} placeholder="Último dia afastado (dd/mm/aaaa)" placeholderTextColor={colors.muted} style={s.input} /></View>
            <Pressable testID={`fafast-alta-${a.afast_id}`} onPress={() => go(async () => { await api(`${base}/${a.afast_id}?fim=${iso(ret[a.afast_id] || "")}`, { method: "PUT" }); setRet({ ...ret, [a.afast_id]: "" }); })} style={s.chip}><Text style={s.chipT}>Registrar retorno</Text></Pressable>
            <Pressable testID={`fafast-del-${a.afast_id}`} onPress={() => (apagar === a.afast_id ? go(async () => { await api(`${base}/${a.afast_id}`, { method: "DELETE" }); setApagar(null); }) : setApagar(a.afast_id))} style={s.chip}><Text style={s.chipT}>{apagar === a.afast_id ? "Toque de novo para desfazer" : "Desfazer"}</Text></Pressable>
          </View>
        </View>
      ))}
      <View style={s.row}>
        {TIPOS.map(([k, t]) => (
          <Pressable key={k} testID={`fafast-tipo-${k}`} onPress={() => setP({ ...p, tipo: k })} style={[s.chip, p.tipo === k && s.chipOn]} accessibilityRole="radio" accessibilityState={{ checked: p.tipo === k }}>
            <Text style={[s.chipT, p.tipo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <View style={s.row}>
        {([["inicio", "Início do afastamento (dd/mm/aaaa)"], ["fim", "Retorno previsto (opcional)"], ["beneficio", "Número do benefício (opcional)"]] as const).map(([k, t]) => (
          <View key={k} style={{ minWidth: 160, flexGrow: 1 }}><Text style={s.small}>{t}</Text><TextInput testID={`fafast-${k}`} value={p[k]} onChangeText={(x) => setP({ ...p, [k]: x })} style={s.input} /></View>
        ))}
      </View>
      <Pressable testID="fafast-salvar" onPress={() => go(async () => { await api(base, { method: "POST", body: JSON.stringify({ tipo: p.tipo, inicio: iso(p.inicio), fim: p.fim ? iso(p.fim) : null, beneficio: p.beneficio || null }) }); setP({ ...p, inicio: "", fim: "", beneficio: "" }); })} style={[s.cta, { alignSelf: "flex-start" }]}>
        <Text style={s.ctaT}>Registrar afastamento</Text>
      </Pressable>
      <Text style={s.small}>Na folha, o salário sai só pelos dias pagos pela empresa. No acidente do trabalho o FGTS continua sendo depositado.</Text>
      {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
    </View>
  );
}
