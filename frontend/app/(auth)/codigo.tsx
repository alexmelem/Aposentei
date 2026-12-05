import { Redirect } from "expo-router";

/** A entrada é sempre CPF + PIN: esta tela antiga leva direto para lá. */
export default function Antiga() {
  return <Redirect href={"/(auth)/pin" as any} />;
}
