import { router } from "expo-router";
import { BarraInferior } from "@/src/components/BarraInferior";

const ABAS: [string, string, string][] = [["index", "Início", "home-outline"], ["meu-caso", "Meu caso", "file-document-outline"], ["documentos", "Documentos", "folder-outline"]];
// funções gerais do aparelho: abrem a área certa do escritório (quem ainda não tem espaço vê a criação dele)
const GERAIS: [string, string, string][] = [["Serviços|prev", "Serviços previdenciários", "account-clock-outline"], ["Serviços|cont", "Serviços contábeis", "calculator-variant-outline"], ["Serviços|adm", "Serviços administrativos", "briefcase-outline"], ["Clientes", "Clientes", "account-search-outline"], ["CRM", "CRM", "view-column-outline"],
  ["Agenda", "Calendário", "calendar-month-outline"], ["Gestão", "Financeiro", "cash-multiple"], ["Tempo", "Tempo de contribuição", "timer-sand"]];

/** Menu da esquerda no computador: áreas do app + funções gerais, todos os perfis. */
export function MenuLateral({ state, navigation, prof, cliente }: { state: any; navigation: any; prof: boolean; cliente?: boolean }) {
  const ativa = state.routes[state.index]?.name;
  const areas = [
    ...ABAS.filter(([id]) => !(cliente && id === "meu-caso")).map(([id, rotulo, icone]) => ({ id, rotulo, icone, testID: `menu-${id}` })),
    ...(prof ? [{ id: "espaco", rotulo: "Escritório", icone: "briefcase-outline", testID: "menu-espaco" }] : []),
    ...(cliente ? [] : GERAIS.map(([aba, rotulo, icone]) => ({ id: `@${aba}`, rotulo, icone, testID: `menu-geral-${aba.replace("|", "-")}` }))),
    { id: "profile", rotulo: "Conta", icone: "account-outline", testID: "menu-profile" },
    ...(cliente ? [] : [{ id: "/adicionais", rotulo: "Adicionais", icone: "cart-plus", testID: "menu-adicionais", destaque: true }]),
  ];
  return <BarraInferior lateral areas={areas} ativa={ativa}
    aoTrocar={(id) => (id.startsWith("/") ? router.push(id as any) : id.startsWith("@") ? router.push({ pathname: "/escritorio", params: { aba: id.slice(1).split("|")[0], tipo: id.split("|")[1] || "" } } as any) : navigation?.navigate ? navigation.navigate(id) : router.navigate((id === "index" ? "/(tabs)" : `/(tabs)/${id}`) as any))} />;  // expo-router 58: a barra personalizada não recebe "navigation"
}
