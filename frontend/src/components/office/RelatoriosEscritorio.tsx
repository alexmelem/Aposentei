import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { abrirRelatorio } from "@/src/utils/abrirRelatorio";
import { cs } from "./crm/estilo";

/** Relatórios do escritório (aberto pelo botão da página inicial): dados e acompanhamento do próprio escritório, não dos clientes. */
export function RelatoriosEscritorio({ kind, onIr }: { kind: string; onIr: (aba: string) => void }) {
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState("");
  const pdf = async (id: string, rota: string) => { setBusy(id); setErro(await abrirRelatorio(rota)); setBusy(""); };
  const itens: [string, string, string, string, () => void][] = [
    ["panorama", "Panorama do escritório (PDF)", "chart-box-outline", "Clientes, casos, serviços feitos, prazos e créditos do mês", () => pdf("panorama", "/office/panorama/relatorio-link")],
    ...(kind === "empresa" ? [["grupo", "Relatório mensal do grupo (PDF)", "domain", "Notas, faturamento e contas de cada empresa do grupo", () => pdf("grupo", "/office/empresas/relatorio-link")] as [string, string, string, string, () => void]] : []),
    ["caixa", "Fluxo de caixa", "finance", "Entradas, saídas e saldo do escritório", () => onIr("Gestão")],
    ["crm", "Relatórios do CRM", "view-column-outline", "Atendimentos, conversões e oportunidades do mês", () => onIr("CRM")],
    ["agenda", "Prazos e compromissos", "calendar-month-outline", "O que vence e o que foi cumprido", () => onIr("Agenda")],
  ];
  return (
    <View style={[cs.card, { gap: spacing.sm }]} testID="rel-escritorio">
      <Text style={cs.nome}>Relatórios do escritório</Text>
      <Text style={cs.p}>Dados e acompanhamento do seu escritório. Os relatórios dos clientes ficam em Relatórios, no menu.</Text>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
        {itens.map(([id, t, ic, sub, fn]) => (
          <Pressable key={id} onPress={fn} disabled={!!busy} testID={`rel-esc-${id}`} accessibilityRole="button"
            style={({ pressed }) => [{ flexGrow: 1, flexBasis: 240, maxWidth: 420, minHeight: 88, padding: spacing.md, borderRadius: 12, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: 4 }, pressed && { opacity: 0.8 }]}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <MaterialCommunityIcons name={ic as any} size={20} color={colors.brandPrimary} />
              <Text style={[cs.p, { color: colors.onSurface, fontWeight: "800", flex: 1 }]}>{busy === id ? "Gerando…" : t}</Text>
            </View>
            <Text style={cs.p}>{sub}</Text>
          </Pressable>
        ))}
      </View>
      {erro ? <Text style={[cs.p, { color: colors.error }]}>{erro}</Text> : null}
    </View>
  );
}
