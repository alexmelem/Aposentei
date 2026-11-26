import { useEffect } from "react";
import { View } from "react-native";
import { useRouter } from "expo-router";

/** Tela antiga: o cliente agora fala só com o advogado designado, em Meu advogado. */
export default function Old() {
  const router = useRouter();
  useEffect(() => { const t = setTimeout(() => router.replace("/juridico"), 0); return () => clearTimeout(t); }, [router]);
  return <View />;
}
