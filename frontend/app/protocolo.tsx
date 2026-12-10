import { Redirect } from "expo-router";

/** O pedido automatizado (que pedia a senha do gov.br) saiu do app: o app não pede mais a senha. Quem chegar aqui vê o passo a passo do Meu INSS. */
export default function Protocolo() {
  return <Redirect href={"/govbr" as any} />;
}
