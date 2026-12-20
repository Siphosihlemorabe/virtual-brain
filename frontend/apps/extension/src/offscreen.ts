// The offscreen recorder (F2, F3, F21, F30): a hidden extension page, because a service worker can't record (MV3).
// It records the chosen tab's audio, plays the sound back so you still hear the lecture, closes a segment every
// SEGMENT_SECONDS or on "Quiz me", and uploads each one. Nothing is stored here: each segment's audio goes to the
// API, which deletes it once transcribed.
// It also looks at the tab's picture once a second and uploads a screenshot when the screen has changed (or on
// "Add screenshot"). Only the audio is recorded: the video itself is never recorded or kept (F21).
// In several-tabs mode (F30), starting another tab pauses the current one (its last stretch is sent) and records the
// new one; a paused tab resumes its own lecture, its time continuing where it stopped.
import { ScreenWatcher, thumbnail } from "./capture/frames";
import {
  CaptureClock,
  followCapture,
  followQuestions,
  followReading,
  uploadScreenshot,
  uploadSegment,
} from "./capture/session";
import type { FromOffscreen, ToOffscreen } from "./messages";

const SHOT_LONG_EDGE = 1568; // the largest picture the model reads without shrinking it (research §11.5)
const LOOK_WIDTH = 192; // the picture is looked at this small: enough for the change check, and cheap
const LOOK_HEIGHT = 108;

/** One tab being recorded, and everything that belongs to it. */
type Recording = {
  lectureId: string;
  stream: MediaStream;
  playback: AudioContext;
  video: HTMLVideoElement;
  recorder: MediaRecorder | null;
  clock: CaptureClock;
  watcher: ScreenWatcher;
};

let current: Recording | null = null;
let timer: number | undefined;
let apiUrl = "";
const look = new OffscreenCanvas(LOOK_WIDTH, LOOK_HEIGHT);
// Each recorder keeps its own pieces of audio, so a segment never picks up another recorder's (found in F30 review).
const pieces = new WeakMap<MediaRecorder, Blob[]>();

function send(message: FromOffscreen): void {
  chrome.runtime.sendMessage(message).catch(() => undefined); // the side panel may be closed: that's fine
}

async function start(streamId: string, lectureId: string, api: string, offsetS: number): Promise<void> {
  apiUrl = api;
  if (current) pause(); // several tabs (F30): the tab chosen last is recorded, the other paused
  // Chrome's way to turn a tab-capture stream id into the tab's sound and picture (only the tab the learner
  // chose). Two pictures a second is plenty for spotting a new slide.
  const tab = { chromeMediaSource: "tab", chromeMediaSourceId: streamId };
  const constraints = {
    audio: { mandatory: tab },
    video: { mandatory: { ...tab, maxWidth: 1920, maxHeight: 1080, maxFrameRate: 2 } },
  };
  const stream = await navigator.mediaDevices.getUserMedia(constraints as MediaStreamConstraints);
  const playback = new AudioContext(); // capturing a tab mutes it; playing it back keeps the lecture audible
  playback.createMediaStreamSource(new MediaStream(stream.getAudioTracks())).connect(playback.destination);
  const video = document.createElement("video"); // shows the tab's picture inside this hidden page, to look at
  video.muted = true;
  video.srcObject = new MediaStream(stream.getVideoTracks());
  await video.play();
  const clock = new CaptureClock(() => Date.now());
  clock.start(offsetS * 1000); // a resumed tab continues its lecture's time
  current = { lectureId, stream, playback, video, recorder: null, clock, watcher: new ScreenWatcher() };
  record(current);
  timer ??= window.setInterval(tick, 1000);
}

function tick(): void {
  if (!current) return;
  if (current.clock.shouldClose()) closeSegment(current, false);
  watchScreen(current);
}

function record(recording: Recording): void {
  const audio = new MediaStream(recording.stream.getAudioTracks()); // audio tracks only: never video
  const recorder = new MediaRecorder(audio, { mimeType: "audio/webm;codecs=opus" });
  const own: Blob[] = [];
  recorder.ondataavailable = (event) => own.push(event.data);
  pieces.set(recorder, own);
  recorder.start();
  recording.recorder = recorder;
}

function closeSegment(recording: Recording, last: boolean): void {
  const finished = recording.recorder;
  if (!finished) return;
  const lectureId = recording.lectureId; // taken now: another tab's recording may have started by upload time
  const { startS } = recording.clock.closeSegment();
  finished.onstop = () => {
    const audio = new Blob(pieces.get(finished) ?? [], { type: "audio/webm" });
    uploadSegment(fetch, apiUrl, lectureId, audio, startS)
      .then((capture) => {
        send({ type: "uploaded", captureId: capture.id, startS });
        return follow(capture.id, startS, lectureId); // the last segment is followed too, before this page may close
      })
      .catch((error: unknown) => send({ type: "upload-failed", error: String(error) }))
      .finally(() => {
        if (last && current === null) send({ type: "stopped" }); // not if a recording is still going
      });
  };
  finished.stop();
  recording.recorder = null;
  if (!last) record(recording);
}

/** Tells the panel what became of a segment: speech (questions coming), silence, or a failed transcription; then,
 * once the agents are done, how many questions are ready (F26). */
async function follow(captureId: string, startS: number, lectureId: string): Promise<void> {
  const outcome = await followCapture(fetch, apiUrl, captureId).catch(() => null); // a lost answer isn't an error
  if (outcome && "error" in outcome) send({ type: "transcription-failed", startS, error: outcome.error });
  if (!outcome || "error" in outcome) return;
  send({ type: "transcribed", startS, speechFound: outcome.speechFound });
  if (!outcome.segmentId) return;
  const questions = await followQuestions(fetch, apiUrl, lectureId, outcome.segmentId).catch(() => null);
  if (questions && "error" in questions) send({ type: "questions-failed", startS, error: questions.error });
  else if (questions) send({ type: "questions-ready", startS, live: questions.live });
}

/** The current picture as a thumbnail for the change check, or null before the first picture arrives. */
function currentThumbnail(recording: Recording): Float32Array | null {
  if (recording.video.videoWidth === 0) return null;
  const context = look.getContext("2d", { willReadFrequently: true })!;
  context.drawImage(recording.video, 0, 0, LOOK_WIDTH, LOOK_HEIGHT);
  return thumbnail(context.getImageData(0, 0, LOOK_WIDTH, LOOK_HEIGHT).data, LOOK_WIDTH, LOOK_HEIGHT);
}

function watchScreen(recording: Recording): void {
  const picture = currentThumbnail(recording);
  const atS = recording.clock.elapsedS();
  if (picture && recording.watcher.check(picture, atS)) void keepScreenshot(recording, atS, "auto");
}

function screenshotNow(): void {
  if (!current) return;
  const picture = currentThumbnail(current);
  if (!picture) return;
  const atS = current.clock.elapsedS();
  current.watcher.keptManually(picture, atS);
  void keepScreenshot(current, atS, "manual");
}

/** Takes the picture at full size (up to SHOT_LONG_EDGE), as WebP, and uploads it. */
async function keepScreenshot(recording: Recording, atS: number, trigger: "auto" | "manual"): Promise<void> {
  try {
    const { video, lectureId } = recording;
    const scale = Math.min(1, SHOT_LONG_EDGE / Math.max(video.videoWidth, video.videoHeight));
    const shot = new OffscreenCanvas(Math.round(video.videoWidth * scale), Math.round(video.videoHeight * scale));
    shot.getContext("2d")!.drawImage(video, 0, 0, shot.width, shot.height);
    const image = await shot.convertToBlob({ type: "image/webp", quality: 0.8 });
    const { id } = await uploadScreenshot(fetch, apiUrl, lectureId, image, atS, trigger);
    send({ type: "screenshot-kept", trigger, atS });
    void followScreenshot(id, atS);
  } catch (error) {
    send({ type: "screenshot-failed", error: String(error) });
  }
}

/** Once the screenshot is read, the panel says what it was (F26); if it was a course quiz worth asking about, the
 * panel asks how it went (F25). */
async function followScreenshot(screenshotId: string, atS: number): Promise<void> {
  const outcome = await followReading(fetch, apiUrl, screenshotId).catch(() => null); // a lost answer isn't an error
  if (!outcome) return;
  send({ type: "screenshot-read", atS, kind: outcome.kind });
  if (outcome.askLearner && outcome.courseQuiz) {
    send({ type: "course-quiz", courseQuizId: outcome.courseQuiz.id, question: outcome.courseQuiz.question });
  }
}

function release(recording: Recording): void {
  recording.stream.getTracks().forEach((track) => track.stop());
  void recording.playback.close();
  recording.video.remove();
}

/** Several tabs (F30): send the current tab's last stretch, stop recording it, and tell the panel where it stopped. */
function pause(): void {
  const recording = current!;
  const elapsedS = recording.clock.elapsedS();
  closeSegment(recording, true);
  release(recording);
  current = null;
  send({ type: "paused", lectureId: recording.lectureId, elapsedS });
}

function stop(): void {
  const recording = current;
  if (!recording) return;
  current = null; // first, so the last upload knows nothing is recording any more
  window.clearInterval(timer);
  timer = undefined;
  closeSegment(recording, true);
  release(recording);
}

chrome.runtime.onMessage.addListener((message: ToOffscreen) => {
  if (message.target !== "offscreen") return;
  if (message.type === "start") void start(message.streamId, message.lectureId, message.apiUrl, message.offsetS);
  if (message.type === "close-segment" && current) closeSegment(current, false);
  if (message.type === "screenshot") screenshotNow();
  if (message.type === "stop") stop();
});
