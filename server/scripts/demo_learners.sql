-- Demo learners for the admin portal: 36 learners and one more admin, with a spread of sign-up dates and study
-- habits, a few new sign-ups (some not onboarded yet) and three disabled accounts. Every account's password is
-- password123; emails end in @demo.mojo.io.
--
-- Progress is real and follows the curriculum, as if each learner had used the app: on each day they practised
-- they passed the next items in lesson order (flashcards, reading, listening, Kaiwa, kanji, writing), each
-- stored as a passing attempt that earned its XP and logged its activity. Lessons before a learner's place are
-- complete; the one they're on is partly done. A learner reaches N4 only by completing all of N5, as in the
-- app, so N4 learners have N5 at 100%. XP, streaks and last logins are worked out from that activity.
--
-- Run after `make migrate content-import`, in Supabase's SQL Editor or with psql. Running it again replaces
-- the demo accounts (and everything they did) with a fresh copy; other accounts are never touched.
-- Days are UTC days, like the app's.

begin;

do $$
begin
  if not exists (select 1 from vocabulary) then
    raise exception 'There are no lessons yet. Run make content-import first.';
  end if;
end $$;

create extension if not exists pgcrypto;  -- crypt()/gen_salt() for bcrypt hashes; already on Supabase
select setseed(0.42);                     -- the same "random" data on every database

-- Replace earlier demo accounts. Their rows don't cascade, so they go first.
create temp table old_demo on commit drop as select id from "user" where email like '%@demo.mojo.io';
delete from reading_attempt_answer
  where attempt_id in (select id from reading_attempt where user_id in (select id from old_demo));
delete from reading_attempt where user_id in (select id from old_demo);
delete from listening_exercise_attempt where user_id in (select id from old_demo);
delete from dialogue_attempt where user_id in (select id from old_demo);
delete from kanji_practice_attempt where user_id in (select id from old_demo);
delete from writing_exercise_attempt where user_id in (select id from old_demo);
delete from vocabulary_review where user_id in (select id from old_demo);
delete from activity_log where user_id in (select id from old_demo);
delete from learner_profile where user_id in (select id from old_demo);
delete from auth_session where user_id in (select id from old_demo);
delete from "user" where id in (select id from old_demo);

create temp table demo_learner on commit drop as
with people (full_name, handle, role) as (
  values
    ('Nguyễn Minh Anh', 'minhanh.nguyen', 'learner'),
    ('Trần Quốc Bảo', 'quocbao.tran', 'learner'),
    ('Lê Thu Hà', 'thuha.le', 'learner'),
    ('Phạm Đức Huy', 'duchuy.pham', 'learner'),
    ('Hoàng Gia Linh', 'gialinh.hoang', 'learner'),
    ('Vũ Thanh Tùng', 'thanhtung.vu', 'learner'),
    ('Đặng Khánh Vy', 'khanhvy.dang', 'learner'),
    ('Bùi Hải Nam', 'hainam.bui', 'learner'),
    ('Đỗ Ngọc Mai', 'ngocmai.do', 'learner'),
    ('Ngô Tuấn Kiệt', 'tuankiet.ngo', 'learner'),
    ('Dương Phương Thảo', 'phuongthao.duong', 'learner'),
    ('Lý Hoàng Long', 'hoanglong.ly', 'learner'),
    ('Phan Bảo Ngọc', 'baongoc.phan', 'learner'),
    ('Võ Minh Khoa', 'minhkhoa.vo', 'learner'),
    ('Trịnh Mỹ Linh', 'mylinh.trinh', 'learner'),
    ('Huỳnh Anh Thư', 'anhthu.huynh', 'learner'),
    ('Mai Xuân Trường', 'xuantruong.mai', 'learner'),
    ('Cao Thùy Dung', 'thuydung.cao', 'learner'),
    ('Tanaka Haruto', 'haruto.tanaka', 'learner'),
    ('Suzuki Yui', 'yui.suzuki', 'learner'),
    ('Kim Min-jun', 'minjun.kim', 'learner'),
    ('Park Ji-woo', 'jiwoo.park', 'learner'),
    ('Chen Wei', 'wei.chen', 'learner'),
    ('Lin Mei', 'mei.lin', 'learner'),
    ('Somchai Wong', 'somchai.wong', 'learner'),
    ('Maria Santos', 'maria.santos', 'learner'),
    ('Lucas Silva', 'lucas.silva', 'learner'),
    ('Emma Wilson', 'emma.wilson', 'learner'),
    ('Oliver Brown', 'oliver.brown', 'learner'),
    ('Sophie Martin', 'sophie.martin', 'learner'),
    ('Lukas Becker', 'lukas.becker', 'learner'),
    ('Anna Kowalska', 'anna.kowalska', 'learner'),
    ('Diego Ramírez', 'diego.ramirez', 'learner'),
    ('Aisha Rahman', 'aisha.rahman', 'learner'),
    ('Arjun Mehta', 'arjun.mehta', 'learner'),
    ('Nadia Petrova', 'nadia.petrova', 'learner'),
    ('Satō Yuki', 'yuki.sato', 'admin')
),
numbered as (
  select *, row_number() over () as n, random() as r_level, random() as r_engage, random() as r_age, random() as r_misc
  from people
)
select
  n,
  full_name,
  handle,
  handle || '@demo.mojo.io' as email,
  role,
  -- The first six learners signed up this week; the rest over the previous two months.
  case when n <= 6 then floor(r_age * 6)::int else 8 + floor(r_age * 55)::int end as joined_days_ago,
  -- How likely they practised on a given day: keen, casual or dormant.
  case when r_engage > 0.62 then 0.85 when r_engage > 0.3 then 0.45 else 0.08 end as active_chance,
  0.35 + r_level * 0.55 as lessons_per_day,                  -- lessons finished on a day they practise
  case when n in (13, 27, 34) then now() - make_interval(days => 1 + floor(r_misc * 9)::int) end as disabled_at,
  not (n <= 6 and r_misc < 0.4) as onboarded,              -- a couple of new sign-ups mid-onboarding
  (array['travel', 'work', 'anime_manga', 'jlpt', 'living_in_japan', 'other'])[1 + floor(r_misc * 6)::int]
    as study_intention,
  (array[10, 20, 30, 60])[1 + floor(r_level * 4)::int] as daily_minutes
from numbered;

-- Accounts, all starting at N5; learners who complete N5 below move up, as the app would move them.
insert into "user" (
  username, email, full_name, hashed_password, is_onboarded, role, disabled_at, current_level_id,
  xp, streak, gems, created_at, updated_at, last_login_at
)
select
  l.handle, l.email, l.full_name, crypt('password123', gen_salt('bf', 10)), l.onboarded, l.role, l.disabled_at,
  (select id from proficiency_level where name = 'N5'), 0, 0, floor(random() * 120)::int,
  now() - make_interval(days => l.joined_days_ago, hours => floor(random() * 12)::int),
  now(),
  now() - make_interval(days => l.joined_days_ago)  -- refined below for anyone who practised
from demo_learner l;

-- The days each learner practised: never before they joined, nor once their account was disabled.
create temp table demo_day on commit drop as
select u.id as user_id, l.lessons_per_day, (now() at time zone 'utc')::date - d.days_ago as day
from demo_learner l
join "user" u on u.email = l.email
cross join generate_series(0, l.joined_days_ago) as d(days_ago)
where l.role = 'learner' and l.onboarded
  and (l.disabled_at is null or (now() at time zone 'utc')::date - d.days_ago < (l.disabled_at at time zone 'utc')::date)
  -- random() refers to the day too, or Postgres would draw it once per learner (every day or none).
  and random() + 0 * d.days_ago < l.active_chance;

-- Every item that counts towards progress, in curriculum order: N5 then N4, lesson by lesson, and within a
-- lesson flashcards, reading, listening, Kaiwa, kanji, then writing (guided writing is never scored).
create temp table demo_item on commit drop as
with lessons as (
  select ls.id as lesson_id, pl.name as level,
         row_number() over (order by pl.sort_order, c.sort_order, ls.sort_order, ls.id) as position
  from lesson ls
  join course c on c.id = ls.course_id
  join proficiency_level pl on pl.id = c.level_id
  where pl.name in ('N5', 'N4')
),
items as (
  select lesson_id, 1 as kind_order, 'vocab' as kind, id as item_id, xp_reward from vocabulary
  union all select lesson_id, 2, 'reading', id, xp_reward from reading_passage
  union all select lesson_id, 3, 'listening', id, xp_reward from listening_exercise
  union all select lesson_id, 4, 'speaking', id, xp_reward from dialogue
  union all select lesson_id, 5, 'kanji', id, xp_reward from kanji_practice
  union all select lesson_id, 6, 'writing', id, xp_reward from writing_exercise where type <> 'guided-writing'
)
select l.position, l.level, i.kind, i.item_id, coalesce(i.xp_reward, 0) as xp,
       row_number() over (order by l.position, i.kind_order, i.item_id) as seq
from items i
join lessons l on l.lesson_id = i.lesson_id;

-- How far each learner got: whole lessons, plus part of the next. Nobody finishes the last two N4 lessons.
create temp table demo_progress on commit drop as
with practice as (
  select user_id, count(*) as days, least(48, count(*) * max(lessons_per_day)) as lessons
  from demo_day group by user_id
)
select p.user_id, p.days,
       coalesce((select max(seq) from demo_item where position <= floor(p.lessons)), 0)
       + floor((p.lessons - floor(p.lessons))
               * (select count(*) from demo_item where position = floor(p.lessons) + 1))::int as items_done
from practice p;

-- Which item was passed when: in order, spread evenly over the days the learner practised.
create temp table demo_done on commit drop as
with ranked_days as (
  select user_id, day, row_number() over (partition by user_id order by day) as r from demo_day
)
select p.user_id, i.kind, i.item_id, i.xp, i.level,
       least(
         rd.day::timestamp at time zone 'utc'
           + make_interval(hours => 7 + floor(random() * 15)::int, mins => floor(random() * 60)::int),
         now() - interval '5 minutes'
       ) as done_at
from demo_progress p
join demo_item i on i.seq <= p.items_done
join ranked_days rd on rd.user_id = p.user_id and rd.r = 1 + (i.seq - 1) * p.days / p.items_done;

-- The passing attempts.
insert into vocabulary_review (
  user_id, vocabulary_id, ease_factor, interval_days, repetitions, next_review_at, last_reviewed_at, last_result
)
select user_id, item_id, 2.5, r.interval_days, r.repetitions, done_at + make_interval(days => r.interval_days),
       done_at, (array['good', 'easy', 'hard', 'good'])[1 + item_id % 4]
from demo_done
cross join lateral (select 1 + item_id % 3 as repetitions, (array[1, 6, 15])[1 + item_id % 3] as interval_days) r
where kind = 'vocab';

with attempts as (
  insert into reading_attempt (user_id, passage_id, score, passed, xp_earned, started_at, completed_at)
  select user_id, item_id, 100, true, xp, done_at - interval '6 minutes', done_at
  from demo_done where kind = 'reading'
  returning id, passage_id
)
insert into reading_attempt_answer (attempt_id, question_id, selected_option_id, is_correct)
select a.id, q.id, o.id, true
from attempts a
join reading_question q on q.passage_id = a.passage_id
join reading_question_option o on o.question_id = q.id and o.is_correct;

insert into listening_exercise_attempt (user_id, exercise_id, score, passed, xp_earned, completed_at)
select user_id, item_id, 70 + floor(random() * 4) * 10, true, xp, done_at from demo_done where kind = 'listening';

insert into dialogue_attempt (user_id, dialogue_id, ai_score, xp_earned, started_at, completed_at)
select user_id, item_id, 72 + floor(random() * 29), xp, done_at - interval '4 minutes', done_at
from demo_done where kind = 'speaking';

insert into kanji_practice_attempt (user_id, kanji_practice_id, ai_score, xp_earned, completed_at)
select user_id, item_id, 62 + floor(random() * 39), xp, done_at from demo_done where kind = 'kanji';

insert into writing_exercise_attempt (user_id, exercise_id, score, passed, xp_earned, completed_at)
select user_id, item_id, 70 + floor(random() * 4) * 10, true, xp, done_at from demo_done where kind = 'writing';

-- Each pass logged its XP under its skill (kanji counts as writing).
insert into activity_log (user_id, skill_id, xp_earned, created_at)
select d.user_id, s.id, d.xp, d.done_at
from demo_done d
join skill s on s.code = case d.kind when 'kanji' then 'writing' else d.kind end;

-- Everyone who completed all of N5 has moved up to N4.
update "user" u
set current_level_id = (select id from proficiency_level where name = 'N4')
where u.id in (
  select user_id from demo_done where level = 'N5'
  group by user_id
  having count(*) = (select count(*) from demo_item where level = 'N5')
);

-- Learning goals for everyone who finished onboarding: the level above their own.
insert into learner_profile (user_id, target_level, study_intention, daily_study_minutes, created_at)
select u.id, case pl.name when 'N5' then 'N4' else 'N3' end, l.study_intention, l.daily_minutes, u.created_at
from demo_learner l
join "user" u on u.email = l.email
join proficiency_level pl on pl.id = u.current_level_id
where l.onboarded and l.role = 'learner';

-- Totals, streaks and last logins from that activity. A streak is the run of consecutive days that ends on
-- the learner's last active day.
with days as (
  select distinct user_id, (done_at at time zone 'utc')::date as day from demo_done
),
runs as (
  select user_id, day, day - (row_number() over (partition by user_id order by day))::int as run from days
),
last_run as (
  select distinct on (user_id) user_id, run, day as last_day from runs order by user_id, day desc
),
stats as (
  select lr.user_id, lr.last_day, count(*) as streak
  from runs r join last_run lr on lr.user_id = r.user_id and lr.run = r.run
  group by lr.user_id, lr.last_day
),
totals as (
  select user_id, sum(xp) as xp, max(done_at) as last_practice from demo_done group by user_id
)
update "user" u
set xp = t.xp,
    streak = s.streak,
    last_activity_date = s.last_day,
    last_login_at = t.last_practice + interval '3 minutes'
from stats s
join totals t on t.user_id = s.user_id
where u.id = s.user_id;

commit;

-- What was created:
select pl.name as level, u.role, count(*) as accounts,
       count(*) filter (where u.disabled_at is not null) as disabled,
       round(avg(u.xp)) as average_xp
from "user" u join proficiency_level pl on pl.id = u.current_level_id
where u.email like '%@demo.mojo.io'
group by pl.name, pl.sort_order, u.role order by u.role, pl.sort_order;
