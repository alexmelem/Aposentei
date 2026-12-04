import AsyncStorage from "@react-native-async-storage/async-storage";
import { Platform } from "react-native";
import { API_URL } from "@/src/utils/api";

export type Estado = "codigo_incorreto" | "codigo_expirado" | "tentativas_excessivas" | "reenvio_bloqueado" | "falha_no_envio" | "contato_invalido";

/** Identificador do aparelho, para o limite diário e para encerrar a sessão por dispositivo. */
export async function dispositivo(): Promise<string> {
  let id = await AsyncStorage.getItem("acesso_dispositivo");
  if (!id) {
    id = `dev_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
    await AsyncStorage.setItem("acesso_dispositivo", id);
  }
  return id;
}

export const nomeDispositivo = () => (Platform.OS === "web" ? "Navegador" : Platform.OS === "ios" ? "iPhone" : "Android");

/** Chama a API do acesso sem lançar erro: devolve o status e o corpo (com o campo "estado"). */
export async function acessoPost(path: string, body: object): Promise<{ status: number; data: any }> {
  try {
    const res = await fetch(`${API_URL}/api${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const text = await res.text();
    let data: any = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = null; }
    return { status: res.status, data: data || {} };
  } catch {
    return { status: 0, data: { estado: "falha_no_envio" } }; // sem internet: mesma orientação de tentar de novo
  }
}

/** Textos literais do documento "Textos de Erro do Acesso v1.0". */
export const ERROS: Record<Estado, { id: string; titulo: string; corpo: (p: { restantes?: number; destino?: string; minutos?: number }) => string; primaria: string; secundaria?: string }> = {
  codigo_incorreto: { id: "ERR-ACESSO-01", titulo: "Código incorreto", corpo: ({ restantes = 0 }) => `Confira os seis dígitos e tente de novo. ${restantes === 1 ? "Resta 1 tentativa." : `Restam ${restantes} tentativas.`}`, primaria: "Tentar de novo", secundaria: "Receber um novo código" },
  codigo_expirado: { id: "ERR-ACESSO-02", titulo: "O código expirou", corpo: ({ destino }) => `Por segurança, cada código vale 10 minutos. Envie um novo para ${destino || "o seu contato"}.`, primaria: "Enviar novo código", secundaria: "Trocar o e-mail ou WhatsApp" },
  tentativas_excessivas: { id: "ERR-ACESSO-03", titulo: "Muitas tentativas", corpo: ({ minutos = 15 }) => `O código foi cancelado depois de 5 tentativas erradas. Sua conta não está bloqueada. Tente de novo em ${minutos} ${minutos === 1 ? "minuto" : "minutos"}.`, primaria: "Usar outro contato", secundaria: "Falar com o suporte" },
  reenvio_bloqueado: { id: "ERR-ACESSO-04", titulo: "Aguarde para pedir outro código", corpo: ({ minutos = 60 }) => `Você já pediu 3 códigos nesta hora. O próximo pode ser pedido em ${minutos} ${minutos === 1 ? "minuto" : "minutos"}.`, primaria: "Voltar", secundaria: "Falar com o suporte" },
  falha_no_envio: { id: "ERR-ACESSO-05", titulo: "Não conseguimos enviar o código", corpo: () => "O envio falhou do nosso lado. Nada foi cobrado e sua conta continua como estava. Tente de novo em alguns instantes.", primaria: "Tentar de novo", secundaria: "Usar outro contato" },
  contato_invalido: { id: "ERR-ACESSO-06", titulo: "Confira o contato", corpo: () => "Digite um e-mail completo, como nome@dominio.com, ou um celular com DDD.", primaria: "Corrigir" },
};
