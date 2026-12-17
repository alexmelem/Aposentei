import { Redirect } from "expo-router";

/** Aba "Escritório" da barra inferior (perfis profissionais): abre o espaço do escritório, da contabilidade ou da empresa. */
export default function EspacoAba() {
  return <Redirect href={"/escritorio" as any} />;
}
