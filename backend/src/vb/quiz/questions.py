"""A question as the learner sees it before answering (F7), shared by the lecture quiz and reviews (F12)."""

import random

from vb.quiz.schemas import Item, QuizOption, QuizQuestion


def as_quiz_question(item: Item) -> QuizQuestion:
    """No key, no quote; the options in a fresh random order, each keeping its own number.

    Shuffling every time stops the learner from learning a position ("it's usually B") instead of the idea, and
    hides any position habit of the Tutor. The option's own number is what an answer sends back.
    """
    options = [QuizOption(index=i, text=text) for i, text in enumerate(item.options)]
    random.shuffle(options)
    return QuizQuestion(item_id=item.id, question=item.question, options=options, spot_error=item.planted is not None)
