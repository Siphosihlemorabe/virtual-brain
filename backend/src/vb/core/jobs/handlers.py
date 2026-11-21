"""The job kinds the worker knows how to run: kind name -> handler function.

A handler takes (payload, JobContext); see runner.py.
"""

from vb.agents.pipeline import process_segment_handler
from vb.core.jobs.runner import Handler

HANDLERS: dict[str, Handler] = {
    "process_segment": process_segment_handler(),  # a segment → concepts and reviewed questions (F4-F6)
}
