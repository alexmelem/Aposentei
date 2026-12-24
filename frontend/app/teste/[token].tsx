import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const ERR: Record<string, string> = { link_usado: "Este link já foi usado.", link_vencido: "Este link venceu. Peça um novo à equipe.", ja_assinante: "Seu espaço já tem um plano ativo.", ja_em_teste: "Seu espaço já está em teste.", link_invalido: "Link inválido." };

/** Teste grátis de 24 horas enviado pela equipe: cria a conta (se precisar), o espaço do perfil e libera a Assinatura completa. */
export default function TesteGratis() {
  const { token } = useLocalSearchParams<{ token: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [t, setT] = useState<any>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [feito, setFeito] = useState(false);
  useEffect(() => { api<any>(`/teste/${token}`).then(setT).catch(() => setT(false)); }, [token]);
  const ativar = async () => {
    // sem conta: guarda o teste e segue como visitante; ele ativa sozinho quando a pessoa criar a conta e o espaço
    if (!user) { await AsyncStorage.setItem("teste_pendente", String(token)); router.replace("/perfil-inicial" as any); return; }
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>(`/teste/${token}/ativar`, { method: "POST" });
      setFeito(true); await AsyncStorage.removeItem("teste_pendente");
      if (r.office_id) await api("/espacos/ativo", { method: "POST", body: JSON.stringify({ office_id: r.office_id }) }).catch(() => {});  // abre no espaço que recebeu o teste
      setMsg({ ok: true, t: `Teste liberado até ${new Date(r.ate).toLocaleString("pt-BR")}. Aproveite todos os serviços do seu perfil.` });
      setTimeout(() => router.replace("/escritorio" as any), 1800);
    } catch (e: any) {
      const m = String(e?.message || "");
      if (m === "crie_o_espaco") { await AsyncStorage.setItem("teste_pendente", String(token)); setMsg({ ok: true, t: "Crie o seu espaço profissional: o teste é liberado assim que ele estiver pronto." }); setTimeout(() => router.push("/escritorio" as any), 1800); }
      else setMsg({ ok: false, t: ERR[m] || "Não foi possível ativar agora." });
    } finally { setBusy(false); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Teste grátis" />
      <View style={s.wrap}>
        {t === null ? <ActivityIndicator color={colors.brandPrimary} /> : t === false ? <Text style={s.d} testID="teste-invalido">Link inválido.</Text> : (<>
          <Text style={s.h} testID="teste-titulo">{t.nome ? `${t.nome}, seu` : "Seu"} acesso completo por {t.dias === 30 ? "30 dias" : "24 horas"}</Text>
          <Text style={s.d}>{t.perfil === "todos" ? "Todos os perfis (jurídico, contador e empresa)" : `Perfil ${t.perfil_nome}`}: todos os serviços da Assinatura liberados por {t.dias === 30 ? `30 dias, com ${t.creditos} créditos para os serviços com IA` : "24 horas"}, sem custo e sem cartão. Ao final{t.dias === 30 ? " (ou quando os créditos acabarem)" : ""}, nada é cobrado: você escolhe se quer assinar.</Text>
          {!user ? <Text style={s.d}>Escolha o seu perfil e conheça os serviços sem senha. A conta só é pedida quando você for emitir um relatório ou contratar; o teste é liberado nesse momento.</Text> : null}
          {t.usado || t.vencido ? <Text style={[s.d, { color: colors.error }]} testID="teste-indisponivel">{t.usado ? "Este link já foi usado." : "Este link venceu. Peça um novo à equipe."}</Text> : (
            <Pressable testID="teste-ativar" disabled={busy || feito} onPress={ativar} style={s.cta} accessibilityRole="button"><Text style={s.ctaT}>{user ? (t.dias === 30 ? "Ativar meus 30 dias grátis" : "Ativar meu teste de 24 horas") : "Começar: escolher meu perfil"}</Text></Pressable>
          )}
          {msg ? <Text testID="teste-msg" style={[s.d, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
        </>)}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  wrap: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center" },
  h: { fontSize: 24, lineHeight: 32, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  cta: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
