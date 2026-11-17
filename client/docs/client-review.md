# Client review against the product vision

Reviewed: `client/` on branch `develop` at `171eb0e`, plus the uncommitted Listening and Writing work in the working tree, on 2026-11-10. The review was read-only: the only file written was this report.

**How this was checked.** Every "works" or "exists" claim below was verified by reading the code (paths are cited). Where it mattered, the server code behind an endpoint was read as well. Commands run:

| Command | Result |
|---|---|
| `npm run type-check` | Passes, 0 errors. |
| `npm run lint` | 0 errors, 6 warnings, all `@next/next/no-img-element`. |
| `npm run build` | **Not verified.** The build failed in this environment, both inside and outside the sandbox: Turbopack's CSS worker could not bind a local port (`binding to a port – Operation not permitted`, in `src/app/globals.css`). That is an environment limitation, not a code error, but it means a successful production build has not been confirmed. Run it locally. |
| Browser | Nothing was clicked through in a browser. The flows in sections 2–3 are traced from the code. |

**Changes made during the review (not by me).** While the review was running, `src/app/dashboard/layout.tsx` was edited to remove the "VIP Session" nav item, and both `src/app/dashboard/live/` and `src/features/live/live-call.tsx` were deleted. Everything below describes the tree after those changes.

---

## 1. Summary

| Page / feature | Route | Status | Data | Differences from the vision |
|---|---|---|---|---|
| Dashboard | `/dashboard` | Partial | Real (XP, streak, activity), plus hardcoded cards | "Skills Mastery" shows **XP per skill scaled to the top skill**, not completion (`features/dashboard/dashboard-view.tsx:80,137`). The Kaiwa ("Dining Out") and Reading ("The Shinkansen") cards are hardcoded (`:214,240`). "Continue Learning" has no `onClick` (`:89`). "Recommended lessons" are the first 3 N5 lessons, whatever the user's level (`:23,60`). |
| Profile | `/dashboard/profile` | Partial | Real (name, XP, streak, levels, goal, minutes), plus hardcoded panels | The "Weekly Training Path" is a hardcoded array (`features/profile/profile-view.tsx:20-28`). "Career Goals & Daily Life" and "Interface Language: English" are hardcoded (`:159,67`). Nothing can be edited: goals and preferences are read-only. |
| Settings | `/dashboard/settings` | Partial | Real (account, read-only), plus static toggles | The preference "toggles" are `pointer-events-none` buttons, and "Save Changes" does nothing (`app/dashboard/settings/page.tsx:59-73`). It overlaps with Profile ("personal preferences"). |
| Curriculum | `/dashboard/curriculum` | **Missing** | None | It's a static placeholder ("We're organizing the next set of modules", `app/dashboard/curriculum/page.tsx`). There's no pentagon, no nodes, no progress glow, no percentages and no unlocking. See section 4. |
| Vocabulary | `/dashboard/vocabulary` | Done (for its scope) | Real | It shows the SRS due queue and lesson decks, with reviews posted to the server. The level is hardcoded to N5 (`features/vocabulary/vocabulary-view.tsx:21`). There's no definition of what "completing" a lesson means (see the spec gaps). |
| Listening | `/dashboard/listening` | Partial | **Mock** exercises, real lesson list | The UI is complete. The exercises, clip ranges and timestamps are mock (`features/listening/mock-data.ts`). There are **no media files** (`public/listening/{audio,video}` hold only `.gitkeep`), so every exercise currently shows the media-error card. No XP is earned and progress is lost on reload. Not committed. |
| Reading | `/dashboard/reading` | Partial | Real | It does topic passages with questions and server grading. **Beyond the vision:** it also renders true/false and short-answer questions, and short answers are graded in the browser (`features/reading/reading-view.tsx:134-145,384-388`). **Missing:** new vocabulary is not added to SRS (the server's reading attempt doesn't touch vocabulary; see `server/app/api/v1/reading.py`). |
| Speaking (Kaiwa) | `/dashboard/speaking` | Done except for removals | Real | The typing fallback is still there (`features/speaking/kaiwa-practice.tsx:86-87,245-249,583-601,646-657`). When the microphone is denied or speech recognition is unsupported, the user gets no message (`:299,307-310`). See the spec gaps. |
| Writing: Kanji | `/dashboard/writing/kanji` | Done | Real | Unchanged component (`features/writing/kanji-canvas.tsx`). The level is hardcoded to N5 (`:35`). |
| Writing: Sentence Completion | `/dashboard/writing` → category | Done as agreed | **Mock** | Session flow, fill-in-the-blank and ordering, last attempt counts. No XP, and progress is lost on reload. Not committed. |
| Writing: Paragraph Writing | `/dashboard/writing` → category | Done as agreed | **Mock**, sample grader | Cloze (Easy/Hard) and guided writing labelled "Sample feedback". No XP. Not committed. |
| Live Call | ~~`/dashboard/live`~~ | Removed (uncommitted) | — | The route, nav item and `features/live/live-call.tsx` were deleted during the review. Only marketing copy may remain. See section 6. |
| Onboarding | `/onboarding` | Reachable, not a placement test | Real | It's a 3-step questionnaire (study reason, *target* level, daily minutes). It never sets the current level. See section 4. |
| Admin | `/admin` | Mock, **unprotected** | Mock | There's no `AuthGuard` and no role check, so anyone, even signed out, can open it (`app/admin/page.tsx`). Hardcoded stats, including "Monthly Revenue $142k" (`features/admin/admin-dashboard.tsx:26`). It's not part of the vision. |
| Webhook | `/api/webhooks` | Stub | — | `POST` returns `{ ok: true }` (`app/api/webhooks/route.ts`). Dead. |
| Landing, auth | `/`, `/login`, `/signup`, `/forgot-password` | Working, not reviewed in depth | Real auth | The landing copy says "premium AI-powered platform" (`app/page.tsx:65`). The sidebar shows "PRO SUBSCRIPTION / Upgrade Now" (`app/dashboard/layout.tsx:102-104`). These aren't gaps, but they contradict the free-only scope. |

---

## 2. Listening: what a user actually experiences

Code: `src/features/listening/` and `src/app/dashboard/listening/page.tsx`. None of it is committed yet.

1. **Opening the page.** The sidebar has a "Listening" link (`app/dashboard/layout.tsx:38`). The page shows "Loading Listening Modules…" while it fetches the lessons. Both category cards need that list, so nothing is clickable until it arrives.
2. **Categories.** There are two cards, **Video** and **Dialogue**, each showing its exercise count and "x/y done". If the lesson request fails, an error card with "Try again" appears instead (`listening-view.tsx`).
3. **Lessons.** These are the N5 curriculum lessons, always N5 (`listening-view.tsx:15`). Mock exercises are attached by lesson *position*: lessons 1–3 each have one video and one dialogue, and the rest show "Coming soon" and can't be clicked. **Without `make seed` the database has no lessons, so the user sees "No N5 lessons yet."**
4. **Exercise list.** The lesson's exercises in that category, with duration, number of blanks, and the best score this visit.
5. **Video exercise.**
   - The user sees a black 16:9 player with custom Play/Pause and Replay buttons and no captions.
   - On the right are the context lines (for example `A：はじめまして。田中です。`) with a text box in place of the missing sentence.
   - **Today the clip file doesn't exist**, so the player is replaced by a yellow card: "This video couldn't be loaded … You can still fill in your answers", with a Retry button.
   - The user can still type and press "Check answer" (Enter works, and it is ignored while the IME is composing).
   - The answer turns green or red, the expected sentence and its English appear, and a score card shows `0/1` or `1/1` with Retry, Next exercise and Back to lesson.
6. **Dialogue exercise.**
   - A sticky player bar sits above the full transcript. Each line shows its speaker and has blanks inline. Each line also has its own replay button.
   - **With audio:** the line being spoken is highlighted. Playback pauses right after any line that contains a blank, and a prompt offers "Replay line" or "Resume".
   - **Today:** the audio file is missing, so the yellow error card shows. The user can still fill in blanks and press "Check answers (n blanks)". Each blank then shows Correct or "Answer: …", with each line's translation, followed by the score card.
7. **Answer matching.** Width (`ｺｰﾋｰ`), katakana vs hiragana, spaces and all punctuation are ignored. Kanji/kana variants come from `acceptedAnswers` (`lib/practice/answers.ts`, `LISTENING_MATCH`).
8. **After the session.** Progress (attempts, last and best score) lives only in React state (`lib/practice/use-practice-progress.ts`). **A reload loses it, no XP is sent to the server, and the Dashboard never sees Listening activity.**

To make this real you need:
- the 6 media files (named in `features/listening/mock-data.ts:1-9`)
- the real `clipStart`/`clipEnd` and line `start`/`end` times, which are placeholder guesses today
- a server schema for clips, timed lines and blanks. The existing `/listening/practices` endpoint is multiple choice only (`server/app/schemas/listening.py`).

---

## 3. Writing: Sentence Completion and Paragraph Writing

Code: `src/features/writing/` and `src/app/dashboard/writing/`. Not committed yet.

**Entry.** The sidebar says "Writing" and stays highlighted on its sub-pages (`app/dashboard/layout.tsx:63-64`). It opens three cards: Kanji Practice (which navigates to `/dashboard/writing/kanji`, where the canvas's back button returns to Writing), Sentence Completion and Paragraph Writing. As with Listening, the lessons are N5 only (`writing-view.tsx:20`). Mock content sits on lessons 1–2; all the others show "Coming soon".

**Sentence Completion (checked against what we agreed):**

| Agreed | In the code |
|---|---|
| Session flow: exercises in order, progress bar like Vocabulary | ✅ `sentence-session.tsx`: "Lesson · 1 of 5" and a `Progress` bar. |
| Fill in the blank with one or more inline inputs | ✅ `fill-blank-exercise.tsx`. Enter checks the answer, and is ignored while the IME is composing (`lib/practice/ime.ts`). |
| Ordering: tap to place, tap a placed tile to remove | ✅ `ordering-exercise.tsx`. Tiles are shuffled the same way every time, never in answer order. "Clear" resets the row. "Check" is enabled once every tile is placed. |
| Check per exercise; reveal the answer and an explanation; retry | ✅ The verdict shows the explanation. Retry and Next appear after checking, and Next is hidden until the exercise is checked again. |
| Section score at the end; **last attempt counts** | ✅ `results[exercise.id]` is overwritten on every check. "See score" opens the score card with "Retry section". |
| `distractors` field, no UI | ✅ `types.ts`. It's never read. |
| Matching: width, spaces, trailing punctuation; **no kana folding**; variants | ✅ `WRITING_MATCH` keeps punctuation inside the answer, so `すみません、…` must include the `、`. |

What a user experiences: they pick a lesson and the session starts immediately. Leaving mid-session ("Exit session") loses their place; there's no resume. A lesson's "x/y done" counts exercises *checked*, whether right or wrong.

**Paragraph Writing:**

| Agreed | In the code |
|---|---|
| Pick-an-exercise list like Listening | ✅ Shows the exercise type, number of blanks or "feedback only", and the last score or "Done". |
| Cloze with inline blanks targeting the lesson's grammar and vocabulary; Easy (word bank) and Hard (no bank) | ✅ `paragraph-cloze-exercise.tsx`. Tapping a word fills the focused blank, or the next empty one, and used words dim. The mode is locked once checked. |
| A score per cloze exercise | ✅ Score card with Retry, Next exercise and Back. |
| Guided writing: prompt, requirements, target sentence count, textarea with live character count | ✅ `guided-writing-exercise.tsx`: characters, plus sentences out of the min–max target, coloured when in range. |
| `gradeWriting()` service returning typed feedback: requirements used, errors with positions and explanations, corrected version, more natural version; labelled sample | ✅ `practice-api.ts` → `sample-grader.ts`, with a "Sample feedback, not a real grader yet" badge. Errors are highlighted in the text, numbered, and listed. |
| No numeric score for guided writing | ✅ |
| IME-safe submit | ✅ Ctrl/⌘+Enter submits, guarded by `isImeComposing`. |

Deviations and caveats:
- The sample grader is deterministic and shallow (half-width punctuation, spaces between Japanese words, plain `だ` in a polite text, a missing final `。`). It can't find real grammar errors. The "more natural" version is always the exercise's model answer, not a rewrite of the learner's text.
- Neither category awards XP or reaches the server, so Writing on the Dashboard reflects **Kanji only**.
- The Kanji card counts and shows nothing about progress.

---

## 4. Curriculum and the level system

**What exists:** almost nothing on the client.

- `/dashboard/curriculum` is a static placeholder (`app/dashboard/curriculum/page.tsx`). There is **no pentagon, no skill nodes, no progress glow, no percentages, no clicking a node to open a skill, and no unlocking.**
- `src/features/curriculum/lesson-view.tsx` is an orphaned, static lesson page. Nothing imports it, it reads `lib/constants.ts` and `types/index.ts` (also unused elsewhere), and its back button goes nowhere.
- `features/curriculum/api.ts` is the shared data layer: `getLevels`, `getCourses`, `getLessons`, `getLesson`, and `getLevelLessons(levelName)`.

**How lesson access is derived from level today:**

- **It isn't.** Every skill page calls `getLevelLessons` with a hardcoded `'N5'`:
  - `vocabulary-view.tsx:21`
  - `reading-view.tsx:78`
  - `kaiwa-practice.tsx:105`
  - `kanji-canvas.tsx:35`
  - `listening-view.tsx:15`
  - `writing-view.tsx:20`
  - `dashboard-view.tsx:23`

  The user's `currentLevel` is only *displayed*, on Profile (`profile-view.tsx:86,103`).
- **Is it centralized?** Partly. The "lessons at level X" query is one shared function, `getLevelLessons`. But *which* level is not centralized: seven copies of the constant decide it. There is no shared "lessons this user can access" function, on the client or the server.
- **Server.** `GET /levels`, `/courses?levelId`, `/courses/{id}/lessons` and `/lessons/{id}` check only that the user is signed in (`server/app/api/v1/courses.py:35-77`). There is no level gating.
- **Direct URLs.** No lesson or level gating exists anywhere, so any user can fetch any lesson by ID. Skill pages aren't per-level URLs at all.
- **Other gates on lessons.** None in practice.
  - `Lesson.status` and `Course.status` exist (`server/app/models/course.py:24,41`) but no query filters on them.
  - Hearts, gems and hearts regeneration exist (`server/app/services/gamification.py`, `/gamification/*`) but gate nothing, and the client never calls them.
  - `getLevelLessons` only reads **the first course** at a level (`features/curriculum/api.ts:31-37`), so a second course's lessons would be invisible. That's an accidental gate to fix.
- **Unlocking the next level.** Not implemented. The only trace is a comment describing a planned "level-up-unlock check" (`server/app/models/activity.py:1-5`).

**Leftover onboarding and placement test code:**

- There is **no placement test** in either the client or the server.
- `/onboarding` (`app/onboarding/page.tsx`, `features/onboarding/onboarding-view.tsx`) is a 3-step questionnaire: study reason, **target** level (beginner to N1) and daily minutes. It posts to `POST /onboarding`, which stores `target_level`, `study_intention` and `daily_study_minutes` in `learner_profile` and sets `is_onboarded` (`server/app/api/v1/onboarding.py`). It **never sets `current_level_id`**.
- **It is reachable:**
  - signup always redirects to `/onboarding` (`app/(auth)/signup/page.tsx:28`)
  - login redirects there whenever `isOnboarded` is false (`app/(auth)/login/page.tsx:30-34`)
  - it has a Skip button that goes to `/dashboard`.
- `study-reasons.ts` is also used by Profile (`profile-view.tsx:16`), so it isn't dead.
- **A new user's level:** registration doesn't set `current_level_id` (`server/app/services/auth.py:79-84`), so new users have **no level**: Profile shows "Not set", while every page still shows N5 content.

---

## 5. Cross-page consistency

**One source of truth for progress?** No.

| Surface | What it calls "progress" | Source |
|---|---|---|
| Dashboard | XP per skill, scaled to the highest skill; XP per day | `GET /users/me/dashboard`, summed from `activity_log` (`server/app/api/v1/users.py:37-77`) |
| Profile | Total XP, streak, current and target level; a fake weekly plan | `GET /users/me/profile`, plus the hardcoded `WEEKLY_PLAN` |
| Curriculum | Nothing | — |
| Vocabulary | The SRS due queue | `vocabulary_review` rows |
| Reading, Speaking, Kanji | "Passed" (server-side, first pass earns XP) | `*_attempt` tables |
| Listening, Writing (sentence and paragraph) | Done and score per exercise | **Client state only** |

There is no per-lesson or per-skill completion percentage anywhere. XP is not completion: a user can earn lots of XP from SRS reviews without completing anything.

**Duplicated code:**
- The `LEVEL = 'N5'` constant and inline `'N5'`, 7 times (section 4).
- `const errorText = …`, 5 copies: `listening/use-listening.ts`, `reading-view.tsx`, `kaiwa-practice.tsx`, `vocabulary-view.tsx`, `writing/use-writing.ts`.
- The results card with the emerald top bar, built by hand in `vocabulary-view.tsx`, `reading-view.tsx` and `kaiwa-practice.tsx`. Listening and Writing use the shared `components/practice/score-card.tsx`.
- Loading and error placeholders built inline on every older page. The newer pages use `components/practice/states.tsx`.
- `getLevelLessons` runs one request per lesson (`features/curriculum/api.ts:30`), and **each page refetches it independently**, with no shared cache. Dashboard, Vocabulary, Reading, Kaiwa, Kanji, Listening and Writing each pay for it.

**Dead routes and code:**
- `features/curriculum/lesson-view.tsx`, `lib/constants.ts`, `types/index.ts`: unused.
- `app/api/webhooks/route.ts`: a stub.
- `app/admin/page.tsx`: mock and unprotected.
- Dependencies `@google/genai` and `react-markdown`: not imported anywhere in `src/`.
- Server endpoints with no client caller: `POST /speaking/kaiwa`, `GET /gamification/status`, `POST /gamification/hearts/refill`, `GET /listening/practices/{id}`, `POST /listening/attempts`.

**Theme and layout inconsistencies:**

| Page | How it renders inside the dashboard layout |
|---|---|
| Vocabulary, Kanji, Listening, Writing | Inline, `max-w-4xl` or `max-w-5xl mx-auto` |
| Kaiwa | `fixed inset-0 z-100`: covers the sidebar and header, with its own "Mojo" header (`kaiwa-practice.tsx:336`) |
| Reading | `min-h-screen` with its **own sticky header inside** the dashboard header, so two headers stack (`reading-view.tsx:219-242`) |
| Dashboard, Profile, Settings | Inline, full width |

Other inconsistencies:
- Settings uses its own heading scale (`text-3xl font-bold tracking-tighter`), unlike the skill pages' `font-black tracking-tight`.
- The sidebar is fixed at `w-64` and isn't responsive.
- The header search box and bell aren't wired to anything.

---

## 6. Removal plan (nothing removed by this review)

**Live Call.** Already done during the review, all uncommitted: the nav item in `app/dashboard/layout.tsx`, the `Video` icon import, the `app/dashboard/live/` route, and `src/features/live/live-call.tsx`. Lint on the edited layout is clean.

| Remaining | Action |
|---|---|
| `src/app/page.tsx:133` "Live Scenarios" | Marketing copy only. Check whether it refers to the call; reword if so. |
| Commit | Commit the deletions so the removal is recorded. |
| Server | Nothing to remove: no Live or VIP routes, models or migrations exist. |
| Dependencies | None. |

**Kaiwa typing fallback** (all in `src/features/speaking/kaiwa-practice.tsx`):

| Lines | What | Action |
|---|---|---|
| 15 | `Keyboard` icon import | Remove |
| 86–87 | `manualInput` and `showManualInput` state | Remove |
| 221 | `setManualInput('')` in `runConversationTurn` | Remove |
| 245–249 | `handleManualSubmit` | Remove |
| 583–601 | The manual input panel (input with a Vietnamese placeholder, "Ví dụ: …", and Send) | Remove |
| 646–657 | The "Enter Text" toggle button | Remove |
| 238–243, 604–615 | `simulateUserSpeech`, the dev-only "Simulate" button | Keep (hidden in production) or remove. It submits the expected text as the transcript. |
| 299, 307–310 | No speech recognition support, and mic errors | **Add** a visible message and a fallback (see the spec gaps). This is not a removal. |

Server side, there's nothing to remove. But note that `POST /speaking/attempts` and `POST /speaking/pronunciation` accept a **text transcript** (`server/app/schemas/speaking.py:39-43`), so the server can't tell speech from typing. Removing the client UI doesn't stop typed input at the API.

Dependencies: none (the icons come from `lucide-react`, which is still used).

---

## 7. Data the server must provide

Existing endpoints are marked ✅. Everything else is new.

| Page | Needs |
|---|---|
| **All pages** | ✅ `GET /users/me`. **New:** the user's current level and the levels they can access, from one server-side rule, ideally included in `/users/me` or `/users/me/progress`. All curriculum endpoints should enforce the same rule. |
| **Curriculum** | **New** `GET /users/me/progress?level=N5`: for each of the 5 skills, `completed`, `total` and `percent`, plus level status (`locked`, `in_progress`, `completed`) and the next level's status. Optionally a per-lesson completed flag for each skill if lessons are listed (see the spec gaps). |
| **Dashboard** | ✅ `/users/me/dashboard` (XP per day and per skill, streak). Add the per-skill percent from the progress endpoint (one source of truth), "continue learning" (the next incomplete lesson), the SRS due count, and real "next" Kaiwa and Reading items instead of hardcoded cards. |
| **Profile** | ✅ `/users/me/profile`. **New:** `PATCH /users/me/profile` for goals and preferences (target level, daily minutes, study reason, interface language); weekly plan or actual minutes per day if the Weekly panel stays. |
| **Vocabulary** | ✅ queue, lesson words, reviews. **New:** an SRS insert endpoint, or a server-side insert on Reading completion; the due count; per-lesson completion. |
| **Listening** | **New:** lessons → exercises by category; video exercises (`videoUrl`, `clipStart`, `clipEnd`, context lines, target blank with `acceptedAnswers` and explanation); dialogue exercises (`audioUrl`, lines with `start`/`end`, segments with blanks); an attempt endpoint that grades blanks on the server and awards XP. The existing multiple-choice `/listening/practices` endpoint doesn't fit this design. |
| **Reading** | ✅ passage and attempts. Add: the vocabulary that a passage introduces (passage → vocab links) and SRS enrolment on completion. Drop or flag the non-multiple-choice question kinds, and stop grading short answers in the client. |
| **Speaking** | ✅ dialogues, attempts, pronunciation. Add a per-lesson completion flag. The policy for users who can't use the mic needs an endpoint or flag (see the spec gaps). |
| **Writing: Kanji** | ✅ `/writing/kanji/{id}`, `/writing/evaluations`. Add a per-lesson list (currently it takes every kanji practice of every N5 lesson). |
| **Writing: Sentence and Paragraph** | **New:** exercises per lesson (the union in `features/writing/types.ts`), an attempt endpoint that grades blanks and ordering on the server, and `POST /writing/guided` returning `WritingFeedback` from a real grader (Gemini). Award XP to `writing`. |

---

## 8. Prioritized next steps

1. **Decide the level and progress model** (answer the spec gaps below), then build one server-side `accessible_levels(user)` and `skill_progress(user, level)`. Expose them, and gate the curriculum endpoints with them. This unblocks Curriculum, Dashboard and every hardcoded `'N5'`.
2. **Give new users a level.** Default `current_level` to N5 at registration (or on first `GET /users/me`), with a `set_level(user, level, source)` the placement test can call later.
3. **Replace the hardcoded `'N5'`** in the 7 places with one client hook (`useCurrentLevel()` / `useAccessibleLessons()`) that reads the server's answer, and cache `getLevelLessons` (it's N+1 per page today).
4. **Build the Curriculum page**: pentagon, 5 nodes with a percentage and a glow, the level in the centre, a click opens the skill, and next-level unlocking driven by the progress endpoint.
5. **Kaiwa**: remove the typing fallback, and add explicit "microphone denied" and "unsupported browser" states with the policy chosen below.
6. **Commit the Listening and Writing work**, then add their server schemas and attempt endpoints so they earn XP and count towards progress. Add the media and real timestamps.
7. **Reading**: enrol passage vocabulary into SRS on completion; restrict to multiple choice (or grade on the server).
8. **Dashboard and Profile**: replace the hardcoded cards and weekly plan with real data, wire "Continue Learning", and make goals and preferences editable. Fold Settings preferences into Profile, or give them real toggles.
9. **Clean-up**: commit the Live Call deletions; delete `lesson-view.tsx`, `constants.ts` and `types/index.ts`; decide on `/admin` (protect it or remove it) and `/api/webhooks`; drop `@google/genai` and `react-markdown` if they stay unused; remove the "PRO SUBSCRIPTION / Upgrade" box and the "premium" copy (free-only scope).
10. **Consistency**: move the older pages onto the shared `components/practice/*` (score card, states, errorText); make Kaiwa and Reading render inside the layout like the other skills; make the sidebar responsive.
11. **Confirm `npm run build`** on a machine that allows it (this environment couldn't run it).

---

## Spec gaps

Each gap lists what the code does now, then my recommended answer.

**1. What counts as completing a lesson in each skill?**
- **Now:** nothing defines "lesson complete". The server records attempts and awards XP once per item on first pass:
  - Reading passage: score ≥ 70% (`server/app/services/practice.py:7`, `reading.py:63`)
  - Speaking dialogue: average AI score ≥ 70 (`speaking.py:67-76`)
  - Kanji practice: score ≥ 60 (`WRITING_PASS_SCORE`, `server/app/api/v1/writing.py:26`). Note that this is a different bar from the 70 used elsewhere.
  - Vocabulary: each review gives XP only when the card is due (`vocabulary-view.tsx:129-130`); there is no lesson-level notion.
  - Listening and Writing (sentence and paragraph): client-only "done".
- **Recommend:** a lesson is complete in a skill when **every practice item of that skill in the lesson has been passed at least once**:
  - Reading: every passage ≥ 70%.
  - Listening: every exercise ≥ 70% of blanks.
  - Speaking: every dialogue ≥ 70.
  - Writing: every sentence and paragraph exercise ≥ 70%, with guided writing counting as done once feedback is received, plus the kanji items (see gap 2).
  - **Vocabulary:** every word in the lesson has been reviewed at least once *and* rated above "again", i.e. it has entered SRS and was recalled once. Don't tie completion to SRS maturity, or completion would undo itself whenever a card lapses.

**2. Does Kanji Practice count towards Writing progress?**
- **Now:** Kanji is the only Writing activity that reaches the server and awards `writing` XP. Sentence and Paragraph Writing don't.
- **Recommend:** yes. Treat the kanji items in a lesson as Writing items, alongside sentence and paragraph exercises, so a lesson with only kanji can still be completed in Writing.

**3. If lessons are added later, does a user's percentage drop? Unlocked levels must not re-lock.**
- **Now:** there are no percentages and no unlocking.
- **Recommend:** compute the percentage live, so adding lessons lowers it. That's honest, and it shows new content. Store unlocking as a fact (`user_level_unlock(user, level, unlocked_at)`) that is never recomputed or revoked. Unlocking checks "all 5 skills = 100%" at the moment of completion and writes the row once.

**4. While the placement test is disabled, what level does a new user get?**
- **Now:** none (`current_level_id` is `NULL`; `services/auth.py:79-84`). The UI shows "Not set" on Profile but serves N5 content everywhere.
- **Recommend:** N5, set by the server at registration through the same `set_level()` the test will later call (`source = 'default' | 'placement'`). Don't infer it from the onboarding *target* level: that's a goal, not a placement.

**5. When the test places someone at N3, are N5 and N4 accessible, and do they count as completed?**
- **Now:** not applicable (there's no gating).
- **Recommend:** accessible, yes: access is "every level ≤ your level". Completed, no. Show N5 and N4 as **unlocked but not completed** (their real percentages), so the Dashboard and Curriculum only claim what the user actually did. If you want, mark them "placed out" visually without inflating the percentages.

**6. Can users revisit earlier levels after moving up?**
- **Now:** everything is N5, so the question doesn't arise.
- **Recommend:** yes. Give the Curriculum centre a level switcher listing every unlocked level. Practising an earlier level still earns XP and still raises that level's percentage.

**7. Does Curriculum list individual lessons, or only the 5 skills?**
- **Now:** neither (it's a placeholder).
- **Recommend:** only the 5 skills on the pentagon, as specified. Clicking a node opens the skill page, which already lists that level's lessons as sections. One list per skill avoids two navigation paths to the same content.

**8. With typing removed, what happens if the mic is denied or speech recognition is unsupported?**
- **Now:** with no `SpeechRecognition` the setup returns early (`kaiwa-practice.tsx:299`), and the mic button silently does nothing. When the mic is denied, `onerror` logs to the console and resets `isRecording` (`:307-310`), so the user sees nothing.
- **Recommend:**
  - Detect both cases and show a clear message (browser support, how to grant mic permission) with "Try again".
  - So nobody is permanently blocked from 100%, give Speaking a **"can't speak right now" skip** per dialogue. It lets the user listen and shadow, marks the dialogue "completed (listened)" without XP, and counts it towards completion.
  - Optionally cap how many skips count. This keeps typing removed while honouring the 100% requirement.

**9. When are Reading words added to SRS, and how are words already in the queue handled?**
- **Now:** never. The reading attempt doesn't touch vocabulary (`server/app/api/v1/reading.py`); words enter SRS only on their first review in a Vocabulary deck (`server/app/api/v1/vocabulary.py`, "New cards enter the schedule the first time they are reviewed").
- **Recommend:** on **completion** (a passed attempt), not on open, so skimming doesn't flood the queue. Create a `vocabulary_review` row due now for each passage word the user has no row for yet. Leave existing rows alone: don't reset their schedule. Do it on the server in the same transaction as the attempt.

**10. How are streaks counted?**
- **Now:** in `award_xp` (`server/app/services/gamification.py:23-37`). If the previous activity date was yesterday the streak goes up by 1; if it was today, nothing changes; otherwise it resets to 1. Only activities that **award XP > 0** count, so re-doing an already-passed lesson, or reviewing a card that isn't due, doesn't keep a streak alive. The date is the server's UTC date. The streak is never reset when it is *read*, so a broken streak still shows its old value until the next XP-earning activity. Listening and Writing (sentence and paragraph) never count.
- **Recommend:**
  - Count any completed practice, even with 0 XP.
  - Use the user's local day (store a timezone).
  - Compute "current streak" on read: show 0 if the last activity was before yesterday.
