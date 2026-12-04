import { Redirect } from "expo-router";

/** O app não pede mais a senha do gov.br: o cliente emite o CNIS sozinho pelo guia passo a passo. */
export default function GovbrAccount() { return <Redirect href="/govbr" />; }
