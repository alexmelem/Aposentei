import { aoEspaco, noEspaco } from "@/src/utils/nomeEspaco";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useCallback, useState } from "react";
import { useFocusEffect } from "expo-router";
import { ListRow } from "@/src/components/ui/ListRow";
import { chaveDireto } from "@/src/components/home/EscolhaInicio";
import { useAuth } from "@/src/utils/auth";

/** Conta: liga ou desliga "Ir direto ao Escritório" ao abrir o app. */
export function IrDiretoEscritorio() {
  const [on, setOn] = useState(false);
  const { user } = useAuth() as any;
  const pf = (user as any)?.perfil_inicial;
  const k = chaveDireto(user?.user_id);
  useFocusEffect(useCallback(() => { AsyncStorage.getItem(k).then((v) => setOn(v === "1")).catch(() => {}); }, [k]));
  const trocar = async () => {
    const n = !on; setOn(n);
    await (n ? AsyncStorage.setItem(k, "1") : AsyncStorage.removeItem(k)).catch(() => {});
  };
  return <ListRow testID="profile-ir-direto" title={`Abrir direto ${noEspaco(pf)}`} sub={on ? `Ligado: o app abre ${noEspaco(pf)}, sem perguntar` : `Desligado: ao abrir, você escolhe Estou começando ou Ir ${aoEspaco(pf)}`} onPress={trocar} />;
}
