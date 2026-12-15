import { useCallback, useState } from "react";
import { ActivityIndicator, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { cs } from "./crm/estilo";
import { BotaoAcao } from "@/src/components/BotaoAcao";

/** Franquia fiscal do mês: notas e declarações usadas e o que resta. Acabou: só o dono autoriza o excedente do mês. */
export function FiscalResumo() {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => api<any>("/office/fiscal").then(setD).catch((e) => setD({ itens: null, erro: msgErro(e) })), []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const autorizar = async (unidade: string, autorizar: boolean) => {
    setBusy(unidade); setErr(null);
    try { await api("/office/fiscal/excedente", { method: "POST", body: JSON.stringify({ unidade, autorizar }) }); await load(); }
    catch (e) { setErr(msgErro(e)); } finally { setBusy(null); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="fiscal-resumo">
      <Text style={cs.nome}>Créditos fiscais do mês</Text>
      {d.erro ? <Text style={cs.err}>{d.erro}</Text> : !d.itens ? <Text style={cs.p}>Os créditos de nota e de declaração vêm com a assinatura. Assine um plano em Ajustes para emitir.</Text> : null}
      {d.isento ? <Text style={cs.p}>Este espaço está isento: nada é cobrado.</Text> : null}
      {d.itens ? Object.entries(d.itens).map(([k, x]: [string, any]) => {
        const libera = k === "notas" ? "emissões de NFS-e" : "consultas ou transmissões no Integra Contador";
        return (
        <View key={k} style={{ gap: spacing.xs }} testID={`fiscal-${k}`}>
          <Text style={cs.label}>{k === "notas" ? "Créditos de nota" : "Créditos de declaração"}</Text>
          <Text style={cs.p}>{x.franquia} crédito{x.franquia === 1 ? "" : "s"} no mês · liberam {x.franquia} {libera}</Text>
          <Text style={cs.p} testID={`fiscal-${k}-restam`}>Restam {x.restam} crédito{x.restam === 1 ? "" : "s"} · {x.restam} {libera}</Text>
          {x.restam === 0 && !d.isento ? (x.autorizado
            ? <Text style={[cs.p, { color: colors.success }]}>Créditos extras liberados neste mês: cada uso a mais gasta 1 crédito do pacote comprado.</Text>
            : <Text style={[cs.p, { color: colors.error }]}>Os créditos do mês acabaram. O próximo uso só sai com os créditos extras liberados.</Text>) : null}
          {x.restam === 0 && !d.isento && d.pode_autorizar ? (
            <BotaoAcao testID={`fiscal-autorizar-${k}`} title={x.autorizado ? "Parar os créditos extras" : "Liberar créditos extras no mês"} icon={x.autorizado ? "close-circle" : "check-circle"}
              perigo={!!x.autorizado} loading={busy === k} disabled={!!busy} onPress={() => autorizar(k, !x.autorizado)} />
          ) : null}
        </View>
        );
      }) : null}
      {d.itens ? <Text style={cs.p} testID="fiscal-pacote">Créditos de pacote: {d.pacote || 0}. Os créditos extras (nota ou declaração além do mês) saem do pacote comprado, que vale por 12 meses.</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
    </View>
  );
}
