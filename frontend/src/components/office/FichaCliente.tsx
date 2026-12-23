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
import { Recolhivel } from "@/src/components/servico/Recolhivel";

/** Ficha do cliente: checklist de documentos e linha do tempo do CNIS (com remunerações de cada vínculo). */
export function FichaCliente({ cid }: { cid: string }) {
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => { api<any>(`/office/clients/${cid}/ficha`).then(setD).catch(() => setD(false)); }, [cid]);
  useEffect(() => { load(); }, [load]);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d === false) return <Text style={{ fontSize: fontSize.sm, color: colors.error }}>Não foi possível carregar a ficha. Tente de novo.</Text>;
  const temCnis = d.checklist.itens.some((x: any) => x.kind === "cnis" && x.arquivos.length);
  return (
    <View style={{ gap: spacing.sm }}>
      <Recolhivel titulo="Resumo do cliente" resumo="Serviços em andamento e últimos envios" testID="ficha-resumo"><ResumoCliente cid={cid} /></Recolhivel>
      <Recolhivel titulo="Financeiro" resumo="Pendências, cobrança, nota fiscal e quitação" testID="ficha-financeiro"><FinanceiroCliente cid={cid} /></Recolhivel>
      <Recolhivel titulo="Documentos do cliente" resumo={`${(d.pasta || []).length} arquivo(s) na pasta · checklist e envio`} testID="ficha-documentos">
        <View style={{ gap: spacing.md }}>
          <FichaDocumentos cid={cid} checklist={d.checklist} onMudou={load} />
          <PastaCliente cid={cid} docs={d.pasta || []} cliente={d.cliente} />
        </View>
      </Recolhivel>
      <Recolhivel titulo="Pedir documentos e convidar o cliente" resumo="Link para o cliente enviar pelo celular" testID="ficha-pedir">
        <View style={{ gap: spacing.md }}><ConviteCliente cid={cid} /><PedidoDocs cid={cid} /></View>
      </Recolhivel>
      <Recolhivel titulo="CNIS: linha do tempo" resumo={temCnis ? "Vínculos e remunerações lidos do CNIS" : "Envie o CNIS para ver os vínculos"} testID="ficha-cnis">
        <LinhaTempoCnis cid={cid} cnis={d.cnis} temCnis={temCnis} onAtualizar={setD} />
      </Recolhivel>
      <Recolhivel titulo="Relatórios" resumo="Relatórios simplificados para o cliente" testID="ficha-rel">
        <RelatoriosSimplificados url={`/office/clients/${cid}/relatorios-simplificados`} ficha testID="ficha-relatorios" />
      </Recolhivel>
    </View>
  );
}
