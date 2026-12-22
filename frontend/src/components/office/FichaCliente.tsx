import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Text, View } from "react-native";
import { colors, fontSize, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { FichaDocumentos } from "@/src/components/office/FichaDocumentos";
import { LinhaTempoCnis } from "@/src/components/office/LinhaTempoCnis";
import { PastaCliente } from "@/src/components/office/PastaCliente";
import { ResumoCliente } from "@/src/components/office/ResumoCliente";
import { RelatoriosSimplificados } from "@/src/components/pecas/RelatoriosSimplificados";
import { ConviteCliente } from "@/src/components/office/ConviteCliente";
import { PedidoDocs } from "@/src/components/office/PedidoDocs";
import { FinanceiroCliente } from "@/src/components/office/FinanceiroCliente";

/** Ficha do cliente: checklist de documentos e linha do tempo do CNIS (com remunerações de cada vínculo). */
export function FichaCliente({ cid }: { cid: string }) {
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => { api<any>(`/office/clients/${cid}/ficha`).then(setD).catch(() => setD(false)); }, [cid]);
  useEffect(() => { load(); }, [load]);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return <Text style={{ fontSize: fontSize.sm, color: colors.error }}>Não foi possível carregar a ficha. Tente de novo.</Text>;
  const temCnis = d.checklist.itens.some((x: any) => x.kind === "cnis" && x.arquivos.length);
  return (
    <View style={{ gap: spacing.md }}>
      <ResumoCliente cid={cid} />
      <ConviteCliente cid={cid} />
      <PedidoDocs cid={cid} />
      <FinanceiroCliente cid={cid} />
      <LinhaTempoCnis cid={cid} cnis={d.cnis} temCnis={temCnis} onAtualizar={setD} />
      <RelatoriosSimplificados url={`/office/clients/${cid}/relatorios-simplificados`} ficha testID="ficha-relatorios" />
      <PastaCliente cid={cid} docs={d.pasta || []} cliente={d.cliente} />
      <FichaDocumentos cid={cid} checklist={d.checklist} onMudou={load} />
    </View>
  );
}
