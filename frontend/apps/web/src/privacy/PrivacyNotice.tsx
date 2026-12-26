import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";
import { type ReactNode, useState } from "react";

// The privacy notice (F22): what is captured, where it is stored, who sees it, how long it is kept, and how to
// delete it. The same text and version as the side panel's, so accepting in either place counts in both.

function useNotice(api: ApiClient, enabled = true) {
  return useQuery({
    queryKey: ["consent"],
    queryFn: async () => (await api.GET("/v1/consent")).data!,
    enabled,
  });
}

/** Shows the notice before first use (or after it changes); what's inside appears once it's accepted. */
export function NoticeGate({ api, children }: { api: ApiClient; children: ReactNode }) {
  const queryClient = useQueryClient();
  const consent = useNotice(api);
  const accept = useMutation({
    mutationFn: async (version: string) => api.POST("/v1/consent", { body: { notice_version: version } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["consent"] }),
  });

  if (!consent.data) return null;
  if (consent.data.accepted) return <>{children}</>;
  return (
    <Card title="Before you start: your privacy">
      <p className="mb-3 text-sm whitespace-pre-wrap">{consent.data.notice}</p>
      <button
        type="button"
        disabled={accept.isPending}
        onClick={() => accept.mutate(consent.data.notice_version)}
        className="rounded-lg bg-slate-900 px-4 py-2 text-white disabled:opacity-50"
      >
        I understand, continue
      </button>
    </Card>
  );
}

/** The notice again, folded; fetched only when opened. */
export function ReadNotice({ api }: { api: ApiClient }) {
  const [open, setOpen] = useState(false);
  const consent = useNotice(api, open);
  return (
    <details onToggle={(event) => setOpen(event.currentTarget.open)} className="mt-3 text-sm">
      <summary className="cursor-pointer text-slate-700 underline">Read the privacy notice</summary>
      {consent.data && <p className="mt-2 whitespace-pre-wrap text-slate-700">{consent.data.notice}</p>}
    </details>
  );
}
