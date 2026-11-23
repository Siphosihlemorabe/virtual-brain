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

## M6: capture from a tab (F1-F3)

Setup: the backend with real transcription (`cd backend && uv sync --extra capture`, then run the worker with
`VB_TRANSCRIBER=faster_whisper`, and `VB_LLM_PROVIDER=claude_cli` for questions). Build the extension
(`cd frontend && npm run build -w @vb/extension`) and load `frontend/apps/extension/dist` in
`chrome://extensions` → Developer mode → Load unpacked.

- [ ] **Notice first (F1).** Open a lecture video in a tab, click the Virtual Brain icon: the side panel shows the
      notice and "I understand, and accept", and no Start button until you accept.
- [ ] **Stored (F1).** After accepting, `GET http://localhost:8000/v1/consent` shows `accepted: true` with a time.
- [ ] **Only after Start, only this tab (F2).** Nothing is captured before Start. After Start, the toolbar icon shows
      a red **REC** badge.
- [ ] **You still hear it (F2).** The lecture's sound keeps playing while it's captured.
- [ ] **Quiz me (F3).** Click Quiz me: the panel says "Segment from 0:00 sent…", and within a few minutes the web
      app shows a new segment preparing questions for that lecture.
- [ ] **Five-minute segments (F3).** Leave it running past 5 minutes: a segment is sent by itself.
- [ ] **Stop (F2).** Stop ends capture at once: the badge disappears, and the last stretch is sent.
- [ ] **Audio deleted (F3).** After a segment is transcribed, the folder `%TEMP%\vb-captures` doesn't keep its
      `.webm` file.
- [ ] **A failure is clear (F3).** Stop the backend, Quiz me: the panel says "Couldn't send a segment: …", and
      nothing else breaks once the backend is back.
