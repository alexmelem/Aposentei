import { Tabs } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors } from "@/src/theme";

export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brandPrimary,
        tabBarInactiveTintColor: colors.muted,
        tabBarLabelStyle: { fontSize: 14, fontWeight: "600", marginBottom: 4 },
        tabBarItemStyle: { alignSelf: "center" },
        tabBarStyle: { backgroundColor: colors.surface, borderTopColor: colors.border, borderTopWidth: 1 },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Início", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="home-variant" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="ppp" options={{ href: null }} />
      <Tabs.Screen name="analises" options={{ title: "PPP e CNIS", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="file-certificate" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="medico" options={{ title: "Consulta", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="stethoscope" size={size + 4} color={color} /> }} />
      <Tabs.Screen name="lawyers" options={{ href: null }} />
      <Tabs.Screen name="messages" options={{ href: null }} />
      <Tabs.Screen name="profile" options={{ title: "Perfil", tabBarIcon: ({ color, size }) => <MaterialCommunityIcons name="account-circle" size={size + 4} color={color} /> }} />
    </Tabs>
  );
}
