// The offscreen recorder (F2, F3): a hidden extension page, because a service worker can't record audio (MV3).
// It records the chosen tab, plays the sound back so you still hear the lecture, closes a segment every
// SEGMENT_SECONDS or on "Quiz me", and uploads each one. Nothing is stored here: each segment's audio goes to the
// API, which deletes it once transcribed.
import { CaptureClock, uploadSegment } from "./capture/session";
import type { FromOffscreen, ToOffscreen } from "./messages";

let stream: MediaStream | null = null;
let playback: AudioContext | null = null;
let recorder: MediaRecorder | null = null;
let chunks: Blob[] = [];
let timer: number | undefined;
let lectureId = "";
let apiUrl = "";
const clock = new CaptureClock(() => Date.now());

function send(message: FromOffscreen): void {
  chrome.runtime.sendMessage(message).catch(() => undefined); // the side panel may be closed: that's fine
}

async function start(streamId: string, lecture: string, api: string): Promise<void> {
  lectureId = lecture;
  apiUrl = api;
  // Chrome's way to turn a tab-capture stream id into audio (only the tab the learner chose, after Start).
  const constraints = { audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: streamId } } };
  stream = await navigator.mediaDevices.getUserMedia(constraints as MediaStreamConstraints);
  playback = new AudioContext(); // capturing a tab mutes it; playing it back keeps the lecture audible
  playback.createMediaStreamSource(stream).connect(playback.destination);
  clock.start();
  record();
  timer = window.setInterval(() => {
    if (clock.shouldClose()) closeSegment(false);
  }, 1000);
}

function record(): void {
  chunks = [];
  recorder = new MediaRecorder(stream!, { mimeType: "audio/webm;codecs=opus" });
  recorder.ondataavailable = (event) => chunks.push(event.data);
  recorder.start();
}

function closeSegment(last: boolean): void {
  if (!recorder) return;
  const { startS } = clock.closeSegment();
  const finished = recorder;
  finished.onstop = () => {
    const audio = new Blob(chunks, { type: "audio/webm" });
    uploadSegment(fetch, apiUrl, lectureId, audio, startS)
      .then((capture) => send({ type: "uploaded", captureId: capture.id, startS }))
      .catch((error: unknown) => send({ type: "upload-failed", error: String(error) }))
      .finally(() => {
        if (last) send({ type: "stopped" });
      });
  };
  finished.stop();
  if (!last) record();
}

function stop(): void {
  window.clearInterval(timer);
  closeSegment(true);
  stream?.getTracks().forEach((track) => track.stop());
  void playback?.close();
  recorder = null;
}

chrome.runtime.onMessage.addListener((message: ToOffscreen) => {
  if (message.target !== "offscreen") return;
  if (message.type === "start") void start(message.streamId, message.lectureId, message.apiUrl);
  if (message.type === "close-segment") closeSegment(false);
  if (message.type === "stop") stop();
});
