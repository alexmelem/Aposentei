import { Platform } from "react-native";

/**
 * Compras de conteúdo digital (planos, créditos, usos adicionais e serviços pagos) não são feitas no app do iPhone:
 * a Apple não aceita pagamento por fora nesses casos (diretriz 3.1.1). No iPhone as telas e botões de compra ficam escondidos
 * e não há link nem convite para comprar fora; quem já assina usa normalmente.
 */
export const COMPRA_NO_APP = Platform.OS !== "ios";
