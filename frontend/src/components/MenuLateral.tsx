import { router } from "expo-router";
import { BarraInferior } from "@/src/components/BarraInferior";

const ABAS: [string, string, string][] = [["index", "Início", "home-outline"], ["meu-caso", "Meu caso", "file-document-outline"], ["documentos", "Documentos", "folder-outline"]];
// funções gerais do aparelho: abrem a área certa do escritório (quem ainda não tem espaço vê a criação dele)
const GERAIS: [string, string, string][] = [["Serviços", "Serviços", "toolbox-outline"], ["Clientes", "Clientes", "account-search-outline"], ["CRM", "CRM", "view-column-outline"],
  ["Agenda", "Calendário", "calendar-month-outline"], ["Tempo", "Calculadoras", "calculator-variant-outline"]];

/** Menu da esquerda no computador: áreas do app + funções gerais, todos os perfis. */
export function MenuLateral({ state, navigation, prof }: { state: any; navigation: any; prof: boolean }) {
  const ativa = state.routes[state.index]?.name;
  const areas = [
    ...ABAS.map(([id, rotulo, icone]) => ({ id, rotulo, icone, testID: `menu-${id}` })),
    ...(prof ? [{ id: "espaco", rotulo: "Escritório", icone: "briefcase-outline", testID: "menu-espaco" }] : []),
    ...GERAIS.map(([aba, rotulo, icone]) => ({ id: `@${aba}`, rotulo, icone, testID: `menu-geral-${aba}` })),
    { id: "profile", rotulo: "Conta", icone: "account-outline", testID: "menu-profile" },
  ];
  return <BarraInferior lateral areas={areas} ativa={ativa}
    aoTrocar={(id) => (id.startsWith("@") ? router.push({ pathname: "/escritorio", params: { aba: id.slice(1) } } as any) : navigation.navigate(id))} />;
}
