import type { BrainNode, BrainSummary } from "@vb/api-client";
import { useEffect, useRef, useState } from "react";

import { colourFor, describeNode } from "./encoding";
import { drawBrain } from "./scene";

export function prefersReducedMotion(): boolean {
  return typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

// The 3D brain (F14). Optional: everything in it is also in the plain list, and every concept is also a button
// below it, so a click (or the keyboard, or a browser without WebGL) shows the same information.
export default function Brain3D({ summary }: { summary: BrainSummary }) {
  const mount = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<BrainNode | null>(null);
  const [noWebGl, setNoWebGl] = useState(false);

  useEffect(() => {
    if (!mount.current) return;
    try {
      return drawBrain(mount.current, summary, prefersReducedMotion(), setSelected);
    } catch {
      setNoWebGl(true); // e.g. no graphics support: the list below still works
      return undefined;
    }
  }, [summary]);

  return (
    <div>
      <div ref={mount} aria-hidden="true" />
      {noWebGl && <p className="text-sm text-slate-500">The 3D view needs WebGL; the list shows the same.</p>}
      <ul className="mt-2 flex flex-wrap gap-2" aria-label="Concepts">
        {summary.concepts.map((node) => (
          <li key={node.id}>
            <button
              type="button"
              onClick={() => setSelected(node)}
              className="flex items-center gap-1 rounded-full border border-slate-300 px-2 py-0.5 text-xs"
            >
              <span className="inline-block h-2 w-2 rounded-full" style={{ background: colourFor(node.p_mastery) }} />
              {node.name}
            </button>
          </li>
        ))}
      </ul>
      {selected && (
        <div className="mt-2 rounded-lg bg-slate-50 p-3 text-sm" role="status">
          {describeNode(selected).map((line, i) => (
            <p key={i} className={i === 0 ? "font-semibold" : ""}>
              {line}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
