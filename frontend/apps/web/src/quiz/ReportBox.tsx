import { useMutation, useQuery } from "@tanstack/react-query";
import type { ApiClient, ItemReport } from "@vb/api-client";
import { useState } from "react";

// "This is wrong" (F20): the learner explains (optional), the Reviewer checks in the background, and the verdict
// appears here when it's ready.
export function ReportBox({
  api,
  itemId,
  onReported,
  pollMs = 2000,
}: {
  api: ApiClient;
  itemId: string;
  onReported: () => void;
  pollMs?: number; // how often to ask for the verdict; tests use a short interval
}) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const send = useMutation({
    mutationFn: async () =>
      (
        await api.POST("/v1/items/{item_id}/reports", {
          params: { path: { item_id: itemId } },
          body: { reason: reason.trim() || null },
        })
      ).data!,
    onSuccess: onReported,
  });
  const reportId = send.data?.id;
  const outcome = useQuery({
    queryKey: ["report", reportId],
    enabled: reportId !== undefined,
    queryFn: async () =>
      (await api.GET("/v1/reports/{report_id}", { params: { path: { report_id: reportId! } } })).data!,
    refetchInterval: (query) => (isDone(query.state.data) ? false : pollMs), // stop asking once there's a verdict
  });

  if (send.isSuccess) {
    const report = outcome.data ?? send.data;
    return <Verdict report={report} />;
  }
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-sm text-slate-500 underline">
        This is wrong
      </button>
    );
  }
  return (
    <div className="space-y-2 rounded-lg bg-slate-50 p-3">
      <label className="block text-sm">
        What's wrong with this question? (optional)
        <textarea
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          rows={2}
          className="mt-1 w-full rounded-lg border border-slate-300 p-2"
        />
      </label>
      <button
        type="button"
        onClick={() => send.mutate()}
        disabled={send.isPending}
        className="rounded-lg bg-slate-900 px-3 py-1 text-sm text-white disabled:opacity-50"
      >
        Send to the Reviewer
      </button>
    </div>
  );
}

function isDone(report: ItemReport | undefined): boolean {
  return report !== undefined && report.outcome !== "pending";
}

const MESSAGES: Record<ItemReport["outcome"], string> = {
  pending: "Thanks. The Reviewer is checking it against the lecture…",
  ai_wrong:
    "You were right: this question was wrong. It's been removed, and your answers to it won't count. Thank you.",
  learner_wrong: "The Reviewer checked: the question stands.",
  unclear: "The lecture doesn't settle it, so your answers to this question won't count.",
};

function Verdict({ report }: { report: ItemReport }) {
  return (
    <div className="space-y-1 rounded-lg bg-slate-50 p-3 text-sm" role="status">
      <p className="font-semibold">{MESSAGES[report.outcome]}</p>
      {report.reviewer_note && <p>{report.reviewer_note}</p>}
    </div>
  );
}
