// The offscreen recorder (F2, F3, F21): a hidden extension page, because a service worker can't record (MV3).
// It records the chosen tab's audio, plays the sound back so you still hear the lecture, closes a segment every
// SEGMENT_SECONDS or on "Quiz me", and uploads each one. Nothing is stored here: each segment's audio goes to the
// API, which deletes it once transcribed.
// It also looks at the tab's picture once a second and uploads a screenshot when the screen has changed (or on
// "Add screenshot"). Only the audio is recorded: the video itself is never recorded or kept (F21).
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

let stream: MediaStream | null = null;
let playback: AudioContext | null = null;
let recorder: MediaRecorder | null = null;
let chunks: Blob[] = [];
let timer: number | undefined;
let video: HTMLVideoElement | null = null;
let watcher = new ScreenWatcher();
let lectureId = "";
let apiUrl = "";
const clock = new CaptureClock(() => Date.now());
const look = new OffscreenCanvas(LOOK_WIDTH, LOOK_HEIGHT);

function send(message: FromOffscreen): void {
  chrome.runtime.sendMessage(message).catch(() => undefined); // the side panel may be closed: that's fine
}

async function start(streamId: string, lecture: string, api: string): Promise<void> {
  lectureId = lecture;
  apiUrl = api;
  // Chrome's way to turn a tab-capture stream id into the tab's sound and picture (only the tab the learner
  // chose, after Start). Two pictures a second is plenty for spotting a new slide.
  const tab = { chromeMediaSource: "tab", chromeMediaSourceId: streamId };
  const constraints = {
    audio: { mandatory: tab },
    video: { mandatory: { ...tab, maxWidth: 1920, maxHeight: 1080, maxFrameRate: 2 } },
  };
  stream = await navigator.mediaDevices.getUserMedia(constraints as MediaStreamConstraints);
  const audio = new MediaStream(stream.getAudioTracks());
  playback = new AudioContext(); // capturing a tab mutes it; playing it back keeps the lecture audible
  playback.createMediaStreamSource(audio).connect(playback.destination);
  video = document.createElement("video"); // shows the tab's picture inside this hidden page, to look at
  video.muted = true;
  video.srcObject = new MediaStream(stream.getVideoTracks());
  await video.play();
  watcher = new ScreenWatcher();
  clock.start();
  record(audio);
  timer = window.setInterval(() => {
    if (clock.shouldClose()) closeSegment(false);
    watchScreen();
  }, 1000);
}

function record(audio: MediaStream): void {
  chunks = [];
  recorder = new MediaRecorder(audio, { mimeType: "audio/webm;codecs=opus" }); // audio tracks only: never video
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
      .then((capture) => {
        send({ type: "uploaded", captureId: capture.id, startS });
        return follow(capture.id, startS); // the last segment is followed too, before this page may close
      })
      .catch((error: unknown) => send({ type: "upload-failed", error: String(error) }))
      .finally(() => {
        if (last && recorder === null) send({ type: "stopped" }); // not if a new capture has started meanwhile
      });
  };
  finished.stop();
  if (!last) record(new MediaStream(stream!.getAudioTracks()));
}

/** Tells the panel what became of a segment: speech (questions coming), silence, or a failed transcription; then,
 * once the agents are done, how many questions are ready (F26). */
async function follow(captureId: string, startS: number): Promise<void> {
  const lecture = lectureId; // a new capture may start meanwhile
  const outcome = await followCapture(fetch, apiUrl, captureId).catch(() => null); // a lost answer isn't an error
  if (outcome && "error" in outcome) send({ type: "transcription-failed", startS, error: outcome.error });
  if (!outcome || "error" in outcome) return;
  send({ type: "transcribed", startS, speechFound: outcome.speechFound });
  if (!outcome.segmentId) return;
  const questions = await followQuestions(fetch, apiUrl, lecture, outcome.segmentId).catch(() => null);
  if (questions && "error" in questions) send({ type: "questions-failed", startS, error: questions.error });
  else if (questions) send({ type: "questions-ready", startS, live: questions.live });
}

/** The current picture as a thumbnail for the change check, or null before the first picture arrives. */
function currentThumbnail(): Float32Array | null {
  if (!video || video.videoWidth === 0) return null;
  const context = look.getContext("2d", { willReadFrequently: true })!;
  context.drawImage(video, 0, 0, LOOK_WIDTH, LOOK_HEIGHT);
  return thumbnail(context.getImageData(0, 0, LOOK_WIDTH, LOOK_HEIGHT).data, LOOK_WIDTH, LOOK_HEIGHT);
}

function watchScreen(): void {
  const current = currentThumbnail();
  const atS = clock.elapsedS();
  if (current && watcher.check(current, atS)) void keepScreenshot(atS, "auto");
}

function screenshotNow(): void {
  const current = currentThumbnail();
  if (!current) return;
  const atS = clock.elapsedS();
  watcher.keptManually(current, atS);
  void keepScreenshot(atS, "manual");
}

/** Takes the picture at full size (up to SHOT_LONG_EDGE), as WebP, and uploads it. */
async function keepScreenshot(atS: number, trigger: "auto" | "manual"): Promise<void> {
  try {
    const scale = Math.min(1, SHOT_LONG_EDGE / Math.max(video!.videoWidth, video!.videoHeight));
    const shot = new OffscreenCanvas(Math.round(video!.videoWidth * scale), Math.round(video!.videoHeight * scale));
    shot.getContext("2d")!.drawImage(video!, 0, 0, shot.width, shot.height);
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

function stop(): void {
  window.clearInterval(timer);
  closeSegment(true);
  stream?.getTracks().forEach((track) => track.stop());
  void playback?.close();
  video?.remove();
  video = null;
  recorder = null;
}

chrome.runtime.onMessage.addListener((message: ToOffscreen) => {
  if (message.target !== "offscreen") return;
  if (message.type === "start") void start(message.streamId, message.lectureId, message.apiUrl);
  if (message.type === "close-segment") closeSegment(false);
  if (message.type === "screenshot") screenshotNow();
  if (message.type === "stop") stop();
});
