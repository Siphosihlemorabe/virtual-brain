# Manual checklist

Things automated tests can't reach: real graphics, real Chrome extension permissions, real audio. Run these by
hand before calling a milestone done in the browser. Each line says what to do and what you should see.

Start everything with `uv run tools/dev.py` (needs Docker for the database), or the API, worker and web app
separately on a throwaway SQLite database.

## M5c: the 3D brain (F14)

- [ ] **Shows real data.** With a course that has answered concepts, open the web app: "Your Brain" shows the
      list first, then the 3D brain. Answered concepts are coloured (grey → violet with mastery); never-answered
      ones are grey and dim.
- [ ] **Glow dims as you forget.** Note a concept's glow, then look again a day or more later: it is dimmer
      (lower "Would recall today").
- [ ] **Due pulses.** A concept listed under "Due now" pulses gently.
- [ ] **Overconfident ring.** A concept under "Overconfident" has an amber ring.
- [ ] **Lines.** Prerequisite links are solid grey lines; confirmed confusions are dashed amber lines.
- [ ] **Click.** Clicking a node shows its details (Learned, Would recall today, Due now…), the same as clicking
      its name in the row of buttons below.
- [ ] **Reduced motion.** Turn on Windows' "Show animations" off (Settings → Accessibility → Visual effects),
      reload: the brain doesn't rotate and nothing pulses.
- [ ] **No WebGL.** In a browser with WebGL off, the page says "The 3D view needs WebGL…" and the list and buttons
      still work.
