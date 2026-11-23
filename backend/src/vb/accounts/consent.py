"""The capture notice (F1): what is captured, where it goes, what is kept, and what it's for.

A new version of the text gets a new NOTICE_VERSION, and learners accept again before their next capture.
"""

import uuid

from sqlalchemy.orm import Session

from vb.accounts import repository

NOTICE_VERSION = "capture-2026-11"

NOTICE = """\
What Virtual Brain captures, and what happens to it:

- Only the audio of the browser tab you choose, and only between Start and Stop. Nothing else on your computer,
  and never the web page itself.
- The audio is sent to your Virtual Brain server, turned into a text transcript, and then deleted. The audio is
  never kept, even when transcription fails.
- The transcript is kept, to make your questions and your Brain. It may contain other people's words, such as
  your instructor's.
- This is for your personal study only. Check that the course's terms allow you to record it for yourself.
"""


def has_accepted(session: Session, learner_id: uuid.UUID) -> bool:
    """Accepted the current notice (an older version doesn't count)."""
    return repository.consent_accepted_at(session, learner_id, NOTICE_VERSION) is not None
