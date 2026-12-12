import { API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

export type Arquivo = { uri: string; name: string; mimeType?: string | null };

export const ehPdf = (a: Arquivo) => (a.mimeType || "").includes("pdf") || a.name?.toLowerCase().endsWith(".pdf");

/** Pede ao servidor uma página do PDF já desenhada como imagem. */
export async function paginaPdf(rota: string, a: Arquivo, pagina: number, headers: Record<string, string> = {}) {
  const r = await uploadForm(`${API_URL}/api${rota}`, { fields: { pagina: String(pagina) },
    files: { file: { uri: a.uri, name: a.name || "documento.pdf", mimeType: "application/pdf" } },
    headers: { Authorization: `Bearer ${await getToken()}`, ...headers } });
  const j = await r.json().catch(() => null);
  if (!r.ok || !j?.imagem) throw new Error(String(j?.detail || r.status));
  return j as { imagem: string; pagina: number; paginas: number };
}
