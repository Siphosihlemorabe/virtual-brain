import { useQuery } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { useRef } from "react";

// Explain my mistake (F31): after a wrong answer, why the choice is wrong and the answer right. Asked for once (the
// server writes it in the background and keeps it), then read until it is ready. An explanation that failed the
// Reviewer's check isn't shown: the quote below already says what the lecture said.
export function Explanation({
  api,
  itemId,
  chosen,
  pollMs = 2000,
}: {
  api: ApiClient;
  itemId: string;
  chosen: number;
  pollMs?: number;
}) {
  const asked = useRef(false); // the first read asks for it to be written; later reads only look
  const view = useQuery({
    queryKey: ["explanation", itemId, chosen],
    queryFn: async () => {
      if (!asked.current) {
        asked.current = true;
        const { data } = await api.POST("/v1/items/{item_id}/explanations", {
          params: { path: { item_id: itemId } },
          body: { chosen_index: chosen },
        });
        return data ?? null;
      }
      const { data } = await api.GET("/v1/items/{item_id}/explanations/{chosen_index}", {
        params: { path: { item_id: itemId, chosen_index: chosen } },
      });
      return data ?? null;
    },
    refetchInterval: (query) => (query.state.data?.status === "preparing" ? pollMs : false),
  });

  const data = view.data;
  if (!data) return null;
  if (data.status === "preparing") return <p className="text-sm text-slate-500">Explaining…</p>;
  if (data.status === "ready" && data.text) return <p className="rounded-lg bg-slate-50 p-3 text-sm">{data.text}</p>;
  return null;
}
