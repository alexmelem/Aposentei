import { Redirect } from "expo-router";

/** Início de quem escolheu "Sou funcionário": a Área do Funcionário é a página inicial (Ponto, Holerites, Férias e Documentos). */
export function FuncionarioInicio() {
  return <Redirect href={"/portal-funcionario" as any} />;
}
