import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { Dica } from "@/src/components/ui/Dica";
import { IcVinculados } from "./IcVinculados";
import { CertificadoIc } from "./CertificadoIc";
import { IcPendencias } from "./IcPendencias";

/** Contabilidade: requisitos do Integra Contador (Serpro) e clientes vinculados por procuração. */
export function IntegraContadorCard({ owner }: { owner: boolean }) {
  const [d, setD] = useState<any>(null);
  const [cnpj, setCnpj] = useState("");
  const [conf, setConf] = useState<Record<string, boolean>>({});
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [verLista, setVerLista] = useState(false);
  const aplicar = (x: any) => { setD(x); setCnpj(x.cnpj_autor || ""); setConf(Object.fromEntries(x.requisitos.filter((r: any) => !r.automatico).map((r: any) => [r.id, r.ok]))); };
  useEffect(() => { api<any>("/office/integra-contador").then(aplicar).catch(() => setD(false)); }, []);
  const salvar = async () => {
    setBusy(true); setMsg("");
    try { aplicar(await api<any>("/office/integra-contador", { method: "PUT", body: JSON.stringify({ cnpj_autor: cnpj, confirmacoes: conf }) })); setMsg("Salvo."); }
    catch (e: any) { setMsg(msgErro(e, "Não foi possível salvar agora.")); } finally { setBusy(false); }
  };
  if (d === false) return <Text style={s.small} testID="ic-erro">Não foi possível abrir o Integra Contador agora. Tente de novo em instantes.</Text>;
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={s.card} testID="ic-card">
      <Text style={s.h}>Integra Contador (Serpro)</Text>
      <Dica termos={["DAS", "PGDAS-D", "DCTFWeb", "DARF", "Crédito"]} testID="ic-gl" />
      <Text style={[s.small, { color: d.ativo ? colors.success : colors.warning, fontWeight: "700" }]} testID="ic-status">{d.ativo ? (d.pronto ? "Ativo" : "Ativo, faltam requisitos") : "Preparado, ainda não ativo"}</Text>
      <Text style={s.small}>{d.aviso}</Text>
      <View style={s.consumo} testID="ic-servicos-lista">
        <Pressable testID="ic-servicos-ver" onPress={() => setVerLista(!verLista)} accessibilityRole="button" accessibilityState={{ expanded: verLista }} style={{ minHeight: 44, justifyContent: "center" }}>
          <Text style={[s.b, { color: colors.brandPrimary }]}>{verLista ? "Ocultar" : "Ver"} o que dá para fazer aqui ({d.servicos.length} serviços)</Text>
        </Pressable>
        {verLista && Object.entries(d.servicos.reduce((g: Record<string, any[]>, x: any) => { (g[x.grupo] = g[x.grupo] || []).push(x); return g; }, {})).map(([grupo, xs]: any) => (
          <View key={grupo} style={{ gap: 2 }}>
            <Text style={[s.b, { fontSize: 14 }]}>{grupo}</Text>
            {xs.map((x: any) => <Text key={x.id} style={s.small}>• {String(x.nome).replace(/^[A-Z]+:\s*/, "")} ({x.tipo.toLowerCase()})</Text>)}
          </View>
        ))}
        <Text style={s.small}>Para usar: cliente com procuração ativa no e-CAC, certificado do escritório e requisitos abaixo.</Text>
      </View>
      {d.requisitos.map((r: any) => (
        <View key={r.id} style={s.req} testID={`ic-req-${r.id}`}>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={s.b}>{r.ok ? "✓ " : "○ "}{r.titulo}</Text>
            <Text style={s.small}>{r.texto}{r.automatico ? " (conferido pela equipe no servidor)" : ""}</Text>
          </View>
          {!r.automatico && owner ? <Switch testID={`ic-conf-${r.id}`} value={!!conf[r.id]} onValueChange={(v) => setConf((c) => ({ ...c, [r.id]: v }))} trackColor={{ true: colors.brandPrimary }} /> : null}
        </View>
      ))}
      {owner ? (<>
        <Text style={s.b}>CNPJ do escritório (procurador)</Text>
        <TextInput testID="ic-cnpj" value={cnpj} onChangeText={setCnpj} keyboardType="number-pad" placeholder="00.000.000/0000-00" placeholderTextColor={colors.muted} style={s.input} />
        <Pressable testID="ic-salvar" onPress={salvar} disabled={busy} style={s.btn} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Salvar</Text>}
        </Pressable>
        {msg ? <Text style={s.small} testID="ic-msg">{msg}</Text> : null}
      </>) : null}
      {d.ativo ? <IcPendencias versao={d.consumo_mes.requisicoes} /> : null}
      {owner ? <CertificadoIc cert={d.certificado} onSalvo={aplicar} /> : null}
      <View style={s.consumo} testID="ic-consumo">
        <Text style={s.b}>Usos do mês: {d.consumo_mes.requisicoes}</Text>
        <Text style={s.small}>1 crédito libera 20 consultas, 15 guias ou 12 declarações. Apoio e monitoramento não gastam crédito.</Text>
      </View>
      <IcVinculados ativo={!!d.pronto} servicos={d.servicos} onConsumo={() => api<any>("/office/integra-contador").then(aplicar).catch(() => {})} />
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: 15, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  consumo: { gap: 2, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  req: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.background },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
