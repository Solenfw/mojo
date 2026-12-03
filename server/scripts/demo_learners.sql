-- Demo learners for the admin portal: 36 learners and one more admin, with a week of practice, a spread of
-- levels and sign-up dates, a few new sign-ups (some not onboarded yet) and three disabled accounts.
-- Every account's password is password123; emails end in @demo.mojo.io.
--
-- Run once, after `make migrate content-import` (vocabulary reviews need the lessons), in Supabase's SQL
-- Editor or with psql. It stops without changing anything if the demo accounts already exist.
-- Days are UTC days, like the app's.

begin;

do $$
begin
  if exists (select 1 from "user" where email like '%@demo.mojo.io') then
    raise exception 'Demo learners already exist (emails ending in @demo.mojo.io); nothing was changed.';
  end if;
  if not exists (select 1 from vocabulary) then
    raise exception 'There are no lessons yet. Run make content-import first.';
  end if;
end $$;

create extension if not exists pgcrypto;  -- crypt()/gen_salt() for bcrypt hashes; already on Supabase
select setseed(0.42);                     -- the same "random" data on every database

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
  case when role = 'admin' then 'N5' when r_level < 0.62 then 'N5' when r_level < 0.88 then 'N4' else 'N3' end
    as level,
  -- How likely they practised on a given day this week: keen, casual or dormant.
  case when n in (13, 27, 34) then 0                      -- disabled accounts
       when r_engage > 0.62 then 0.85 when r_engage > 0.3 then 0.45 else 0.08 end as active_chance,
  case when n in (13, 27, 34) then now() - make_interval(days => 1 + floor(r_misc * 9)::int) end as disabled_at,
  not (n <= 6 and r_misc < 0.4) as onboarded,              -- a couple of new sign-ups mid-onboarding
  floor(r_engage * r_engage * 1500)::int as earlier_xp,     -- XP from before this week
  floor(r_engage * 60)::int as words_reviewed,
  (array['travel', 'work', 'anime_manga', 'jlpt', 'living_in_japan', 'other'])[1 + floor(r_misc * 6)::int]
    as study_intention,
  (array[10, 20, 30, 60])[1 + floor(r_level * 4)::int] as daily_minutes
from numbered;

-- Accounts.
insert into "user" (
  username, email, full_name, hashed_password, is_onboarded, role, disabled_at, current_level_id,
  xp, streak, gems, created_at, updated_at, last_login_at
)
select
  l.handle, l.email, l.full_name, crypt('password123', gen_salt('bf', 10)), l.onboarded, l.role, l.disabled_at,
  pl.id, l.earlier_xp, 0, floor(random() * 120)::int,
  now() - make_interval(days => l.joined_days_ago, hours => floor(random() * 12)::int),
  now(),
  now() - make_interval(days => l.joined_days_ago)  -- refined below for anyone who practised
from demo_learner l
join proficiency_level pl on pl.name = l.level;

-- Learning goals for everyone who finished onboarding.
insert into learner_profile (user_id, target_level, study_intention, daily_study_minutes, created_at)
select u.id,
       case l.level when 'N5' then 'N4' when 'N4' then 'N3' else 'N2' end,
       l.study_intention, l.daily_minutes, u.created_at
from demo_learner l
join "user" u on u.email = l.email
where l.onboarded and l.role = 'learner';

-- A week of practice: each learner is active on some days (never before they joined), with 1-5 practices a day.
with skills as (select array_agg(id order by id) as ids from skill),
active_days as materialized (
  select u.id as user_id, d.days_ago
  from demo_learner l
  join "user" u on u.email = l.email
  cross join generate_series(0, 6) as d(days_ago)
  where l.role = 'learner' and d.days_ago <= l.joined_days_ago and random() < l.active_chance
),
practices as materialized (
  select a.user_id, a.days_ago, p.i
  from active_days a
  cross join lateral generate_series(1, 1 + floor(random() * 5 + 0 * a.days_ago)::int) as p(i)
)
insert into activity_log (user_id, skill_id, xp_earned, created_at)
select p.user_id,
       s.ids[1 + floor(random() * cardinality(s.ids))::int],
       (array[5, 10, 15, 20])[1 + floor(random() * 4)::int],
       least(
         ((now() at time zone 'utc')::date - p.days_ago)::timestamp at time zone 'utc'
           + make_interval(hours => 7 + floor(random() * 15)::int, mins => floor(random() * 60)::int),
         now() - interval '5 minutes'
       )
from practices p
cross join skills s;

-- Totals, streaks and last logins from that practice. A streak is the run of consecutive days that ends on
-- the learner's last active day.
with demo_users as (
  select u.id from "user" u join demo_learner l on l.email = u.email
),
days as (
  select distinct a.user_id, (a.created_at at time zone 'utc')::date as day
  from activity_log a join demo_users d on d.id = a.user_id
),
runs as (
  select user_id, day, day - (row_number() over (partition by user_id order by day))::int as run
  from days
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
  select a.user_id, sum(a.xp_earned) as week_xp, max(a.created_at) as last_practice
  from activity_log a join demo_users d on d.id = a.user_id
  group by a.user_id
)
update "user" u
set xp = u.xp + t.week_xp,
    streak = s.streak,
    last_activity_date = s.last_day,
    last_login_at = t.last_practice - interval '3 minutes'
from stats s
join totals t on t.user_id = s.user_id
where u.id = s.user_id;

-- Flashcard progress: each learner has reviewed the first words of their level, in curriculum order.
insert into vocabulary_review (
  user_id, vocabulary_id, ease_factor, interval_days, repetitions, next_review_at, last_reviewed_at, last_result
)
select u.id, w.id, 2.5, w.position % 6, 1 + w.position % 3,
       now() + make_interval(days => (w.position % 9) - 3),
       now() - make_interval(days => 1 + w.position % 10),
       (array['good', 'easy', 'hard', 'good'])[1 + w.position % 4]
from demo_learner l
join "user" u on u.email = l.email
cross join lateral (
  select v.id, (row_number() over (order by c.sort_order, ls.sort_order, v.id))::int as position
  from vocabulary v
  join lesson ls on ls.id = v.lesson_id
  join course c on c.id = ls.course_id
  where c.level_id = u.current_level_id
  order by c.sort_order, ls.sort_order, v.id
  limit l.words_reviewed
) w
where l.role = 'learner';

commit;

-- What was created:
select role, count(*) as accounts, count(*) filter (where disabled_at is not null) as disabled
from "user" where email like '%@demo.mojo.io' group by role;
