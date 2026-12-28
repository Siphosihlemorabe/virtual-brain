# Manual checklist

Things automated tests can't reach: real graphics, real Chrome extension permissions, real audio. Run these by
hand before calling a milestone done in the browser. Each line says what to do and what you should see.

Start everything with `uv run tools/dev.py` (needs Docker for the database), or the API, worker and web app
separately on a throwaway SQLite database.

## M5c: the 3D brain (F14)

- [x] **Shows real data.** With a course that has answered concepts, open the web app: "Your Brain" shows the
      list first, then the 3D brain. Answered concepts are coloured (grey → violet with mastery); never-answered
      ones are grey and dim.
- [x] **Glow dims as you forget.** Note a concept's glow, then look again a day or more later: it is dimmer
      (lower "Would recall today").
- [ ] **Due pulses.** A concept listed under "Due now" pulses gently.
- [x] **Overconfident ring.** A concept under "Overconfident" has an amber ring.
- [x] **Lines.** Prerequisite links are solid grey lines; confirmed confusions are dashed amber lines.
- [x] **Click.** Clicking a node shows its details (Learned, Would recall today, Due now…), the same as clicking
      its name in the row of buttons below.
- [x] **Reduced motion.** Turn Windows' "Animation effects" off (Settings → Accessibility → Visual effects),
      reload: the brain doesn't rotate and nothing pulses.
- [x] **No WebGL.** In a browser with WebGL off, the page says "The 3D view needs WebGL…" and the list and buttons
      still work.

## M6: capture from a tab (F1-F3)

Setup: the backend with real transcription (`cd backend && uv sync --extra capture`, then run the worker with
`VB_TRANSCRIBER=faster_whisper`, and `VB_LLM_PROVIDER=claude_cli` for questions). Build the extension
(`cd frontend && npm run build -w @vb/extension`) and load `frontend/apps/extension/dist` in
`chrome://extensions` → Developer mode → Load unpacked. To use an API that isn't on this computer, first put
`VITE_API_URL=https://…` and `VITE_WEB_URL=https://…` in `frontend/apps/extension/.env.local`, then build.

- [ ] **Only our API (F2, D1).** In `chrome://extensions` → Virtual Brain → Details → Site access, the only site
      listed is the API's (`localhost:8000`, or the `VITE_API_URL` you built with). The service worker shows no
      errors.

- [ ] **Notice first (F1).** Open a lecture video in a tab, click the Virtual Brain icon: the side panel shows the
      notice and "I understand, and accept", and no Start button until you accept.
- [ ] **Stored (F1).** After accepting, `GET http://localhost:8000/v1/consent` shows `accepted: true` with a time.
- [ ] **Only after Start, only this tab (F2).** Nothing is captured before Start. After Start, the toolbar icon shows
      a red **REC** badge.
- [ ] **Refused tab is explained (F2).** Open the panel on one tab, switch to another tab and press Start: the panel
      says "Click the Virtual Brain icon while you're on the lecture's tab, then press Start." Click the icon on
      that tab and press Start: it captures.
- [ ] **You still hear it (F2).** The lecture's sound keeps playing while it's captured.
- [ ] **Quiz me (F3).** Click Quiz me: the panel says "Segment from 0:00 sent…", and within a few minutes the web
      app shows a new segment preparing questions for that lecture.
- [ ] **Silence is explained (F3).** Start with the video paused, wait 20 s, Quiz me: after "sent: transcribing…", the panel says "no speech was heard, so there are no questions. Was the video playing?"
- [ ] **Five-minute segments (F3).** Leave it running past 5 minutes: a segment is sent by itself.
- [ ] **Stop (F2).** Stop ends capture at once: the badge disappears, and the last stretch is sent.
- [ ] **Audio deleted (F3).** After a segment is transcribed, the folder `%TEMP%\vb-captures` doesn't keep its
      `.webm` file.
- [ ] **A failure is clear (F3).** Stop the backend, Quiz me: the panel says "Couldn't send a segment: …", and
      nothing else breaks once the backend is back.

## M8b: screenshots from the tab (F21)

Setup: as M6, with the backend restarted after M8a (migrations to `0030`), and the extension rebuilt and reloaded.

- [ ] **New notice (F1).** The side panel shows the notice again, now mentioning screenshots and "We never record or
      keep the video itself"; Start appears only after accepting.
- [ ] **A new slide is kept (F21).** Capture a lecture with slides: "Screenshots kept: N" goes up shortly after each
      new slide, and `GET /v1/lectures/<id>/screenshots` lists them with their times.
- [ ] **A still or busy screen isn't (F21).** On a slide that stays put, or a full-screen talking head, the count
      doesn't climb. Note how many were kept per 5 minutes, and on what (tuning for M7).
- [ ] **Add screenshot (F21).** The button keeps the current picture at once, and the same picture isn't kept again
      automatically.
- [ ] **Never the video (F21).** `data/screenshots/` holds only `.webp` images; `%TEMP%\vb-captures` only ever holds
      `.webm` audio, and only until it is transcribed.
- [ ] **Still light (F21).** Task Manager: Chrome's "Virtual Brain" offscreen process stays reasonable while
      capturing (note its memory).

## M8c: questions from screenshots (F21)

Setup: as M8b, with `VB_LLM_PROVIDER=claude_cli` (the CLI reads images; checked 19 Dec with a test slide).

- [ ] **The Tutor sees the slides.** After a segment with slides, the agent log says "N screenshot(s) of this
      segment shown to the Tutor".
- [ ] **An image question is fair.** If a question rests on a slide, answering it shows that slide under the
      feedback, with "Text on the screenshot: …", and the slide really shows the answer.
- [ ] **Its rewatch time is right.** "Rewatch" points at the moment the slide was on screen.
- [ ] **Reporting it works.** "This is wrong" on an image question gets a verdict that talks about the slide, not
      "the quote was not found".

## M8d: screenshots in the web app (F21)

- [ ] **They're listed.** Choose a captured lecture in the web app: "Screenshots" shows each one with its time
      ("added by you" for Add screenshot).
- [ ] **Delete asks first, then deletes.** Delete → "Yes, delete it": the screenshot disappears, and its `.webp`
      file is gone from `data/screenshots/`. Cancel leaves it.

## M9: course quizzes (F25)

- [ ] **Screenshots are read.** After capturing, each screenshot in the web app shows "Seen as: …" within a few
      minutes (the worker reads them one by one).
- [ ] **Label 50.** Use "Really is" on at least 50 screenshots from your course, including every quiz you met.
      The panel then says "Enough to decide on course-quiz answers", with quizzes found, missed and false. Write
      the numbers in `docs/evaluation/` and decide whether to switch on `VB_COURSE_QUIZ_ATTEMPTS=true`.
- [ ] **When on: the panel asks.** After a course quiz, the side panel shows its question and "Right first try, no
      hint" / "Wrong first try" / "Used a hint, retried, or skipped". The first two change the Brain; the third
      doesn't; ignoring it changes nothing.

## F26: what is happening, live

- [ ] **The feed follows a segment.** Quiz me: the panel shows "sent: transcribing…", then "transcribed: questions
      are on their way", then "N questions ready." with "Open the quiz", which opens the web app at that lecture.
- [ ] **Screenshots are explained.** After new slides, the feed says "Screenshot at m:ss: a slide." (or a quiz, a
      coding exercise).
- [ ] **Questions don't wait for slides.** With many screenshots queued, a segment's questions still arrive within a
      few minutes (the worker transcribes and writes questions first).
- [ ] **The web app shows parts too.** While a part is being transcribed, the lecture's Questions card says "Part
      from m:ss: transcribing…"; a silent part says "no speech was heard".

## F27: the learner's goal

- [ ] **A new course asks the goal.** What you're learning, why (a certificate or a skill), a date, where you start;
      a certificate shows the exam outlines, and "Not listed" says the course works without one.
- [ ] **The course shows it.** The course list says e.g. "Certificate · new to it · 42 days to go".
- [ ] **Questions fit the goal.** On a certificate course, new questions read like exam scenarios ("A company
      wants… which service…"); on a skill course, they ask how to use what was taught.
- [ ] **Change goal** on the chosen course saves; questions already written stay the same.

## F28: does it fit the course?

- [ ] **The judge runs.** Once a course has 10 concepts, record a new lecture: after its first questions, the web app's
      lecture shows "Fits this course." or "May not fit this course: <reason>".
- [ ] **Label 20.** Use "Belongs here?" on at least 20 captured lectures, including a few that really are another
      subject. The line under the lectures then counts false alarms and misses; write them in `docs/evaluation/` and
      decide whether to set `VB_COURSE_FIT_QUESTIONS=true`.
- [ ] **When on: the panel asks and moves.** Record a lecture of another subject: after its first questions the side
      panel asks "This looks different from <course>…". "Move it" moves it (it appears under the other course with its
      questions and your answers); "Keep it here" stops the question.

## F29: notes and the study library

- [ ] **Quiz me on this note.** On a note that mentions something the course teaches: "Writing questions from your note…", then a quiz; feedback says "From your note:". The questions don't appear in the lecture's own quiz, but do come back in reviews.
- [ ] **The library.** Under "Library", each exam domain starts with "Test yourself (N questions)", then its concepts with how much is learned, a passage with lecture and time, slides and notes. Test yourself starts a quiz on that domain.
- [ ] **Search.** Search a word said in a lecture, one in a note and one on a slide (slides read after this change): each result says Transcript, Note or Slide, with lecture and time.
- [ ] **Notes.** In the web app, write a note with a lecture chosen (at 1:05) and one without: the list shows
      "<lecture> · 1:05" and "Whole course"; edit one; delete one (it asks first).

## F31: explain my mistake

- [ ] **A wrong answer explains itself.** Answer a question wrong on purpose: under the feedback, "Explaining…",
      then 2-4 sentences on why your choice is wrong and the answer right (it can take a minute on this laptop).
- [ ] **True to the lecture.** Does it say anything the quote below it doesn't? If so, report the question with
      "This is wrong" and note it here.
- [ ] **Once only.** Answer the same question wrong the same way later (e.g. in reviews): the explanation appears at
      once (it was kept).
- [ ] **A right answer** shows no explanation.

## F26 (added 28 Dec): what happens next

- [ ] **The countdown.** Press Start: the panel says "First questions in 5:00, or press Quiz me to get them now",
      and counts down every second.
- [ ] **Quiz me.** Press it: "Sending this part now: its questions come next", then "Next questions in 5:00".
- [ ] **After Stop.** "Stopped. Sending the last part…", then "Stopped. Turning what you heard into questions…",
      then "All done: N questions ready. Open the quiz" (it can take several minutes on this laptop). Write down how
      long it took.

## F22: the privacy notice

- [ ] **Web app, first.** Open the web app: only "Before you start: your privacy" shows, with the sections What is
      captured, Where it is stored, Who sees it, How long it is kept, How to delete it. "I understand, continue"
      opens the app.
- [ ] **Side panel, same notice.** Having accepted in the web app, the side panel doesn't ask again (one version,
      one acceptance).
- [ ] **Read it again.** Sidebar, "Your data" → "Read the privacy notice" shows the same text.
- [ ] **True?** Read it once as a stranger would. Anything that isn't true of how you run it (e.g. you switched
      the AI to the fake provider, or moved the server) means the text and its version must change.

## F19: spot the error

Setup: the worker running (`uv run tools/dev.py`), and a course where you have answered some questions right.

- [ ] **Asked for, not pushed.** Study tab: a "Spot the error" card explains the round; nothing happens until you
      press "Make a round". Then "Preparing a round…", and within a minute or two the round appears.
- [ ] **Labelled.** Its title is "Spot the error · question 1 of N"; each statement says one thing in it is wrong.
      The lecture's quiz and the reviews never show these statements.
- [ ] **Confidence first, then the fix.** After answering, it says "It said …; the lecture says …", the quote, and
      "Rewatch m:ss".
- [ ] **Only what you know.** A brand-new course with no right answers: "No round this time…".
- [ ] **Agent log.** The worker's log shows each statement "live" or "dropped" with the Reviewer's reason. Write down
      how many were dropped, and whether any live statement was unfair (wrong, or the quote didn't settle it): report
      it with "This is wrong".

## F16: delete my data

Do this last, or with a learner you don't mind losing: it deletes everything.

- [ ] **Asks first.** Web app sidebar, "Your data" → "Delete all my data": a red box says it can't be undone;
      "Delete everything" stays greyed out until you type `delete`. "Cancel" closes it.
- [ ] **Deletes and says so.** Type `delete`, confirm: "Deleted 2 courses, 5 lectures, … and your Brain." The course
      list is empty; the page is back at "Start here".
- [ ] **The pictures go too.** The screenshot folder (`VB_SCREENSHOT_DIR`, or `data/screenshots` in the repo)
      has none of your screenshots left.
- [ ] **A fresh start works.** Create a course and record a lecture again: the notice is asked again (consent was
      deleted) and everything works.

## F30: studying across tabs

Setup: reload the extension (the notice changed: accept it again). Open the lecture in one tab and, say, the AWS
documentation in another.

- [ ] **One tab (default).** Start, switch tabs: nothing is asked; the first tab keeps recording.
- [ ] **Several tabs.** Choose "Several tabs", Start on tab 1, switch to tab 2: the panel says "Record this tab too?
      Click the Virtual Brain icon or press Alt+Shift+V." Press Alt+Shift+V: "Now recording this tab…"; the web app
      shows a second lecture "… · tab 2" in the course.
- [ ] **Resume.** Switch back to tab 1 and press the shortcut: it resumes; its next segment starts where it was
      paused (e.g. "Segment from 4:12"), not at 0:00.
- [ ] **Ignoring it.** Switch tabs and do nothing: nothing new is recorded; the current tab keeps recording.
- [ ] **Still no pages read.** `chrome://extensions` → Details: no "Read your browsing history" or tabs access.
- [ ] **Two at once? (the spec's test).** Try to record both tabs at the same time (a quick code change: don't pause
      in `offscreen.ts` `start`). Write down whether Chrome allows it, in `docs/evaluation/`; if it does, true
      two-tab recording can be built.

## Results, 27 November (run by Claude on a throwaway SQLite database)

Two demo lectures (regions, VPC) through the real agents (`claude_cli`), 18 live questions, 19 answers through the
web app's quiz plus 2 through the API, then the memory dates moved back 3 days in the throwaway database.

- **M5c, ticked above.** Glow: "Would recall today" fell from 100% to 83%, and AWS Direct Connect (0.40) is
  visibly greyer; 0.66 and 0.95 are hard to tell apart at this size. Reduced motion and no WebGL were
  **simulated in the page** (the real `Brain3D` rendered with `matchMedia` and `getContext` replaced), not set in
  Windows or Chrome. The brain only reads reduced motion when it first draws, so changing the setting needs a
  reload (as the line says).
- **Due pulses: not confirmed.** The node is small and rotating; couldn't see a pulse with certainty.
- **Seen in passing:** a large empty band above the 3D brain, and the brain is drawn small. A node's details don't
  mention its confusion (the list above does).
- **M6, backend only.** The extension wasn't loaded (it needs `chrome://extensions` and a click on its icon, which
  automation can't do). Through the API: consent is stored with a time; a 24-second spoken clip was transcribed
  word for word by faster-whisper with times offset by `start_s`, became segment 4 ("Preparing questions…", then 1
  question, cited at 10:11–10:19), and its audio file was deleted.
- **Bugs found and fixed:** the API answered before saving, so a failed save looked like success (consent
  "accepted" but not stored; an upload accepted but its audio left on disk). See the learning guide, "Fix: save
  before answering".
- **Open:** while the worker waits for the language model it keeps its database transaction open; on SQLite that
  locks every save in the API for 30-90 s. Imported segments can overlap in time (segment 1 ends 5:10, segment 2
  starts 3:50) when a timed block is split.
