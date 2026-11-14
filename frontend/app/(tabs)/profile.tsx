import { useCallback, useState } from "react";
import { ScrollView, StyleSheet, Text, View, Pressable } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

export default function Profile() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user, signOut } = useAuth();
  const [adhesion, setAdhesion] = useState<any>(null);

  useFocusEffect(useCallback(() => { api("/adhesion").then(setAdhesion).catch(() => {}); }, []));

  return (
    <ScrollView style={styles.root} contentContainerStyle={{ padding: spacing.md, paddingTop: insets.top + spacing.md, gap: spacing.md, paddingBottom: spacing.xxl }}>
      <Text style={styles.title}>Meu Perfil</Text>
      <View style={styles.card}>
        <View style={styles.avatar}><Text style={styles.avatarText}>{(user?.name || "?").charAt(0).toUpperCase()}</Text></View>
        <View style={{ flex: 1 }}>
          <Text style={styles.name} testID="profile-name">{user?.name}</Text>
          <Text style={styles.email}>{user?.email}</Text>
        </View>
      </View>

      <View style={styles.box}>
        <Text style={styles.boxTitle}>Meu contrato</Text>
        {adhesion ? (
          <Text style={styles.boxText} testID="profile-adhesion">
            {adhesion.with_lawyer ? "Com apoio jurídico" : "Sem apoio jurídico"}: {adhesion.percentage}% do valor atrasado, em {adhesion.installments} parcelas. Só paga se o benefício for aprovado e você receber.
          </Text>
        ) : (
          <Text style={styles.boxText}>Você ainda não aceitou os termos.</Text>
        )}
        <PrimaryButton testID="profile-open-adhesion" title={adhesion ? "Ver termos" : "Ver valores e aceitar"} variant="outline" onPress={() => router.push("/(onboarding)/adhesion")} />
      </View>

      <Item icon="file-document-multiple" label="Meus documentos" onPress={() => router.push("/documents")} testID="profile-docs" />
      <Item icon="cash-multiple" label="Pagamentos e boletos" onPress={() => router.push("/billing")} testID="profile-billing" />
      <Item icon="shield-account" label="Como usar o Meu INSS" onPress={() => router.push("/govbr")} testID="profile-govbr" />
      <Item icon="calendar-clock" label="Minhas reuniões" onPress={() => router.push("/appointments")} testID="profile-appointments" />

      <PrimaryButton testID="logout-button" title="Sair da conta" variant="danger" onPress={signOut}
        icon={<MaterialCommunityIcons name="logout" size={24} color="#FFFFFF" />} />
    </ScrollView>
  );
}

function Item({ icon, label, onPress, testID }: { icon: any; label: string; onPress: () => void; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={styles.item}>
      <MaterialCommunityIcons name={icon} size={30} color={colors.brandPrimary} />
      <Text style={styles.itemText}>{label}</Text>
      <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  title: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, backgroundColor: colors.surfaceSecondary, borderRadius: radius.md },
  avatar: { width: 64, height: 64, borderRadius: 32, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  avatarText: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  name: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  email: { fontSize: fontSize.sm, color: colors.muted },
  box: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: spacing.sm },
  boxTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  boxText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 72, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  itemText: { flex: 1, fontSize: fontSize.lg, fontWeight: "600", color: colors.onSurface },
});
