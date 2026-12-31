import { apiClient } from "@/lib/apiClient";

/** Télécharge un fichier de l'API, au nom qu'elle donne. */
export async function downloadFile(path: string, fallbackName: string, params?: object): Promise<void> {
  const response = await apiClient.get<Blob>(path, { params, responseType: "blob" });
  const header = String(response.headers["content-disposition"] ?? "");
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = /filename="([^"]+)"/.exec(header)?.[1] ?? fallbackName;
  link.click();
  // Laisse au navigateur le temps de lire le fichier.
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
