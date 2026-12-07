import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

// Chamadas comerciais por perfil: a vantagem do Aposentei! e o ganho de tempo e de tranquilidade para quem usa
export const VANTAGENS: Record<string, { titulo: string; itens: [string, string, string][] }> = {
  consumidor: { titulo: "Por que resolver com o Aposentei!", itens: [
    ["file-search-outline", "Seu caso lido de verdade", "Lemos o seu CNIS e os documentos e mostramos o que falta, antes de você pedir o benefício."],
    ["cash-check", "Sem pagar por consulta", "No Plano Recorrente você usa todos os serviços pagos por um valor fixo no mês."],
    ["account-heart-outline", "Menos fila, menos idas ao INSS", "Roteiro passo a passo para cada pedido, na linguagem de quem não é especialista."]] },
  escritorio: { titulo: "Mais casos, menos horas de conferência", itens: [
    ["timer-sand", "Horas de conferência viram minutos", "CNIS, CTPS e PPP lidos e cruzados em um só lugar, com o tempo e as pendências de cada cliente."],
    ["gavel", "Peças a partir dos fatos do caso", "Minutas montadas com os dados conferidos; você revisa e assina."],
    ["calendar-check", "Prazos e clientes sob controle", "Painel de prazos, triagem na linguagem do advogado e serviços no Recorrente sem cobrança por serviço (peças judiciais como adicional)."]] },
  contabil: { titulo: "A folha e o previdenciário dos clientes em um só lugar", itens: [
    ["file-table-outline", "Folha completa, do lançamento ao contábil", "Holerites, guias, Receita (DCTFWeb e DARF), lançamentos do Diário e informe de rendimentos."],
    ["email-fast-outline", "Cliente atendido sem retrabalho", "Envio por e-mail para a empresa e para cada funcionário, com recibo de quem abriu."],
    ["shield-check-outline", "Menos risco de erro", "Conferência do INSS com o eSocial, alerta de férias vencendo e controle de afastados."]] },
  empresa: { titulo: "Menos passivo trabalhista e previdenciário", itens: [
    ["clipboard-check-outline", "PPP, laudos e exposição em ordem", "Documentos conferidos antes de virarem autuação ou processo."],
    ["file-table-outline", "Folha sem planilhas soltas", "Cálculo, documentos e guias do mês com acompanhamento mês a mês."],
    ["account-group-outline", "Equipe com mais tranquilidade", "Funcionários atendidos com informação clara sobre afastamentos, férias e aposentadoria."]] },
};

export function Vantagens({ perfil }: { perfil: string }) {
  const v = VANTAGENS[perfil] || VANTAGENS.consumidor;
  return (
    <View style={st.box} testID="home-vantagens">
      <Text style={st.h}>{v.titulo}</Text>
      <View style={st.grid}>
        {v.itens.map(([ic, t, d]) => (
          <View key={t} style={st.item}>
            <MaterialCommunityIcons name={ic as any} size={26} color={colors.brandPrimary} />
            <View style={{ flex: 1 }}><Text style={st.t}>{t}</Text><Text style={st.d}>{d}</Text></View>
          </View>
        ))}
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md },
  item: { flexDirection: "row", gap: spacing.sm, flexGrow: 1, flexBasis: 260 },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
});
