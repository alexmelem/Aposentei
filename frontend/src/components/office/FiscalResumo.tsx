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
      {d.usos && !d.isento ? (() => {
        const u = d.usos; const br = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: 2 }); const pc = d.pacote || 0; const acabou = u.restam <= 0; const aut = d.itens?.notas?.autorizado || d.itens?.declaracoes?.autorizado;
        return (
          <View style={{ gap: spacing.xs }} testID="fiscal-usos">
            <Text style={cs.label}>Créditos fiscais do mês</Text>
            <Text style={cs.p}>O plano traz {br(u.plano / u.por_credito)} créditos no mês{pc ? ` e você tem ${pc} ${pc === 1 ? "crédito" : "créditos"} de pacote` : ""}.</Text>
            <Text style={cs.p} testID="fiscal-usos-restam">Restam {br(u.restam / u.por_credito)} créditos: dá para fazer até {Math.floor(u.restam)} notas ou consultas, {Math.floor((u.restam * 100) / 133)} guias ou {Math.floor((u.restam * 100) / 167)} declarações.</Text>
            <Text style={cs.p}>1 crédito libera 20 notas ou consultas, 15 guias ou 12 declarações. Apoio e monitoramento não gastam crédito.</Text>
            {acabou ? (aut
              ? <Text style={[cs.p, { color: colors.success }]}>Créditos extras liberados neste mês: o que passar entra na próxima fatura.</Text>
              : <Text style={[cs.p, { color: colors.error }]}>Os créditos do mês acabaram. Compre um pacote de créditos ou libere créditos extras.</Text>) : null}
            {acabou && d.pode_autorizar ? (
              <BotaoAcao testID="fiscal-autorizar-notas" title={aut ? "Parar os créditos extras" : "Liberar créditos extras no mês"} icon={aut ? "close-circle" : "check-circle"}
                perigo={!!aut} loading={busy === "notas"} disabled={!!busy} onPress={() => autorizar("notas", !aut)} />
            ) : null}
          </View>
        );
      })() : null}
      {d.itens ? <Text style={cs.p} testID="fiscal-pacote">Créditos de pacote: {d.pacote || 0}. O pacote vale por 12 meses.</Text> : null}
      {err ? <Text style={cs.err}>{err}</Text> : null}
    </View>
  );
}
