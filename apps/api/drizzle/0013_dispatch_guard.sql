-- The interviewer dispatch guard, stored on the session so it holds across restarts and API replicas.
ALTER TABLE "interview_sessions" ADD COLUMN "last_dispatch_at" timestamp (6) with time zone;--> statement-breakpoint
ALTER TABLE "interview_sessions" ADD COLUMN "warm_dispatch_count" integer DEFAULT 0 NOT NULL;--> statement-breakpoint
ALTER TABLE "interview_sessions" ADD COLUMN "warm_dispatch_window_start" timestamp (6) with time zone;
