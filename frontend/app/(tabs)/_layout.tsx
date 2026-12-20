import { Tabs } from "expo-router";
import { MenuLateral } from "@/src/components/MenuLateral";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Pressable, Text, useWindowDimensions } from "react-native";
import { colors } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

export default function TabsLayout() {
  const { width } = useWindowDimensions();
  const lado = width >= 1024;
  const { user } = useAuth();
  const prof = ["escritorio", "membro", "contabil", "empresa"].includes((user as any)?.perfil_inicial);
  const espaco = { empresa: "Empresa", contabil: "Contabilidade" }[(user as any)?.perfil_inicial as string] || "Escritório";  // nome da aba pelo perfil
  const cliente = (user as any)?.perfil_inicial === "cliente";
  const func = (user as any)?.perfil_inicial === "funcionario";  // funcionário: só a Área do Funcionário (Ponto, Holerites, Férias e Documentos), sem as abas dos outros perfis  // acesso simples: Início, Documentos e Conta  // computador e tablet deitado: menu na lateral, com o nome ao lado do ícone
  return (
    <Tabs
      // computador: menu da esquerda com as áreas do app e as funções gerais (CRM, Calendário, Serviços, Clientes, Calculadoras)
      tabBar={func ? () => null : lado ? (p: any) => <MenuLateral {...p} prof={prof} cliente={cliente} perfil={(user as any)?.perfil_inicial} /> : undefined}
      screenOptions={{
        headerShown: false,
        tabBarPosition: lado ? "left" : "bottom",
        tabBarVariant: lado ? "material" : "uikit",
        tabBarLabelPosition: lado ? "beside-icon" : "below-icon",
        tabBarActiveTintColor: colors.brandPrimary,
        tabBarInactiveTintColor: colors.muted,
        tabBarLabel: ({ focused, color, children }) => (
          <Text style={{ fontSize: 14, fontWeight: focused ? "700" : "500", color, marginBottom: lado ? 0 : 4, marginLeft: lado ? 12 : 0 }}>{children}</Text>
        ),
        tabBarIconStyle: lado ? {} : { marginTop: 4 },
        tabBarItemStyle: lado ? { minHeight: 52, height: 52, flex: 0, justifyContent: "center" } : { alignSelf: "center", minHeight: 56 },
        tabBarButton: lado ? ({ style, ...p }: any) => <Pressable {...p} style={[style, { minHeight: 52, height: 52, flexDirection: "row", alignItems: "center", paddingHorizontal: 16 }]} /> : undefined,
        tabBarStyle: func ? { display: "none" } : lado ? { backgroundColor: colors.surface, borderRightColor: colors.divider, borderRightWidth: 1, width: 200, minWidth: 200, maxWidth: 200, paddingTop: 24 }
          : { backgroundColor: colors.surface, borderTopColor: colors.divider, borderTopWidth: 1, minHeight: 64 },
      }}
    >
      {/* Mapa de abas do consumidor: Início, Meu caso, Documentos e Conta (ícones em contorno, ativo em destaque) */}
      <Tabs.Screen name="index" options={{ title: "Início", tabBarAccessibilityLabel: "Início", tabBarIcon: ({ color, size, focused }) => <MaterialCommunityIcons name={focused ? "home" : "home-outline"} size={size + 2} color={color} /> }} />
      <Tabs.Screen name="meu-caso" options={{ title: "Meu caso", tabBarAccessibilityLabel: "Meu caso", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="file-document-outline" size={size + 2} color={color} />,
        ...(cliente ? { tabBarButton: () => null, tabBarItemStyle: { display: "none" } } : {}) }} />
      <Tabs.Screen name="documentos" options={{ title: "Documentos", tabBarAccessibilityLabel: "Documentos", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="folder-outline" size={size + 2} color={color} /> }} />
      <Tabs.Screen name="espaco" options={{ title: espaco, tabBarAccessibilityLabel: espaco, tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="briefcase-outline" size={size + 2} color={color} />,
        ...(prof ? {} : { tabBarButton: () => null, tabBarItemStyle: { display: "none" } }) }} />
      <Tabs.Screen name="profile" options={{ title: "Conta", tabBarAccessibilityLabel: "Conta", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="account-outline" size={size + 2} color={color} /> }} />
      {/* aba oculta: href: null fazia o web voltar para a home ao abrir /ppp */}
      <Tabs.Screen name="ppp" options={{ tabBarButton: () => null, tabBarItemStyle: { display: "none" } }} />
    </Tabs>
  );
}
