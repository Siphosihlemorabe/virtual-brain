"""The privacy notice (F1, F22): what is captured, where it is stored, who sees it, how long it is kept, and how to
delete it. Shown before first use, in the side panel and the web app.

A new version of the text gets a new NOTICE_VERSION, and learners accept again before they go on. Change the text
(and the version) before anything it describes changes: e.g. before the server moves online.
"""

import uuid

from sqlalchemy.orm import Session

from vb.accounts import repository

# 26 Dec: the full privacy notice (F22). Before: "capture-2026-12b" (several tabs, F30), "capture-2026-12"
# (screenshots, F21), "capture-2026-11" (audio only).
NOTICE_VERSION = "privacy-2026-12"

NOTICE = """What is captured
- Only the browser tab you choose, and only between Start and Stop: its sound, and its picture. Nothing else on
  your computer, and never the web page's content.
- If you choose several tabs, each tab is recorded only when you choose it (by clicking the Virtual Brain icon
  or pressing its shortcut on that tab). The app notices when you switch tabs, but never which page or site.
- A screenshot of the tab is taken whenever the screen changes (a new slide, code or a quiz), or when you press
  "Add screenshot". We never record or keep the video itself.
- What you type: your courses and goals, your answers and how sure you were, your notes, and any transcript you
  import.

Where it is stored
- On your Virtual Brain server. For now that runs on your own computer, in its database and folders. If it ever
  moves online, it will be Amazon Web Services in Stockholm, Sweden (eu-north-1), and this notice will change
  first, so you can decide again.

Who sees it
- Only you. It is never sold, never used for advertising and never shared with other learners or tutors.
- The tab's sound is turned into text on your Virtual Brain server; no outside service hears it.
- To find the ideas in a lecture and write and check your questions, the transcript text, screenshots and your
  notes are sent to Anthropic, the company that makes the Claude AI model, in the United States. Anthropic handles
  them under its own terms and privacy policy.
- Transcripts and screenshots may contain other people's words or faces, such as your instructor's.

How long it is kept
- The audio is deleted as soon as it is turned into a transcript, even when that fails. It is never kept.
- Transcripts, screenshots, questions, your answers, your Brain and your notes are kept until you delete them.
- A record that each AI request happened (its cost and timing, not your material) is kept to watch costs.

How to delete it
- A screenshot or a note on its own: its Delete button.
- Everything: "Delete all my data" in the web app (under "Your data"). It removes all of the above, including
  the screenshot images, and can't be undone.

This is for your personal study only. Check that the course's terms allow you to record it for yourself.
"""


def has_accepted(session: Session, learner_id: uuid.UUID) -> bool:
    """Accepted the current notice (an older version doesn't count)."""
    return repository.consent_accepted_at(session, learner_id, NOTICE_VERSION) is not None
