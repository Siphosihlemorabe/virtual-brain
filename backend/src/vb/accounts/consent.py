"""The capture notice (F1): what is captured, where it goes, what is kept, and what it's for.

A new version of the text gets a new NOTICE_VERSION, and learners accept again before their next capture.
"""

import uuid

from sqlalchemy.orm import Session

from vb.accounts import repository

NOTICE_VERSION = "capture-2026-12b"  # 20 Dec: several tabs (F30); before: screenshots (F21, "capture-2026-12")

NOTICE = """\
What Virtual Brain captures, and what happens to it:

- Only the browser tab you choose, and only between Start and Stop: its sound, and its picture. Nothing else on
  your computer, and never the web page's content.
- If you choose several tabs, each tab is recorded only when you choose it (by clicking the Virtual Brain icon
  or pressing its shortcut on that tab). The app notices when you switch tabs, but never which page or site.
- The audio is sent to your Virtual Brain server, turned into a text transcript, and then deleted. The audio is
  never kept, even when transcription fails.
- A screenshot of the tab is taken whenever the screen changes (a new slide, code or a quiz), or when you press
  "Add screenshot". Screenshots are kept until you delete them. We never record or keep the video itself.
- The transcript and screenshots are kept, to make your questions and your Brain. They may contain other people's
  words or faces, such as your instructor's.
- This is for your personal study only. Check that the course's terms allow you to record it for yourself.
"""


def has_accepted(session: Session, learner_id: uuid.UUID) -> bool:
    """Accepted the current notice (an older version doesn't count)."""
    return repository.consent_accepted_at(session, learner_id, NOTICE_VERSION) is not None
