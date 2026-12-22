import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

interface HealthResponse {
  status: string;
}

export function HomePage() {
  const { data, isPending, isError } = useQuery({
    queryKey: ["health"],
    queryFn: async () => {
      const response = await apiClient.get<HealthResponse>("/api/v1/health");
      return response.data;
    },
  });

  return (
    <>
      <h1>Espace Bureau</h1>
      {isPending && <p className="muted">Appel de l'API en cours…</p>}
      {isError && <p className="muted">API injoignable.</p>}
      {data && <p className="muted">État de l'API : {data.status}</p>}
    </>
  );
}
