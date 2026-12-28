"""The job kinds the worker knows how to run: kind name -> handler function.

A handler takes (payload, JobContext); see runner.py.
"""

from vb.agents.dispute import review_report_handler
from vb.agents.explain import explain_mistake_handler
from vb.agents.note_questions import note_questions_handler
from vb.agents.pipeline import process_segment_handler
from vb.agents.screen_reader import read_screenshot_handler
from vb.agents.spot_error import spot_the_error_handler
from vb.capture.transcribe import transcribe_capture_handler
from vb.core.jobs.runner import Handler

HANDLERS: dict[str, Handler] = {
    "process_segment": process_segment_handler(),  # a segment → concepts and reviewed questions (F4-F6)
    "review_report": review_report_handler(),  # "This is wrong" → the Reviewer's verdict (F20)
    "transcribe_capture": transcribe_capture_handler(),  # tab audio → a segment, audio deleted (F3)
    "note_questions": note_questions_handler(),  # a learner's note → questions citing it (F29)
    "read_screenshot": read_screenshot_handler(),  # a screenshot → its kind, and a course quiz if it is one (F25)
    "explain_mistake": explain_mistake_handler(),  # a wrong answer → why, checked against the quote (F31)
    "spot_the_error": spot_the_error_handler(),  # concepts you know → a "Spot the error" round (F19)
}
