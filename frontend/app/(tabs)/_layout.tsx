import { Tabs } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Text } from "react-native";
import { colors } from "@/src/theme";

export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brandPrimary,
        tabBarInactiveTintColor: colors.muted,
        tabBarLabel: ({ focused, color, children }) => (
          <Text style={{ fontSize: 14, fontWeight: focused ? "700" : "500", color, marginBottom: 4 }}>{children}</Text>
        ),
        tabBarIconStyle: { marginTop: 4 },
        tabBarItemStyle: { alignSelf: "center", minHeight: 56 },
        tabBarStyle: { backgroundColor: colors.surface, borderTopColor: colors.divider, borderTopWidth: 1, minHeight: 64 },
      }}
    >
      {/* Mapa de abas do consumidor: Início, Meu caso, Documentos e Conta (ícones em contorno, ativo em destaque) */}
      <Tabs.Screen name="index" options={{ title: "Início", tabBarAccessibilityLabel: "Início", tabBarIcon: ({ color, size, focused }) => <MaterialCommunityIcons name={focused ? "home" : "home-outline"} size={size + 2} color={color} /> }} />
      <Tabs.Screen name="meu-caso" options={{ title: "Meu caso", tabBarAccessibilityLabel: "Meu caso", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="file-document-outline" size={size + 2} color={color} /> }} />
      <Tabs.Screen name="documentos" options={{ title: "Documentos", tabBarAccessibilityLabel: "Documentos", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="folder-outline" size={size + 2} color={color} /> }} />
      <Tabs.Screen name="profile" options={{ title: "Conta", tabBarAccessibilityLabel: "Conta", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="account-outline" size={size + 2} color={color} /> }} />
      {/* aba oculta: href: null fazia o web voltar para a home ao abrir /ppp */}
      <Tabs.Screen name="ppp" options={{ tabBarButton: () => null, tabBarItemStyle: { display: "none" } }} />
    </Tabs>
  );
}
