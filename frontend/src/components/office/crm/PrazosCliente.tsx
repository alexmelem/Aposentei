import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { cs } from "./estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";

const CAMPOS: [string, string][] = [["icms", "ICMS (estado)"], ["iss", "ISS (município)"], ["cbs", "CBS"], ["ibs", "IBS"]];

/** Prazos próprios do cliente: estado, município e o dia de vencimento de cada tributo; valem para todos os meses. */
export function PrazosCliente({ c, salvar }: { c: any; salvar: (campo: string, v: any) => Promise<void> }) {
  const [uf, setUf] = useState(c.uf || "");
  const [mun, setMun] = useState(c.municipio || "");
  const [dias, setDias] = useState<Record<string, string>>(Object.fromEntries(CAMPOS.map(([k]) => [k, c.prazos?.[k] ? String(c.prazos[k]) : ""])));
  const [ok, setOk] = useState(false);
  const gravar = async () => {
    const prazos = Object.fromEntries(Object.entries(dias).filter(([, v]) => v).map(([k, v]) => [k, Math.min(31, Math.max(1, Number(v)))]));
    if (uf !== (c.uf || "")) await salvar("uf", uf);
    if (mun !== (c.municipio || "")) await salvar("municipio", mun);
    await salvar("prazos", prazos);
    setOk(true);
  };
  return (
    <View style={{ gap: spacing.sm }} testID="crm-prazos">
      <Text style={cs.label}>Estado, município e prazos próprios</Text>
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        <TextInput testID="crm-prazos-uf" value={uf} onChangeText={(t) => { setUf(t.toUpperCase().replace(/[^A-Z]/g, "").slice(0, 2)); setOk(false); }} placeholder="UF" placeholderTextColor={colors.muted} style={[cs.input, { width: 80 }]} autoCapitalize="characters" />
        <TextInput testID="crm-prazos-municipio" value={mun} onChangeText={(t) => { setMun(t); setOk(false); }} maxLength={80} placeholder="Município" placeholderTextColor={colors.muted} style={[cs.input, { flex: 1, minWidth: 160 }]} />
      </View>
      <Text style={cs.p}>Dia de vencimento (deixe vazio para usar o padrão: ICMS 20, ISS 10, CBS e IBS 25).</Text>
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        {CAMPOS.map(([k, r]) => (
          <View key={k} style={{ gap: 4 }}>
            <Text style={cs.p}>{r}</Text>
            <TextInput testID={`crm-prazos-${k}`} value={dias[k]} onChangeText={(t) => { setDias((d) => ({ ...d, [k]: t.replace(/\D/g, "").slice(0, 2) })); setOk(false); }} keyboardType="number-pad" placeholder="dia" placeholderTextColor={colors.muted} style={[cs.input, { width: 90 }]} />
          </View>
        ))}
      </View>
      <BotaoAcao testID="crm-prazos-salvar" onPress={gravar} icon="content-save-outline" title="Salvar prazos" />
      {ok ? <Text style={[cs.p, { color: colors.success }]} testID="crm-prazos-ok">Prazos salvos: as obrigações em aberto e os próximos meses já usam esses dias.</Text> : null}
    </View>
  );
}
