"""Confusions (F11, slice-1-design §8.4, research §3.4): which ideas the learner mixes up.

The Tutor tags each wrong option with the concept it describes (M2b). Choosing that option while answering about
concept A is evidence of confusing A with it. Pure functions.
"""

import uuid
from collections.abc import Sequence

from vb.learning.calibration import CONFIRMED_AT

__all__ = ["CONFIRMED_AT", "confused_with", "is_confirmed"]


def confused_with(
    concept: uuid.UUID, option_concepts: Sequence[uuid.UUID | None], chosen_index: int, key_index: int
) -> uuid.UUID | None:
    """The other concept this answer confused with `concept`, if any."""
    if chosen_index == key_index or not 0 <= chosen_index < len(option_concepts):
        return None
    other = option_concepts[chosen_index]
    return other if other is not None and other != concept else None


def is_confirmed(count: int) -> bool:
    """A confusion acts (interleaved practice, F12) only after it is seen twice."""
    return count >= CONFIRMED_AT
