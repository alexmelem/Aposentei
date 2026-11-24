import { Platform } from "react-native";
import * as Notifications from "expo-notifications";
import * as Device from "expo-device";
import { api } from "@/src/utils/api";

/** Pede permissão e registra o aparelho para receber avisos (só no app instalado; nada acontece na web). */
export async function registerForPush(): Promise<void> {
  if (Platform.OS === "web" || !Device.isDevice) return;
  try {
    const cur = await Notifications.getPermissionsAsync();
    let status = cur.status;
    if (status !== "granted" && cur.canAskAgain) status = (await Notifications.requestPermissionsAsync()).status;
    if (status !== "granted") return;
    const tokenResp = await Notifications.getDevicePushTokenAsync();
    await api("/register-push", { method: "POST", body: JSON.stringify({ platform: Platform.OS, device_token: String(tokenResp.data) }) });
  } catch {
    // aviso no celular é opcional: nunca trava o app
  }
}
