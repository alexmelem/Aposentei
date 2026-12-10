import { Redirect } from "expo-router";

/** A assinatura de procuração e contrato saiu do app (contratação de advogado encerrada): quem chegar aqui vai para Documentos. */
export default function Sign() {
  return <Redirect href={"/documents" as any} />;
}
