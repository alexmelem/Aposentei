import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

export type Arquivo = { uri: string; name: string; mimeType?: string | null; remoto?: string };  // remoto: rota do arquivo guardado na consulta

export const ehPdf = (a: Arquivo) => (a.mimeType || "").includes("pdf") || a.name?.toLowerCase().endsWith(".pdf");

/** Pede ao servidor uma página do PDF já desenhada como imagem. */
export async function paginaPdf(rota: string, a: Arquivo, pagina: number, headers: Record<string, string> = {}) {
  if (a.remoto) return api<{ imagem: string; pagina: number; paginas: number }>(`${a.remoto}?pagina=${pagina}`);
  const r = await uploadForm(`${API_URL}/api${rota}`, { fields: { pagina: String(pagina) },
    files: { file: { uri: a.uri, name: a.name || "documento.pdf", mimeType: "application/pdf" } },
    headers: { Authorization: `Bearer ${await getToken()}`, ...headers } });
  const j = await r.json().catch(() => null);
  if (!r.ok || !j?.imagem) throw new Error(String(j?.detail || r.status));
  return j as { imagem: string; pagina: number; paginas: number };
}

/** Endereço da imagem guardada (para mostrar com <Image>). */
export async function uriDe(a: Arquivo) {
  return a.remoto ? `${API_URL}/api${a.remoto}?token=${encodeURIComponent((await getToken()) || "")}` : a.uri;
}
