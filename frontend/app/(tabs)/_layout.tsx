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
          <Text style={{ fontSize: 14, fontWeight: focused ? "800" : "500", color, marginBottom: 4 }}>{children}</Text>
        ),
        tabBarIconStyle: { marginTop: 2 },
        tabBarItemStyle: { alignSelf: "center" },
        tabBarStyle: { backgroundColor: colors.surface, borderTopColor: colors.border, borderTopWidth: 1 },
      }}
    >
      {/* Mapa de abas do consumidor (Prompt de Adaptação de Layout v1): Início, Meu caso, Documentos e Conta */}
      <Tabs.Screen name="index" options={{ title: "Início", tabBarAccessibilityLabel: "Início", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="home-variant" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="meu-caso" options={{ title: "Meu caso", tabBarAccessibilityLabel: "Meu caso", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="timeline-check" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="documentos" options={{ title: "Documentos", tabBarAccessibilityLabel: "Documentos", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="file-document-multiple" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="profile" options={{ title: "Conta", tabBarAccessibilityLabel: "Conta", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="account-circle" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="analises" options={{ href: null }} />
      <Tabs.Screen name="ppp" options={{ href: null }} />
    </Tabs>
  );
}
