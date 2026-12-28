// GENERATED from the backend API by scripts/generate.mjs. Do not edit by hand.

export interface paths {
    "/v1/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_v1_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Me
         * @description Who you are, as the app sees you.
         */
        get: operations["me_v1_me_get"];
        put?: never;
        post?: never;
        /**
         * Delete My Data
         * @description Deletes everything about you: courses, lectures and transcripts, questions and answers, the Brain, notes,
         *     screenshots and their images, course quizzes, study sessions and consent. It can't be undone.
         */
        delete: operations["delete_my_data_v1_me_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/consent": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Consent
         * @description The capture notice, and whether you have accepted this version of it (F1).
         */
        get: operations["get_consent_v1_consent_get"];
        put?: never;
        /**
         * Accept Consent
         * @description Accept the notice. Only the current version can be accepted: you must have seen the text that applies.
         */
        post: operations["accept_consent_v1_consent_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/exams": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Exams
         * @description The official exam outlines a course can follow (F18).
         */
        get: operations["list_exams_v1_exams_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Courses */
        get: operations["list_courses_v1_courses_get"];
        put?: never;
        /** Create Course */
        post: operations["create_course_v1_courses_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/goal": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Change Goal
         * @description Change what you're studying and why (F27). Questions already written stay as they are.
         */
        put: operations["change_goal_v1_courses__course_id__goal_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/lectures": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Lectures */
        get: operations["list_lectures_v1_courses__course_id__lectures_get"];
        put?: never;
        /**
         * Create Capture Lecture
         * @description An empty lecture to capture into from the extension. Capturing needs the notice accepted (F1).
         */
        post: operations["create_capture_lecture_v1_courses__course_id__lectures_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/lectures/paste": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Pasted
         * @description Import a transcript pasted as text. VTT or SRT text is recognised from its content.
         */
        post: operations["import_pasted_v1_courses__course_id__lectures_paste_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/lectures/upload": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Import Uploaded */
        post: operations["import_uploaded_v1_courses__course_id__lectures_upload_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/segments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Segments */
        get: operations["list_segments_v1_lectures__lecture_id__segments_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/fit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lecture Fit
         * @description The fit judge's view of a lecture, and whether to ask the learner where it belongs (F28).
         */
        get: operations["lecture_fit_v1_lectures__lecture_id__fit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/fit-answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer Fit
         * @description Where the lecture belongs, in the learner's words (F28). Nothing moves until they answer; asked once.
         */
        post: operations["answer_fit_v1_lectures__lecture_id__fit_answer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/fit-label": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Label Fit
         * @description Say whether the lecture really fits its course, to measure the judge (F28).
         */
        put: operations["label_fit_v1_lectures__lecture_id__fit_label_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/quality/course-fit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Course Fit Quality
         * @description How the fit judge compares with your labels, over your own lectures (F28).
         */
        get: operations["course_fit_quality_v1_quality_course_fit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/progress": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lecture Progress
         * @description Per segment: queued, running, done or failed; questions live and dropped; the agents' log.
         */
        get: operations["lecture_progress_v1_lectures__lecture_id__progress_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/concepts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lecture Concepts
         * @description Concepts first taught in this lecture, with their exam task and prerequisites.
         */
        get: operations["lecture_concepts_v1_lectures__lecture_id__concepts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/segments/{segment_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Retry Segment
         * @description Try a failed segment again, with a fresh set of attempts. 202: queued, the worker will pick it up.
         */
        post: operations["retry_segment_v1_segments__segment_id__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/quiz": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lecture Quiz
         * @description The lecture's live questions, segment by segment, each with its options in a fresh random order.
         */
        get: operations["lecture_quiz_v1_lectures__lecture_id__quiz_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/items/{item_id}/attempts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer
         * @description Record an answer (append-only) and return the feedback: only now is the answer revealed.
         */
        post: operations["answer_v1_items__item_id__attempts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/items/{item_id}/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Report Item
         * @description Report a wrong question (F20). 202: recorded; the Reviewer checks it in the background (read it later).
         */
        post: operations["report_item_v1_items__item_id__reports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/reports/{report_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Report */
        get: operations["get_report_v1_reports__report_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/quality/disputes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Dispute Rates
         * @description How often your questions were reported, per prompt version (F20 quality tracking).
         */
        get: operations["dispute_rates_v1_quality_disputes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/course-quizzes/{course_quiz_id}/answers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer Course Quiz
         * @description How a course quiz went (F25). Only a first try without a hint counts, and only once this is switched on.
         */
        post: operations["answer_course_quiz_v1_course_quizzes__course_quiz_id__answers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/spot-the-error": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Spot Round
         * @description The round's statements you haven't answered yet, and whether more are coming. Answer like the quiz.
         */
        get: operations["spot_round_v1_courses__course_id__spot_the_error_get"];
        put?: never;
        /**
         * Make Spot Round
         * @description Start preparing a "Spot the error" round (F19), unless one is already being prepared. Read it with GET.
         */
        post: operations["make_spot_round_v1_courses__course_id__spot_the_error_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/items/{item_id}/explanations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Explain Answer
         * @description Why this wrong option is wrong (F31). Written once in the background and reused; read it with GET.
         */
        post: operations["explain_answer_v1_items__item_id__explanations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/items/{item_id}/explanations/{chosen_index}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Explanation */
        get: operations["get_explanation_v1_items__item_id__explanations__chosen_index__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/reviews": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Reviews
         * @description The questions due for review now, one per due concept, answered like the quiz (POST /items/{id}/attempts).
         */
        get: operations["reviews_v1_courses__course_id__reviews_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/brain": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Brain
         * @description What the Brain knows about you in this course: the plain list, and every concept for the 3D view.
         */
        get: operations["brain_v1_courses__course_id__brain_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/captures": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Captures
         * @description The lecture's captured parts in lecture order, and what became of each (F26): still transcribing, no speech, or
         *     a segment.
         */
        get: operations["list_captures_v1_lectures__lecture_id__captures_get"];
        put?: never;
        /**
         * Upload Capture
         * @description 202: stored until transcribed, then deleted. Follow it with GET /v1/captures/{id}.
         */
        post: operations["upload_capture_v1_lectures__lecture_id__captures_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/study-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Start Study Session
         * @description A new sitting of study (F30): the lectures recorded in it, one per tab, point at it.
         */
        post: operations["start_study_session_v1_study_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/study-sessions/{study_session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Study Session */
        get: operations["get_study_session_v1_study_sessions__study_session_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/captures/{capture_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Capture */
        get: operations["get_capture_v1_captures__capture_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/lectures/{lecture_id}/screenshots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Screenshots
         * @description The lecture's screenshots, in time order.
         */
        get: operations["list_screenshots_v1_lectures__lecture_id__screenshots_get"];
        put?: never;
        /**
         * Upload Screenshot
         * @description 201: kept until you delete it (F21). Only images: the video itself is never kept.
         */
        post: operations["upload_screenshot_v1_lectures__lecture_id__screenshots_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/screenshots/{screenshot_id}/image": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Screenshot Image */
        get: operations["get_screenshot_image_v1_screenshots__screenshot_id__image_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/screenshots/{screenshot_id}/reading": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Screenshot Reading
         * @description What the screen reader saw (F25), and whether to ask the learner how they did on its course quiz.
         */
        get: operations["get_screenshot_reading_v1_screenshots__screenshot_id__reading_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/screenshots/{screenshot_id}/hand-label": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Label Screenshot
         * @description Say what a screenshot really is, to measure the screen reader against (F25).
         */
        put: operations["label_screenshot_v1_screenshots__screenshot_id__hand_label_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/quality/screen-labels": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Screen Label Quality
         * @description How well the screen reader's labels match yours, over your own screenshots (F25).
         */
        get: operations["screen_label_quality_v1_quality_screen_labels_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/screenshots/{screenshot_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete Screenshot
         * @description Deletes the screenshot and its image.
         */
        delete: operations["delete_screenshot_v1_screenshots__screenshot_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/notes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Notes
         * @description The course's notes, newest first.
         */
        get: operations["list_notes_v1_courses__course_id__notes_get"];
        put?: never;
        /**
         * Write Note
         * @description A note on the course, or on one of its lectures (optionally at a moment). Kept until you delete it.
         */
        post: operations["write_note_v1_courses__course_id__notes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/notes/{note_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change Note */
        put: operations["change_note_v1_notes__note_id__put"];
        post?: never;
        /** Delete Note */
        delete: operations["delete_note_v1_notes__note_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/notes/{note_id}/questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Questions Status */
        get: operations["questions_status_v1_notes__note_id__questions_get"];
        put?: never;
        /**
         * Ask For Questions
         * @description "Quiz me on this note" (F29): the Tutor writes questions from it in the background (once at a time).
         */
        post: operations["ask_for_questions_v1_notes__note_id__questions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/notes/{note_id}/quiz": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Note Quiz
         * @description The note's questions, ready to answer (never with their answers).
         */
        get: operations["note_quiz_v1_notes__note_id__quiz_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/library": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Library
         * @description The course's material by exam domain (or by concept without an outline), each section ready to practise.
         */
        get: operations["library_v1_courses__course_id__library_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/practice": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Practice
         * @description 'Test yourself' on one library section: its live questions, no two in a row on one concept, never with
         *     their answers.
         */
        get: operations["practice_v1_courses__course_id__practice_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/courses/{course_id}/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Search
         * @description Plain-text search across the course's transcripts, notes and slide text.
         */
        get: operations["search_v1_courses__course_id__search_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AnswerIn */
        AnswerIn: {
            /**
             * Confidence
             * @enum {string}
             */
            confidence: "guessing" | "fairly_sure" | "sure";
            /** Chosen Index */
            chosen_index: number;
            /** Seconds Taken */
            seconds_taken: number;
        };
        /**
         * AnswerResult
         * @description Feedback after answering (F7): right or wrong, the evidence, and where to rewatch it.
         */
        AnswerResult: {
            /** Correct */
            correct: boolean;
            /** Confident Error */
            confident_error: boolean;
            /** Chosen Text */
            chosen_text: string;
            /** Key Index */
            key_index: number;
            /** Key Text */
            key_text: string;
            /** Cited Quote */
            cited_quote: string;
            /** Cited Start S */
            cited_start_s: number | null;
            /** Cited End S */
            cited_end_s: number | null;
            /** Screenshot Id */
            screenshot_id: string | null;
            /** Note Id */
            note_id?: string | null;
            planted?: components["schemas"]["PlantedChange"] | null;
        };
        /** Body_import_uploaded_v1_courses__course_id__lectures_upload_post */
        Body_import_uploaded_v1_courses__course_id__lectures_upload_post: {
            /** Title */
            title: string;
            /** Permission Confirmed */
            permission_confirmed: boolean;
            /**
             * File
             * @description A .vtt, .srt, .txt or .docx transcript
             */
            file: string;
        };
        /** Body_upload_capture_v1_lectures__lecture_id__captures_post */
        Body_upload_capture_v1_lectures__lecture_id__captures_post: {
            /**
             * Start S
             * @description Where this stretch starts in the lecture, in seconds
             */
            start_s: number;
            /**
             * Audio
             * @description Tab audio from the extension (audio/webm)
             */
            audio: string;
        };
        /** Body_upload_screenshot_v1_lectures__lecture_id__screenshots_post */
        Body_upload_screenshot_v1_lectures__lecture_id__screenshots_post: {
            /**
             * At S
             * @description When it was taken, in seconds from the start of the capture
             */
            at_s: number;
            /**
             * Image
             * @description A picture of the tab: PNG, JPEG or WebP
             */
            image: string;
            /**
             * Trigger
             * @default auto
             * @enum {string}
             */
            trigger: "auto" | "manual";
        };
        /**
         * BrainNode
         * @description One concept, with every number the 3D view encodes (F14). None where the Brain has no evidence yet.
         */
        BrainNode: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Met */
            met: boolean;
            /** P Mastery */
            p_mastery: number | null;
            /** Retrievability */
            retrievability: number | null;
            /** Due */
            due: boolean;
            /** Overconfident */
            overconfident: boolean;
            /** Mastered */
            mastered: boolean;
        };
        /**
         * BrainSummary
         * @description The plain list (F13) and the data for the 3D view (F14), for one course.
         */
        BrainSummary: {
            /** Course */
            course: string;
            /** Current Lecture */
            current_lecture: string | null;
            /** Learned */
            learned: number | null;
            /** Recall Today */
            recall_today: number | null;
            /** Due Now */
            due_now: components["schemas"]["ConceptRef"][];
            /** Overconfident */
            overconfident: components["schemas"]["ConceptRef"][];
            /** Often Confused */
            often_confused: components["schemas"]["ConfusedPair"][];
            /** Ready Next */
            ready_next: components["schemas"]["ConceptRef"][];
            /** Concepts */
            concepts: components["schemas"]["BrainNode"][];
            /** Prerequisites */
            prerequisites: components["schemas"]["PrerequisiteLink"][];
            /** Confusions */
            confusions: components["schemas"]["ConfusionLink"][];
        };
        /**
         * Capture
         * @description One uploaded stretch of tab audio and its transcription (F3). Its id is the transcription job's id.
         */
        Capture: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Lecture Id
             * Format: uuid
             */
            lecture_id: string;
            /** Start S */
            start_s: number;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "done" | "failed";
            /** Error */
            error: string | null;
            /** Speech Found */
            speech_found: boolean | null;
            /** Segment Id */
            segment_id?: string | null;
        };
        /**
         * CaptureLectureIn
         * @description A lecture to capture into (F3): it starts empty, and each captured stretch becomes a segment.
         */
        CaptureLectureIn: {
            /** Title */
            title: string;
            /** Study Session Id */
            study_session_id?: string | null;
        };
        /** ConceptRef */
        ConceptRef: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
        };
        /** ConfusedPair */
        ConfusedPair: {
            /** Concept */
            concept: string;
            /** Confused With */
            confused_with: string;
            /** Count */
            count: number;
        };
        /** ConfusionLink */
        ConfusionLink: {
            /**
             * Concept Id
             * Format: uuid
             */
            concept_id: string;
            /**
             * Confused With Id
             * Format: uuid
             */
            confused_with_id: string;
            /** Count */
            count: number;
        };
        /** ConsentIn */
        ConsentIn: {
            /** Notice Version */
            notice_version: string;
        };
        /** ConsentStatus */
        ConsentStatus: {
            /** Notice Version */
            notice_version: string;
            /** Notice */
            notice: string;
            /** Accepted */
            accepted: boolean;
            /** Accepted At */
            accepted_at: string | null;
        };
        /** Course */
        Course: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Name */
            name: string;
            /** Platform */
            platform: string | null;
            /** Exam Code */
            exam_code: string | null;
            goal?: components["schemas"]["Goal"] | null;
            /** Days Left */
            days_left?: number | null;
        };
        /**
         * CourseFitQuality
         * @description How the fit judge compares with the learner's own labels (F28). Asking stays off until `measured`.
         */
        CourseFitQuality: {
            /** Labelled */
            labelled: number;
            /** Compared */
            compared: number;
            /** Agreed */
            agreed: number;
            /** False Alarms */
            false_alarms: number;
            /** Missed */
            missed: number;
            /** Measured */
            measured: boolean;
        };
        /** CourseIn */
        CourseIn: {
            /** Name */
            name: string;
            /** Platform */
            platform?: string | null;
            /** Exam Code */
            exam_code?: string | null;
            goal?: components["schemas"]["Goal"] | null;
        };
        /**
         * CourseQuizAnswerIn
         * @description How a course quiz went, in the learner's own words (F25).
         */
        CourseQuizAnswerIn: {
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "right_first_try" | "wrong_first_try" | "hint_retry_or_skip";
        };
        /** CourseQuizAnswerResult */
        CourseQuizAnswerResult: {
            /** Counted */
            counted: boolean;
            /** Concepts */
            concepts: number;
        };
        /** CourseQuizOut */
        CourseQuizOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Question */
            question: string;
            /** Options */
            options: string[];
        };
        /** CourseRef */
        CourseRef: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
        };
        /**
         * DataDeleted
         * @description How many rows of each table were deleted, so the learner can see it was done (F16).
         */
        DataDeleted: {
            /** Deleted */
            deleted: {
                [key: string]: number;
            };
        };
        /**
         * DisputeRate
         * @description How often one prompt version's questions are reported, and how reports ended (F20 quality tracking).
         */
        DisputeRate: {
            /** Prompt Version */
            prompt_version: string;
            /** Image Based */
            image_based: boolean;
            /** Questions */
            questions: number;
            /** Reports */
            reports: number;
            /** Ai Wrong */
            ai_wrong: number;
            /** Learner Wrong */
            learner_wrong: number;
            /** Unclear */
            unclear: number;
            /** Pending */
            pending: number;
            /** Dispute Rate */
            dispute_rate: number;
        };
        /** ExamDomain */
        ExamDomain: {
            /** Code */
            code: string;
            /** Name */
            name: string;
            /** Weight */
            weight: number;
            /** Task Statements */
            task_statements: components["schemas"]["TaskStatement"][];
        };
        /** ExamSkeleton */
        ExamSkeleton: {
            /** Code */
            code: string;
            /** Name */
            name: string;
            /** Guide Version */
            guide_version: string;
            /** Domains */
            domains: components["schemas"]["ExamDomain"][];
        };
        /** ExplanationIn */
        ExplanationIn: {
            /** Chosen Index */
            chosen_index: number;
        };
        /**
         * ExplanationView
         * @description What the quiz shows: being written, the explanation, or none (it failed a check: the quote is shown).
         */
        ExplanationView: {
            /**
             * Status
             * @enum {string}
             */
            status: "preparing" | "ready" | "unavailable";
            /** Text */
            text: string | null;
        };
        /** FitAnswerIn */
        FitAnswerIn: {
            /**
             * Choice
             * @enum {string}
             */
            choice: "keep" | "move" | "new_course";
            /** Course Id */
            course_id?: string | null;
            /** New Course Name */
            new_course_name?: string | null;
        };
        /** FitLabelIn */
        FitLabelIn: {
            /**
             * Really
             * @enum {string}
             */
            really: "fits" | "different";
        };
        /**
         * Goal
         * @description What the learner is studying and why (F27). Shapes questions and review order; never marking or the Brain.
         */
        Goal: {
            /** Topic */
            topic: string;
            /**
             * Reason
             * @enum {string}
             */
            reason: "skill" | "certificate";
            /** Target Date */
            target_date?: string | null;
            /**
             * Level
             * @enum {string}
             */
            level: "new" | "some" | "experienced";
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** HandLabelIn */
        HandLabelIn: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "video" | "quiz" | "coding_exercise" | "other";
        };
        /**
         * ItemReport
         * @description A report and, once the Reviewer has checked it, its outcome (F20).
         */
        ItemReport: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Item Id
             * Format: uuid
             */
            item_id: string;
            /**
             * Learner Id
             * Format: uuid
             */
            learner_id: string;
            /** Reason */
            reason: string | null;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "pending" | "ai_wrong" | "learner_wrong" | "unclear";
            /** Reviewer Note */
            reviewer_note: string | null;
            /** Resolved At */
            resolved_at: string | null;
        };
        /** Learner */
        Learner: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Email */
            email: string | null;
            /** Display Name */
            display_name: string | null;
        };
        /** Lecture */
        Lecture: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Course Id
             * Format: uuid
             */
            course_id: string;
            /** Title */
            title: string;
            /** Source */
            source: string;
            /** Segment Count */
            segment_count: number;
            fit?: components["schemas"]["LectureFit"] | null;
            /** Study Session Id */
            study_session_id?: string | null;
        };
        /**
         * LectureConcept
         * @description A concept first taught in this lecture (F4), with its exam task (F18).
         */
        LectureConcept: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Summary */
            summary: string;
            /** Task Statement */
            task_statement: string | null;
            /** Live Questions */
            live_questions: number;
            /** Requires */
            requires: string[];
        };
        /**
         * LectureFit
         * @description Does a lecture fit its course (F28)? The judge's view, what the learner chose, and their own label.
         */
        LectureFit: {
            /** Score */
            score?: number | null;
            /** Reason */
            reason?: string | null;
            /** Status */
            status?: ("fits" | "asked" | "kept" | "moved") | null;
            /** Really */
            really?: ("fits" | "different") | null;
        };
        /**
         * LectureFitView
         * @description What the side panel needs to ask where a lecture belongs (F28).
         */
        LectureFitView: {
            /** Status */
            status: ("fits" | "asked" | "kept" | "moved") | null;
            /** Score */
            score: number | null;
            /** Reason */
            reason: string | null;
            /** Ask Learner */
            ask_learner: boolean;
            /** Course Name */
            course_name: string;
            /** Other Courses */
            other_courses: components["schemas"]["CourseRef"][];
        };
        /** Library */
        Library: {
            /**
             * Grouped By
             * @enum {string}
             */
            grouped_by: "domain" | "concept";
            /** Sections */
            sections: components["schemas"]["LibrarySection"][];
            /** Course Notes */
            course_notes: components["schemas"]["Note"][];
        };
        /** LibraryConcept */
        LibraryConcept: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Summary */
            summary: string;
            /** Mastery */
            mastery: number | null;
        };
        /**
         * LibrarySection
         * @description One exam domain (or one concept, without an outline). The page leads with "Test yourself" (research §12.4).
         */
        LibrarySection: {
            /** Key */
            key: string;
            /** Title */
            title: string;
            /** Weight */
            weight: number | null;
            /** Concepts */
            concepts: components["schemas"]["LibraryConcept"][];
            /** Passages */
            passages: components["schemas"]["Passage"][];
            /** Slides */
            slides: components["schemas"]["LibrarySlide"][];
            /** Notes */
            notes: components["schemas"]["Note"][];
            /** Questions */
            questions: number;
        };
        /** LibrarySlide */
        LibrarySlide: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Lecture Id
             * Format: uuid
             */
            lecture_id: string;
            /** At S */
            at_s: number;
        };
        /** LogLine */
        LogLine: {
            /** Agent */
            agent: string;
            /** Kind */
            kind: string;
            /** Message */
            message: string;
        };
        /** Note */
        Note: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /**
             * Course Id
             * Format: uuid
             */
            course_id: string;
            /** Lecture Id */
            lecture_id: string | null;
            /** At S */
            at_s: number | null;
            /** Text */
            text: string;
        };
        /** NoteEdit */
        NoteEdit: {
            /** Text */
            text: string;
        };
        /** NoteIn */
        NoteIn: {
            /** Text */
            text: string;
            /** Lecture Id */
            lecture_id?: string | null;
            /** At S */
            at_s?: number | null;
        };
        /**
         * NoteQuestions
         * @description How the questions from a note are coming along (F29).
         */
        NoteQuestions: {
            /**
             * Status
             * @enum {string}
             */
            status: "none" | "queued" | "running" | "done" | "failed";
            /** Live */
            live: number;
            /** Error */
            error: string | null;
        };
        /**
         * Passage
         * @description Where a concept was first taught: the start of that segment's transcript.
         */
        Passage: {
            /**
             * Lecture Id
             * Format: uuid
             */
            lecture_id: string;
            /** Lecture Title */
            lecture_title: string;
            /** At S */
            at_s: number | null;
            /** Text */
            text: string;
        };
        /** PastedLectureIn */
        PastedLectureIn: {
            /** Title */
            title: string;
            /** Text */
            text: string;
            /** Permission Confirmed */
            permission_confirmed: boolean;
        };
        /**
         * PlantedChange
         * @description What a "Spot the error" statement said, and what the lecture said (F19).
         */
        PlantedChange: {
            /** Wrong */
            wrong: string;
            /** Right */
            right: string;
        };
        /** PrerequisiteLink */
        PrerequisiteLink: {
            /**
             * Concept Id
             * Format: uuid
             */
            concept_id: string;
            /**
             * Requires Id
             * Format: uuid
             */
            requires_id: string;
        };
        /** QuizOption */
        QuizOption: {
            /** Index */
            index: number;
            /** Text */
            text: string;
        };
        /**
         * QuizQuestion
         * @description A question as the learner sees it before answering: no key, no quote (they would give the answer away).
         */
        QuizQuestion: {
            /**
             * Item Id
             * Format: uuid
             */
            item_id: string;
            /** Question */
            question: string;
            /** Options */
            options: components["schemas"]["QuizOption"][];
            /**
             * Spot Error
             * @default false
             */
            spot_error: boolean;
        };
        /** ReportIn */
        ReportIn: {
            /** Reason */
            reason?: string | null;
        };
        /**
         * ScreenLabelQuality
         * @description How often the screen reader agrees with the learner's own labels (F25). Course-quiz answers stay off until
         *     this is measured on enough screenshots (spec F25: at least 50).
         */
        ScreenLabelQuality: {
            /** Hand Labelled */
            hand_labelled: number;
            /** Compared */
            compared: number;
            /** Agreed */
            agreed: number;
            /** Accuracy */
            accuracy: number | null;
            /** Quizzes Found */
            quizzes_found: number;
            /** Quizzes Missed */
            quizzes_missed: number;
            /** False Quizzes */
            false_quizzes: number;
            /** Measured */
            measured: boolean;
        };
        /**
         * Screenshot
         * @description One picture of the captured tab (F21), kept until the learner deletes it.
         *
         *     The image itself is at /v1/screenshots/{id}/image.
         */
        Screenshot: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Lecture Id
             * Format: uuid
             */
            lecture_id: string;
            /** At S */
            at_s: number;
            /**
             * Trigger
             * @enum {string}
             */
            trigger: "auto" | "manual";
            /** Content Type */
            content_type: string;
            /** Kind */
            kind?: string | null;
            /** Hand Kind */
            hand_kind?: string | null;
            /** Text */
            text?: string | null;
        };
        /**
         * ScreenshotReading
         * @description What a screenshot showed (F25), and whether the learner should be asked how they did on its quiz.
         */
        ScreenshotReading: {
            /** Kind */
            kind: ("video" | "quiz" | "coding_exercise" | "other") | null;
            course_quiz: components["schemas"]["CourseQuizOut"] | null;
            /** Ask Learner */
            ask_learner: boolean;
        };
        /** SearchResult */
        SearchResult: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "transcript" | "note" | "slide";
            /** Lecture Id */
            lecture_id: string | null;
            /** Lecture Title */
            lecture_title: string | null;
            /** At S */
            at_s: number | null;
            /** Text */
            text: string;
        };
        /** Segment */
        Segment: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Lecture Id
             * Format: uuid
             */
            lecture_id: string;
            /** Position */
            position: number;
            /** Start S */
            start_s: number | null;
            /** End S */
            end_s: number | null;
            /** Lines */
            lines: components["schemas"]["TranscriptLine"][];
        };
        /**
         * SegmentProgress
         * @description How far the agents are with one segment. Counts only: the questions stay hidden until the quiz (M3).
         */
        SegmentProgress: {
            /**
             * Segment Id
             * Format: uuid
             */
            segment_id: string;
            /** Position */
            position: number;
            /**
             * Status
             * @enum {string}
             */
            status: "not queued" | "queued" | "running" | "done" | "failed";
            /** Attempts */
            attempts: number;
            /** Error */
            error: string | null;
            /** Live */
            live: number;
            /** Dropped */
            dropped: number;
            /** Log */
            log: components["schemas"]["LogLine"][];
        };
        /** SessionLecture */
        SessionLecture: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Title */
            title: string;
            /**
             * Course Id
             * Format: uuid
             */
            course_id: string;
            /** Course Name */
            course_name: string;
        };
        /**
         * SpotRound
         * @description A "Spot the error" round (F19): its questions, and whether more are being prepared.
         */
        SpotRound: {
            /** Preparing */
            preparing: boolean;
            /** Questions */
            questions: components["schemas"]["QuizQuestion"][];
        };
        /**
         * StudySession
         * @description One sitting of study (F30).
         */
        StudySession: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /**
         * StudySessionView
         * @description A study session and the lectures recorded in it, one per tab (F30).
         */
        StudySessionView: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Lectures */
            lectures: components["schemas"]["SessionLecture"][];
        };
        /** TaskStatement */
        TaskStatement: {
            /** Code */
            code: string;
            /** Text */
            text: string;
        };
        /** TranscriptLine */
        TranscriptLine: {
            /** Start */
            start: number | null;
            /** End */
            end: number | null;
            /** Text */
            text: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    health_v1_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
    me_v1_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Learner"];
                };
            };
        };
    };
    delete_my_data_v1_me_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DataDeleted"];
                };
            };
        };
    };
    get_consent_v1_consent_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConsentStatus"];
                };
            };
        };
    };
    accept_consent_v1_consent_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ConsentIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConsentStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_exams_v1_exams_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExamSkeleton"][];
                };
            };
        };
    };
    list_courses_v1_courses_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Course"][];
                };
            };
        };
    };
    create_course_v1_courses_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Course"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_goal_v1_courses__course_id__goal_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Goal"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Course"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_lectures_v1_courses__course_id__lectures_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lecture"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_capture_lecture_v1_courses__course_id__lectures_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CaptureLectureIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lecture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_pasted_v1_courses__course_id__lectures_paste_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PastedLectureIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lecture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_uploaded_v1_courses__course_id__lectures_upload_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_uploaded_v1_courses__course_id__lectures_upload_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lecture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_segments_v1_lectures__lecture_id__segments_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Segment"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    lecture_fit_v1_lectures__lecture_id__fit_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LectureFitView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_fit_v1_lectures__lecture_id__fit_answer_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FitAnswerIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lecture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    label_fit_v1_lectures__lecture_id__fit_label_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FitLabelIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Lecture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    course_fit_quality_v1_quality_course_fit_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CourseFitQuality"];
                };
            };
        };
    };
    lecture_progress_v1_lectures__lecture_id__progress_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SegmentProgress"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    lecture_concepts_v1_lectures__lecture_id__concepts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LectureConcept"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_segment_v1_segments__segment_id__retry_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                segment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SegmentProgress"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    lecture_quiz_v1_lectures__lecture_id__quiz_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizQuestion"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_v1_items__item_id__attempts_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnswerIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    report_item_v1_items__item_id__reports_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReportIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemReport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_report_v1_reports__report_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemReport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dispute_rates_v1_quality_disputes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DisputeRate"][];
                };
            };
        };
    };
    answer_course_quiz_v1_course_quizzes__course_quiz_id__answers_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_quiz_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseQuizAnswerIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CourseQuizAnswerResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    spot_round_v1_courses__course_id__spot_the_error_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SpotRound"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_spot_round_v1_courses__course_id__spot_the_error_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SpotRound"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    explain_answer_v1_items__item_id__explanations_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExplanationIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExplanationView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_explanation_v1_items__item_id__explanations__chosen_index__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
                chosen_index: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExplanationView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reviews_v1_courses__course_id__reviews_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizQuestion"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    brain_v1_courses__course_id__brain_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BrainSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_captures_v1_lectures__lecture_id__captures_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Capture"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upload_capture_v1_lectures__lecture_id__captures_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_capture_v1_lectures__lecture_id__captures_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Capture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_study_session_v1_study_sessions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudySession"];
                };
            };
        };
    };
    get_study_session_v1_study_sessions__study_session_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                study_session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudySessionView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_capture_v1_captures__capture_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                capture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Capture"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_screenshots_v1_lectures__lecture_id__screenshots_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Screenshot"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upload_screenshot_v1_lectures__lecture_id__screenshots_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                lecture_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_screenshot_v1_lectures__lecture_id__screenshots_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Screenshot"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_screenshot_image_v1_screenshots__screenshot_id__image_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                screenshot_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "image/png": unknown;
                    "image/jpeg": unknown;
                    "image/webp": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_screenshot_reading_v1_screenshots__screenshot_id__reading_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                screenshot_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScreenshotReading"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    label_screenshot_v1_screenshots__screenshot_id__hand_label_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                screenshot_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HandLabelIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Screenshot"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    screen_label_quality_v1_quality_screen_labels_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScreenLabelQuality"];
                };
            };
        };
    };
    delete_screenshot_v1_screenshots__screenshot_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                screenshot_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_notes_v1_courses__course_id__notes_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Note"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    write_note_v1_courses__course_id__notes_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NoteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Note"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_note_v1_notes__note_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                note_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NoteEdit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Note"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_note_v1_notes__note_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                note_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    questions_status_v1_notes__note_id__questions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                note_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NoteQuestions"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ask_for_questions_v1_notes__note_id__questions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                note_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NoteQuestions"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    note_quiz_v1_notes__note_id__quiz_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                note_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizQuestion"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    library_v1_courses__course_id__library_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Library"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    practice_v1_courses__course_id__practice_get: {
        parameters: {
            query?: {
                domain?: string | null;
                concept?: string | null;
            };
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizQuestion"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_v1_courses__course_id__search_get: {
        parameters: {
            query: {
                q: string;
            };
            header?: never;
            path: {
                course_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SearchResult"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
