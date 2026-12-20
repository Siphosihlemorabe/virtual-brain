import type { Goal } from "@vb/api-client";

export type { Goal };
export type Reason = Goal["reason"];
export type Level = Goal["level"];

export const LEVELS: Record<Level, string> = { new: "new to it", some: "some experience", experienced: "experienced" };

export const EMPTY_GOAL: Goal = { topic: "", reason: "certificate", target_date: null, level: "new" };

// What you're studying and why (F27, research §12.6): asked once, simply. It shapes the questions and the review
// order, never marking or the Brain. The exam outline is chosen by the caller, since it only applies at creation.
export function GoalFields({ goal, onChange }: { goal: Goal; onChange: (goal: Goal) => void }) {
  const set = (change: Partial<Goal>) => onChange({ ...goal, ...change });
  return (
    <div className="space-y-2">
      <label className="block">
        What are you learning?
        <input
          value={goal.topic}
          onChange={(e) => set({ topic: e.target.value })}
          required
          placeholder="AWS Cloud Practitioner, Python for data analysis, …"
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
        />
      </label>
      <fieldset>
        <legend>Why?</legend>
        {(["certificate", "skill"] as const).map((reason) => (
          <label key={reason} className="mr-4 inline-flex items-center gap-1">
            <input type="radio" checked={goal.reason === reason} onChange={() => set({ reason })} />
            {reason === "certificate" ? "A certificate" : "A skill"}
          </label>
        ))}
      </fieldset>
      <label className="block">
        {goal.reason === "certificate" ? "Exam date (optional)" : "Deadline (optional)"}
        <input
          type="date"
          value={goal.target_date ?? ""}
          onChange={(e) => set({ target_date: e.target.value || null })}
          className="mt-1 block rounded-lg border border-slate-300 px-3 py-2"
        />
      </label>
      <label className="block">
        Where are you starting?
        <select
          value={goal.level}
          onChange={(e) => set({ level: e.target.value as Level })}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
        >
          {(Object.keys(LEVELS) as Level[]).map((level) => (
            <option key={level} value={level}>
              {LEVELS[level]}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}

/** "Certificate · new to it · 42 days to go", "Skill · some experience". */
export function describeGoal(goal: Goal, daysLeft: number | null | undefined): string {
  const reason = goal.reason === "certificate" ? "Certificate" : "Skill";
  const days = daysLeft === null || daysLeft === undefined ? "" : ` · ${daysLeft} days to go`;
  return `${reason} · ${LEVELS[goal.level]}${days}`;
}
