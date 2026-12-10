import { Platform } from "react-native";
import { fetch as expoFetch } from "expo/fetch";
import { router } from "expo-router";
import { API_URL, actHeaders, getToken } from "./api";

/** POST to an SSE endpoint and call onDelta with each text chunk. */
export async function streamSSE(path: string, body: any, onDelta: (t: string) => void): Promise<void> {
  const token = await getToken();
  const init = {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(await actHeaders()) },
    body: JSON.stringify(body ?? {}),
  };
  const res: any = Platform.OS === "web" ? await fetch(`${API_URL}/api${path}`, init) : await expoFetch(`${API_URL}/api${path}`, init);
  if (res.status === 428) { router.push("/consentimento-ia" as any); throw new Error("consentimento_ia"); }  // aceite da IA pendente
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const parts = buf.split("\n\n");
    buf = parts.pop() || "";
    for (const p of parts) {
      const line = p.replace(/^data: ?/, "");
      if (line === "[DONE]") return;
      onDelta(line.replace(/\\n/g, "\n"));
    }
  }
}
