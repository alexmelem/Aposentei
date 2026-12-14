import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { colors, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { IcVinculados } from "./IcVinculados";

// serviços do Integra Contador úteis em cada página de serviço da contabilidade
const MAPA: Record<string, string[]> = {
  "conferencia-evento-folha": ["dctfweb_recibo", "dctfweb_completa", "dctfweb_guia"],
  "conferencia-retencao": ["dctfweb_completa", "dctfweb_recibo", "pagamentos"],
  "conferencia-compensacao": ["pagamentos", "pagamento_comprovante", "dctfweb_completa"],
  "simulacao-desoneracao": ["dctfweb_completa", "pgdasd_consultar"],
  "diagnostico-passivo": ["sitfis_protocolo", "sitfis_relatorio", "pagamentos", "pgmei_divida"],
  "mapa-auto-infracao": ["caixa_postal", "sitfis_protocolo", "sitfis_relatorio"],
  "tese-defensiva-auto": ["caixa_postal", "sitfis_relatorio"],
  "guia-defesa-administrativa": ["caixa_postal", "sitfis_relatorio"],
};

export const temIcNoServico = (slug: string) => !!MAPA[slug];

/** Na página do serviço da contabilidade: buscar no Serpro (Integra Contador), para o cliente com procuração, os dados que o serviço usa. */
export function IcNoServico({ slug }: { slug: string }) {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api<any>("/office/integra-contador").then(setD).catch(() => setD(null)); }, []);
  if (!d || !MAPA[slug]) return null;
  const servicos = d.servicos.filter((x: any) => MAPA[slug].includes(x.id));
  return (
    <View style={s.box} testID="ic-no-servico">
      <Text style={s.h}>Buscar no Serpro (Integra Contador)</Text>
      {!d.pronto ? <Text style={s.small}>Para usar aqui, conclua os requisitos no cartão Integra Contador do escritório (certificado e-CNPJ e procurações).</Text>
        : <IcVinculados ativo servicos={servicos} compacto />}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  h: { fontSize: 16, fontWeight: "800", color: colors.brandPrimary },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
});
