// Which course and lecture the web app opens at (F26): the side panel links to a lecture's quiz with
// ?course=<id>&lecture=<id>. A lecture without its course is ignored (the page shows lectures per course).
export function initialSelection(search: string): { courseId: string | null; lectureId: string | null } {
  const params = new URLSearchParams(search);
  const courseId = params.get("course");
  return { courseId, lectureId: courseId ? params.get("lecture") : null };
}
