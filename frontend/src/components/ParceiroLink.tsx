import { useEffect, useState } from "react";
import { useRouter } from "expo-router";
import { ListRow } from "@/src/components/ui/ListRow";
import { api } from "@/src/utils/api";

/** No perfil: só aparece para quem é dono de um código com rateio. */
export function ParceiroLink() {
  const [ok, setOk] = useState(false);
  const router = useRouter();
  useEffect(() => { api<any>("/parceiro/resumo").then((r) => setOk(!!r?.parceiro)).catch(() => {}); }, []);
  if (!ok) return null;
  return <ListRow testID="profile-parceiro" title="Meu relatório de parceiro" sub="Clientes indicados pelo seu código e quanto você já recebeu" onPress={() => router.push("/parceiro" as any)} />;
}
