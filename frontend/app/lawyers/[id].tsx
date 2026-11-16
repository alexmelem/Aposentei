import { useEffect, useState } from "react";
import { Image, Linking, ScrollView, StyleSheet, Text, View, ActivityIndicator } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { SlotPicker, PickedSlot } from "@/src/components/SlotPicker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export default function LawyerDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [lw, setLw] = useState<any>(null);
  const [slot, setSlot] = useState<PickedSlot>(null);
  const [reload, setReload] = useState(0);
  const [saving, setSaving] = useState(false);
  const [booked, setBooked] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { api(`/lawyers/${id}`).then(setLw).catch(() => setError("Não foi possível carregar.")); }, [id]);

  const book = async () => {
    if (!slot) return setError("Escolha o dia e o horário.");
    setError(null); setSaving(true);
    try {
      const r: any = await api("/appointments", { method: "POST", body: JSON.stringify({ lawyer_id: id, scheduled_at: slot.start, topic: "Consulta sobre benefício do INSS" }) });
      setBooked({ ...r, label: slot.label });
    } catch (e: any) {
      if (String(e.message).includes("horario_indisponivel")) { setError("Esse horário acabou de ser ocupado. Escolha outro."); setReload((x) => x + 1); }
      else setError("Não foi possível agendar. Tente de novo.");
    } finally { setSaving(false); }
  };

  if (!lw) return <View style={styles.root}><ScreenHeader title="Advogado" /><View style={styles.center}>{error ? <Text style={styles.err}>{error}</Text> : <ActivityIndicator size="large" color={colors.brandPrimary} />}</View></View>;

  return (
    <View style={styles.root}>
      <ScreenHeader title={lw.name} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <View style={styles.profile}>
          <Image source={{ uri: lw.photo_url }} style={styles.photo} />
          <View style={{ flex: 1, gap: 4 }}>
            <Text style={styles.spec}>{lw.specialty}</Text>
            <Text style={styles.oab}>{lw.oab}</Text>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
              <MaterialCommunityIcons name="star" size={20} color={colors.warning} />
              <Text style={styles.rating}>{lw.rating.toFixed(1)} ({lw.reviews_count} avaliações)</Text>
            </View>
          </View>
        </View>
        <Text style={styles.bio}>{lw.bio}</Text>
        <View style={styles.freeBadge}><MaterialCommunityIcons name="gift" size={22} color={colors.success} /><Text style={styles.freeText}>Primeira conversa é grátis</Text></View>

        <PrimaryButton testID="lawyer-chat" title="Mandar mensagem" variant="outline" onPress={() => router.push(`/chat/${id}`)}
          icon={<MaterialCommunityIcons name="message-text" size={24} color={colors.brandPrimary} />} />

        {booked ? (
          <View style={styles.booked} testID="booking-confirmed">
            <MaterialCommunityIcons name="check-circle" size={48} color={colors.success} />
            <Text style={styles.bookedTitle}>Reunião marcada!</Text>
            <Text style={styles.bookedText}>{booked.label}</Text>
            {booked.meet_link ? <PrimaryButton testID="open-meet" title="Entrar na reunião" onPress={() => Linking.openURL(booked.meet_link)}
              icon={<MaterialCommunityIcons name="video" size={24} color="#FFFFFF" />} /> : <Text style={styles.bookedText}>O link do Google Meet será enviado antes da reunião.</Text>}
          </View>
        ) : (
          <>
            <Text style={styles.section}>Marcar reunião pelo Google Meet</Text>
            <SlotPicker value={slot} onChange={setSlot} reloadKey={reload} />
            {error ? <Text style={styles.err} testID="booking-error">{error}</Text> : null}
            <PrimaryButton testID="book-appointment" title="Confirmar reunião" onPress={book} loading={saving}
              icon={<MaterialCommunityIcons name="calendar-check" size={24} color="#FFFFFF" />} />
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  profile: { flexDirection: "row", gap: spacing.md, alignItems: "center" },
  photo: { width: 96, height: 96, borderRadius: 48, backgroundColor: colors.border },
  spec: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  oab: { fontSize: fontSize.sm, color: colors.muted },
  rating: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  bio: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 28 },
  freeBadge: { flexDirection: "row", gap: 8, alignItems: "center", backgroundColor: colors.brandTertiary, padding: spacing.sm, borderRadius: radius.sm },
  freeText: { color: colors.onBrandTertiary, fontWeight: "700", fontSize: fontSize.base },
  section: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  label: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  dayChip: { width: 84, height: 80, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", flexShrink: 0 },
  dayWeek: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600" },
  dayNum: { fontSize: fontSize.lg, color: colors.onSurface, fontWeight: "800" },
  hours: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  hourChip: { width: "31%", height: 60, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  hourText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipTextOn: { color: colors.onBrandPrimary },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  booked: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, backgroundColor: colors.brandTertiary, borderRadius: radius.lg },
  bookedTitle: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  bookedText: { fontSize: fontSize.base, color: colors.onSurface, textAlign: "center", marginBottom: spacing.sm },
});
