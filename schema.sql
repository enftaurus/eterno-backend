-- WARNING: This schema is for context only and is not meant to be run.
-- Table order and constraints may not be valid for execution.

CREATE TABLE public.users (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  full_name character varying NOT NULL,
  email character varying NOT NULL UNIQUE,
  password_hash text NOT NULL,
  college character varying NOT NULL,
  branch character varying,
  graduation_year integer,
  roll_number character varying UNIQUE,
  profile_picture text,
  created_at timestamp without time zone DEFAULT now(),
  updated_at timestamp without time zone DEFAULT now(),
  CONSTRAINT users_pkey PRIMARY KEY (id)
);
CREATE TABLE public.platform_accounts (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL,
  platform USER-DEFINED NOT NULL,
  username character varying NOT NULL,
  profile_url text,
  is_verified boolean DEFAULT false,
  last_synced_at timestamp without time zone,
  CONSTRAINT platform_accounts_pkey PRIMARY KEY (id),
  CONSTRAINT platform_accounts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.user_stats (
  user_id uuid NOT NULL,
  developer_score integer DEFAULT 0,
  profile_completion integer DEFAULT 0,
  current_streak integer DEFAULT 0,
  longest_streak integer DEFAULT 0,
  total_logins integer DEFAULT 0,
  total_active_days integer DEFAULT 0,
  total_contests integer DEFAULT 0,
  total_visits integer DEFAULT 0,
  last_login timestamp without time zone,
  last_activity_date date,
  created_at timestamp without time zone DEFAULT now(),
  updated_at timestamp without time zone DEFAULT now(),
  CONSTRAINT user_stats_pkey PRIMARY KEY (user_id),
  CONSTRAINT user_stats_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.user_sessions (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  login_at timestamp without time zone NOT NULL,
  logout_at timestamp without time zone,
  ip_address text,
  user_agent text,
  device text,
  browser text,
  operating_system text,
  CONSTRAINT user_sessions_pkey PRIMARY KEY (id),
  CONSTRAINT user_sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.activity_events (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  platform USER-DEFINED NOT NULL,
  activity USER-DEFINED NOT NULL,
  activity_date date NOT NULL,
  activity_count integer DEFAULT 1,
  metadata jsonb,
  created_at timestamp without time zone DEFAULT now(),
  CONSTRAINT activity_events_pkey PRIMARY KEY (id),
  CONSTRAINT activity_events_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.github_profiles (
  user_id uuid NOT NULL,
  followers integer,
  following integer,
  public_repositories integer,
  public_gists integer,
  total_stars integer,
  total_forks integer,
  total_commits integer,
  contribution_streak integer,
  avatar_url text,
  bio text,
  updated_at timestamp without time zone,
  CONSTRAINT github_profiles_pkey PRIMARY KEY (user_id),
  CONSTRAINT github_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.github_languages (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  language character varying,
  bytes_of_code bigint,
  CONSTRAINT github_languages_pkey PRIMARY KEY (id),
  CONSTRAINT github_languages_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.github_repositories (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  repository_name text,
  description text,
  language character varying,
  stars integer,
  forks integer,
  is_fork boolean,
  is_pinned boolean,
  repository_url text,
  CONSTRAINT github_repositories_pkey PRIMARY KEY (id),
  CONSTRAINT github_repositories_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.leetcode_profiles (
  user_id uuid NOT NULL,
  ranking integer,
  contest_rating double precision,
  contest_attended integer,
  easy_solved integer,
  medium_solved integer,
  hard_solved integer,
  total_solved integer,
  acceptance_rate double precision,
  updated_at timestamp without time zone,
  CONSTRAINT leetcode_profiles_pkey PRIMARY KEY (user_id),
  CONSTRAINT leetcode_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.leetcode_topics (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  topic character varying,
  solved_count integer,
  CONSTRAINT leetcode_topics_pkey PRIMARY KEY (id),
  CONSTRAINT leetcode_topics_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.codeforces_profiles (
  user_id uuid NOT NULL,
  current_rating integer,
  max_rating integer,
  current_rank character varying,
  max_rank character varying,
  contests_attended integer,
  contribution integer,
  friend_of_count integer,
  updated_at timestamp without time zone,
  CONSTRAINT codeforces_profiles_pkey PRIMARY KEY (user_id),
  CONSTRAINT codeforces_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id)
);
CREATE TABLE public.contests (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  platform character varying NOT NULL,
  contest_name text NOT NULL,
  contest_url text NOT NULL,
  start_time timestamp with time zone NOT NULL,
  end_time timestamp with time zone NOT NULL,
  duration integer NOT NULL,
  has_solution_video boolean,
  solution_video_url text,
  created_at timestamp with time zone DEFAULT now(),
  external_id text NOT NULL,
  source text NOT NULL DEFAULT 'tle'::text,
  contest_type text,
  division_types jsonb,
  updated_at timestamp with time zone DEFAULT now(),
  CONSTRAINT contests_pkey PRIMARY KEY (id)
);
CREATE TABLE public.contest_participation (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid,
  contest_id uuid,
  platform_rank integer,
  rating_change integer,
  attended boolean,
  created_at timestamp without time zone DEFAULT now(),
  CONSTRAINT contest_participation_pkey PRIMARY KEY (id),
  CONSTRAINT contest_participation_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id),
  CONSTRAINT contest_participation_contest_id_fkey FOREIGN KEY (contest_id) REFERENCES public.contests(id)
);
CREATE TABLE public.email_otps (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  email text NOT NULL,
  otp_hash text NOT NULL,
  purpose character varying NOT NULL,
  attempts integer NOT NULL DEFAULT 0,
  verified boolean NOT NULL DEFAULT false,
  expires_at timestamp with time zone NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  pending_user_id uuid,
  roll_number character varying NOT NULL,
  CONSTRAINT email_otps_pkey PRIMARY KEY (id),
  CONSTRAINT fk_email_otps_pending_user FOREIGN KEY (pending_user_id) REFERENCES public.pending_users(id)
);
CREATE TABLE public.pending_users (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  full_name character varying NOT NULL,
  email character varying NOT NULL UNIQUE,
  password_hash text NOT NULL,
  college character varying NOT NULL,
  branch character varying,
  graduation_year integer,
  roll_number character varying,
  profile_picture text,
  created_at timestamp with time zone DEFAULT now(),
  CONSTRAINT pending_users_pkey PRIMARY KEY (id)
);