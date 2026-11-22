# Content data format

**Status: in use.** This describes how curriculum content (lessons and every practice in them) is written
and loaded. The checks and the importer live in `app/services/content/` (`files.py`: schema and checks;
`importer.py`: writing to the database), run by `scripts/content.py`. Decisions are listed at the end.

All content, the demo lessons included (`content/n5/foundation`, `content/n4/business`), is loaded from
these files by an importer that **adds and updates, never wipes**. `make seed` only adds demo users.

## Principles

1. **One file per lesson.** A lesson file holds everything practised in that lesson, across all five
   skills. Files are JSON (UTF-8), so they diff cleanly and can be checked against a JSON Schema in the editor.
2. **English is the only translation language.** Every `meaning`, `translation`, `en`, `explanation` and
   instruction is English. Content is never translated into Vietnamese or any other language.
3. **Stable keys, not database ids.** Every course, lesson and practice item has a `key`. Re-importing a
   file updates the rows with the same keys, so fixing a typo keeps every learner's attempts, XP and progress.
   Never reuse a key for different content; never change a key just to rename something (change `title`).
4. **Validation before anything is written.** The importer checks every file first and writes nothing if
   any check fails. Errors name the file and the path inside it (e.g. `n5/basics/01-greetings.json:
   reading[0].questions[2]: no option matches the answer "ベトナム"`).
5. **Answers stay on the server.** Nothing here changes what learners see: answers are never sent to the
   client before an attempt (see `app/schemas/practice.py`).

## Layout

```text
server/content/
├── n5/                          # one folder per level: n5, n4, n3, n2, n1
│   ├── basics/                  # one folder per course
│   │   ├── course.json          # the course itself
│   │   ├── 01-greetings.json    # lessons; the file name is for humans, `order` decides the sequence
│   │   └── 02-numbers.json
│   └── daily-life/
│       ├── course.json
│       └── ...
└── n4/
```

Media files are not stored here; see "Media".

The level comes from the top folder. Levels themselves (N5–N1) are reference data seeded by a migration
and are not part of the content files.

## `course.json`

```json
{
  "key": "n5-basics",
  "title": "JLPT N5 Foundation",
  "order": 1
}
```

| Field   | Required | Notes |
|---------|----------|-------|
| `key`   | yes      | Unique across all content. Lowercase, digits and `-`. |
| `title` | yes      | Shown to learners. |
| `order` | yes      | Position among the level's courses (1, 2, …). |

## Lesson file

Top level:

| Field              | Required | Notes |
|--------------------|----------|-------|
| `key`              | yes      | Unique across all content, e.g. `n5-basics-greetings`. |
| `title`            | yes      | |
| `summary`          | no       | One or two sentences about what the lesson covers. |
| `order`            | yes      | Position in the course. |
| `estimatedMinutes` | no       | Shown on lesson cards. |
| `vocabulary`       | no       | List of words (below). |
| `reading`          | no       | List of passages. |
| `dialogues`        | no       | List of Kaiwa dialogues. |
| `kanji`            | no       | List of kanji to write. |
| `listening`        | no       | List of listening exercises. |
| `writing`          | no       | List of writing exercises. |

Every practice item has a `key` that is unique **among its kind in its lesson** (a word and a kanji can
both be `一`; the importer prefixes the lesson key and the kind), and an optional `xp` that overrides the default reward. New items are shown in the order they appear
(see "Reordering" for existing ones).

### `vocabulary`

```json
{ "key": "namae", "kanji": "名前", "kana": "なまえ", "romaji": "namae", "meaning": "name",
  "example": "お名前は何ですか。", "exampleTranslation": "What is your name?" }
```

| Field                | Required | Notes |
|----------------------|----------|-------|
| `key`                | no       | Defaults to `kanji`, or `kana` when there is no kanji. |
| `kanji`              | no       | Omit for words normally written in kana (こんにちは). |
| `kana`, `romaji`, `meaning` | yes | |
| `example`, `exampleTranslation` | no | |
| `xp`                 | no       | Default 5. |

A passing reading attempt adds the lesson's words **that appear in the passage** to the learner's review
queue. A word is found by its kanji form when it has one, otherwise by its kana, so write passages with
the same form as the vocabulary entry (名前, not なまえ, if the entry has kanji).

### `reading`

```json
{
  "key": "intro",
  "title": "はじめまして",
  "paragraphs": [
    "はじめまして。私はアンです。ベトナムから来ました。",
    "大学の学生です。日本語を勉強しています。"
  ],
  "translation": [
    "Nice to meet you. I'm An. I came from Vietnam.",
    "I'm a university student. I'm studying Japanese."
  ],
  "questions": [
    { "question": "アンさんはどこから来ましたか。", "options": ["日本", "ベトナム", "中国", "アメリカ"], "answer": "ベトナム" }
  ]
}
```

| Field         | Required | Notes |
|---------------|----------|-------|
| `paragraphs`  | yes      | One string per paragraph (no `\n` inside strings). |
| `translation` | no       | English, same number of entries as `paragraphs`; shown per paragraph. |
| `questions`   | yes      | At least one. Multiple choice only. |
| `questions[].options` | yes | 2–6 distinct options; 4 is the norm. |
| `questions[].answer`  | yes | The text of the correct option, exactly as written in `options`. |
| `xp`          | no       | Default 10. |

The pass mark is 70% of the questions. With 3 questions, one mistake (2 of 3, 67%) fails the passage;
with 4 or 5 questions, one mistake still passes. Prefer 4 or 5.

### `dialogues` (Kaiwa)

```json
{
  "key": "classmate",
  "title": "Meeting a classmate",
  "description": "Introduce yourself to a new classmate on the first day.",
  "lines": [
    { "speaker": "A", "ja": "はじめまして。田中です。", "romaji": "Hajimemashite. Tanaka desu.", "en": "Nice to meet you. I'm Tanaka." },
    { "speaker": "B", "ja": "はじめまして。アンです。", "romaji": "Hajimemashite. An desu.", "en": "Nice to meet you. I'm An." }
  ]
}
```

- **Who the learner plays:** by default the first line's speaker is the partner (the app), and the learner
  speaks every other speaker's lines. When the learner's character speaks first (asking a stranger for
  directions), name it with `"learner": "You"`: the learner then speaks that speaker's lines and the app
  speaks everyone else's. The score covers all of the learner's lines, so a dialogue needs at least two
  speakers, and `learner` must be one of them.
- `romaji` is required: it is used to rate pronunciation.
- `xp`: default 15.

### `kanji`

```json
{ "key": "hito", "kanji": "人", "meaning": "person", "difficulty": "easy" }
```

| Field        | Required | Notes |
|--------------|----------|-------|
| `kanji`      | yes      | The character(s) to write; one character per item is recommended. |
| `meaning`    | yes      | Shown as the item title. |
| `difficulty` | no       | `easy`, `medium` or `hard`. |
| `xp`         | no       | Default 10. Passed at an AI handwriting score of 60. |

### `listening`

Two modes. Both use **blanks**, which the learner fills by typing what they hear.

A blank:

```json
{ "answer": "はじめまして", "accepted": ["初めまして"], "explanation": "…" }
```

- `answer` is the form revealed after the attempt; `accepted` lists other spellings (kanji/kana variants).
- Matching ignores width (ｺｰﾋｰ = コーヒー), katakana vs hiragana, spaces and all punctuation.
- Blank ids are generated by the importer; you don't write them.

**Video** (dictate one sentence from a clip):

```json
{
  "key": "intro-video", "mode": "video", "title": "Self-introduction at school",
  "media": "listening/greetings-introduction.mp4", "poster": "listening/greetings-introduction.jpg",
  "clip": { "start": 0, "end": 18 },
  "contextBefore": ["A：はじめまして。田中です。"],
  "target": { "answer": "はじめまして、リンです。", "accepted": ["はじめまして、りんです。"] },
  "contextAfter": ["A：こちらこそ、よろしく。"],
  "translation": "Nice to meet you, I am Linh."
}
```

**Dialogue** (an audio conversation with gaps in some lines):

```json
{
  "key": "classmate-audio", "mode": "dialogue", "title": "Meeting a classmate",
  "media": "listening/greetings-classmate.mp3",
  "lines": [
    { "speaker": "A", "start": 0, "end": 2.5,
      "text": ["{{おはよう}}ございます。"], "translation": "Good morning." },
    { "speaker": "B", "start": 2.5, "end": 6.5,
      "text": ["おはようございます。", { "answer": "はじめまして" }, "。山田です。"] }
  ]
}
```

- `text` is a list of plain strings and blanks. As a shorthand, `{{…}}` inside a string is a blank whose
  answer is the text between the braces (`"{{おはよう}}ございます。"`). Use the object form when a blank
  needs `accepted` or `explanation`.
- Times are seconds from the start of the media file. Lines must be in order and must not overlap. (They
  are not yet checked against the media's length.)
- `xp`: default 10. Passed at 70% of blanks correct.

### `writing`

Four types. All but `guided-writing` are graded on the server and count towards Writing progress.

**`fill-blank`** (a sentence with one or more gaps; grammar particles, conjugations):

```json
{ "key": "topic-wa", "type": "fill-blank", "title": "The topic particle",
  "instruction": "Fill in the particle.",
  "text": ["私", { "answer": "は", "explanation": "は marks the topic." }, "学生です。"],
  "translation": "I am a student." }
```

**`ordering`** (arrange tiles into a sentence):

```json
{ "key": "coffee", "type": "ordering", "title": "Build the sentence",
  "tiles": ["私は", "毎朝", "コーヒーを", "飲みます"],
  "accepted": ["私は毎朝コーヒーを飲みます。", "毎朝私はコーヒーを飲みます。"],
  "explanation": "The verb comes last; a time word can go before or after the topic.",
  "translation": "I drink coffee every morning." }
```

- `tiles` are in answer order; learners see them shuffled.
- `accepted[0]` must be the tiles joined in order (final punctuation aside); it is the answer revealed.

**`paragraph-cloze`** (a short paragraph with several gaps):

```json
{ "key": "self-intro", "type": "paragraph-cloze", "title": "A self-introduction",
  "focus": "です · から · で",
  "text": ["はじめまして。リン", { "answer": "です" }, "。ベトナム", { "answer": "から" }, "来ました。"],
  "wordBank": ["です", "から", "で", "に"],
  "translation": "Nice to meet you. I'm Linh. I came from Vietnam." }
```

- `wordBank` (shown in Easy mode) must contain every answer; extra words are distractors.

**`guided-writing`** (free writing with a checklist; feedback only, never scored):

```json
{ "key": "intro-free", "type": "guided-writing", "title": "Introduce yourself",
  "prompt": "自己紹介を書いてください。名前、出身、趣味を入れてください。",
  "promptTranslation": "Write a self-introduction: your name, where you are from, a hobby.",
  "requirements": [
    { "key": "desu", "kind": "grammar", "label": "Nは〜です", "detect": ["です"] },
    { "key": "shumi", "kind": "vocabulary", "label": "趣味（しゅみ）", "detect": ["趣味", "しゅみ"] }
  ],
  "sentences": { "min": 3, "max": 5 },
  "sampleAnswer": "はじめまして。リンです。ベトナムから来ました。趣味は音楽を聞くことです。" }
```

- `detect`: substrings that count as using the requirement.

`xp` for any writing exercise: default 10.

## Rules the importer checks

Errors stop the import; warnings are reported and the import goes ahead.

**Errors**
- Unknown fields, missing required fields, wrong types (the files are validated against the same Pydantic
  models the API uses).
- Duplicate keys: course and lesson keys across all content; item keys of the same kind within a lesson.
- Reading: an `answer` that isn't one of its `options`; duplicate options; `translation` with a different
  number of entries than `paragraphs`.
- Dialogue: fewer than two speakers; a `learner` who speaks no line.
- Listening: a line or clip that ends before it starts or overlaps the previous line; an exercise with no
  blanks.
- Writing: an exercise with no blanks (`fill-blank`, `paragraph-cloze`); a word bank missing an answer;
  `accepted[0]` of an `ordering` exercise that isn't its tiles in order.
- Removing something learners have already practised (see "Updating content").

**Warnings**
- A level where one of the five skills has no items at all. A skill with no items counts as 0% and
  **blocks unlocking the next level**, so every level needs content in all five skills before learners
  can move past it.
- A reading passage that contains none of its lesson's vocabulary (so passing it adds no words to review).
- A reading passage with fewer than 4 questions (one mistake then fails it).
- A media file missing from the local media folder (`--media-dir`). It is a warning, not an error, so
  content can be imported before its media is ready; the exercise is there but its player has nothing to play.

## Updating content

- **Changing text** (a typo, a better translation, a new accepted answer): edit the file and import again.
  Rows are matched by key and updated in place; learners keep their history.
- **Adding** items, lessons or courses: add them and import. New items lower a level's percentage for
  learners who were at 100%, but never re-lock a level (unlocking is permanent).
- **Reordering**: change `order` (courses, lessons) or the position in the list (listening and writing
  exercises). Vocabulary, reading passages, dialogues and kanji have no sort column yet: they keep the
  order in which they were first imported, so reordering existing ones has no effect.
- **Removing** an item, lesson or course: the importer reports content that exists in the database but no
  longer in the files and leaves it alone. Deleting it is a separate, explicit step, refused for anything a
  learner has an attempt on.
- Reading questions and options are matched by position. Adding a question at the end is safe; removing or
  reordering questions of a passage that learners have answered is refused, because saved answers point at
  them. Change the passage's `key` to publish a new version instead.

## Media

Video, audio and poster images live in **Cloudflare R2**, not in git. In content files, `media` and
`poster` are paths inside the bucket (`listening/greetings-introduction.mp4`); the server turns them into
URLs with one setting, `MEDIA_BASE_URL` (the bucket's public custom domain, served through Cloudflare's CDN):
with `MEDIA_BASE_URL=https://media.example.com`, learners get `https://media.example.com/listening/…`.
Moving to another host later means changing that setting, not the content. A full `https://` URL in a
file is used as it is.

- Bucket layout mirrors the skill: `listening/…` for clips and audio, `listening/posters/…` for images.
- Files are uploaded with any S3-compatible tool (e.g. `rclone`) before the content that uses them is
  imported. `make content-check` only checks files in a local folder (`client/public` for now); checking
  the bucket itself is not built yet.
- Prefer MP4 (H.264 + AAC) for video and MP3 or M4A for audio, so every browser can play them.
- Only use media you have the rights to publish. Record the source and licence of every file next to it in
  the bucket (`listening/greetings-introduction.mp4.txt`), so it can be checked or replaced later.

Until the bucket exists, files can go under `client/public/` with `MEDIA_BASE_URL` left empty (the
default), so paths are served from the site root (`listening/x.mp4` → `/listening/x.mp4`). The demo
lessons' media files don't exist yet, so `make content-check` warns about them.

## Workflow

```bash
make content-check        # validate every file; prints errors and warnings, writes nothing
make content-import       # validate, then add/update in one transaction; prints what changed
```

Both read `server/content` and, until media moves to R2, check media files against `client/public`. To
check another folder: `python -m scripts.content check --dir PATH [--media-dir PATH]` (from `server/`).

`content-import` prints, per kind, how many rows it created and updated, the keys that are in the
database but no longer in the files (left as they are), and how many rows have no content key at all
(content loaded before keys existed). If anything would break existing learner data, it prints why and
writes nothing.

A fresh database: `make migrate`, `make content-import`, then `make seed` for the demo users.
`make seed-reset` deletes every user and their progress and adds the demo users again; content stays.

## Decisions

1. **Translation language: English only.** Vietnamese translations are dropped everywhere and never added
   again. The existing Vietnamese columns (`reading_passage.content_vietnamese`,
   `listening_practice.transcript_vietnamese`) were renamed to `translation` / `transcript_translation`
   and emptied; the demo passages carry English translations in their lesson files.
2. **Media storage: Cloudflare R2**, served from a custom domain through the CDN (see "Media").
   The database is hosted on **Supabase, used as Postgres only**: authentication stays in this server
   (`services/auth.py`) and files stay in R2. Connect through the direct or session-mode connection string;
   Supabase's transaction pooler (port 6543) breaks asyncpg's prepared statements unless the statement cache
   is turned off.
3. **File format: JSON.**
4. **No drafts.** Whatever is imported is live for learners; content is reviewed in the files (and with
   `make content-check`) before it is imported.
