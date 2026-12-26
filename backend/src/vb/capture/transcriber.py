"""Turning captured audio into timestamped lines (F3). A port with two adapters (architecture: ports and adapters).

- FakeTranscriber: for tests; returns the lines it's given, or fails on purpose.
- FasterWhisperTranscriber: local Whisper on the CPU (tools/validation/transcribe.py measured 13 min of audio in
  about 1m42s). An optional dependency (`uv sync --extra capture`), imported only when used, so the rest of the
  app and CI don't need it. Amazon Transcribe isn't used: Paid plan only, and batch-only in eu-north-1.
"""

from pathlib import Path
from typing import Any, Protocol

from vb.core.config import Settings
from vb.courses.transcripts import Cue

# Helps Whisper spell AWS words right (from the self-test helper).
AWS_TERMS = (
    "AWS, Amazon Web Services, S3, EC2, IAM, VPC, Lambda, CloudFront, RDS, Aurora, DynamoDB, CloudWatch, CloudTrail, "
    "Route 53, EBS, EFS, Glacier, ELB, Auto Scaling, KMS, Shield, WAF, Trusted Advisor, Cost Explorer, "
    "Organizations, availability zone, region, edge location."
)


class TranscriptionError(Exception):
    """The audio could not be turned into text; the message is shown to the learner."""


class Transcriber(Protocol):
    name: str  # stored on the segment (segment.transcriber), for quality tracking

    def transcribe(self, audio: Path) -> list[Cue]:
        """Timestamped lines, times in seconds from the start of this audio. Empty for silence."""
        ...


class FakeTranscriber:
    name = "fake"

    def __init__(self, lines: list[Cue] | None = None, error: str | None = None) -> None:
        self.lines, self.error = lines or [], error

    def transcribe(self, audio: Path) -> list[Cue]:
        if self.error:
            raise TranscriptionError(self.error)
        return list(self.lines)


class FasterWhisperTranscriber:
    def __init__(self, model: str = "small") -> None:
        self.model_name = model
        self.name = f"faster-whisper/{model}"
        self._model: Any = None  # loaded on first use, then kept (faster-whisper has no type hints)

    def transcribe(self, audio: Path) -> list[Cue]:
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found,import-untyped,unused-ignore]  # installed or not
        except ImportError as e:
            raise TranscriptionError("faster-whisper is not installed (run: uv sync --extra capture)") from e
        if self._model is None:
            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
        segments, _ = self._model.transcribe(str(audio), vad_filter=True, initial_prompt=AWS_TERMS)
        return [Cue(float(s.start), float(s.end), s.text.strip()) for s in segments if s.text.strip()]


def transcriber_from_settings(settings: Settings) -> Transcriber:
    if settings.transcriber == "faster_whisper":
        return FasterWhisperTranscriber(settings.whisper_model)
    return FakeTranscriber()
