"use client";

import { Card, EmptyState } from "@/components/ds";
import type { ReportTranscriptTurn, RoundReport } from "@/features/report";
import { MomentLink } from "./MomentLink";

// Same rule as the ai-service (`report._usable_example`): a focus example must be the candidate doing the habit. A greeting, a filler or a
// clarifying / meta question shows no habit, and one line is the example for one item only. Applied here too so older reports read right.
const FILLER_ONLY = /^\s*(?:(?:hello|hi|hey|hmm+|um+|uh+|okay|ok|yes|yeah|right|sure|thanks|thank you)[\s.,!?]*)+$/i;
const META_QUESTION = /\b(?:repeat|say that again|clarif\w*|rephrase|explain|tell me (?:about|more)|what does .{0,40} mean|highlighted)\b/i;

// An item whose habit IS asking ("Ask about constraints…", "Clarify the input range…") keeps a clarifying question as its example.
const ASKING_HABIT = /^\s*(?:ask|clarify|confirm|check)\b/i;

function usableExample(quote: string, title: string): boolean {
  const q = quote.trim();
  if (q === "" || FILLER_ONLY.test(q)) return false;
  return ASKING_HABIT.test(title) || !(/\?["”]?$/.test(q) && META_QUESTION.test(q));
}

function exampleQuotes(focus: NonNullable<RoundReport["focus"]>): string[] {
  const used = new Set<string>();
  return focus.map((f) => {
    const q = (f.exampleQuote ?? "").trim();
    const key = q.toLowerCase().replace(/\W+/g, " ").trim();
    if (!usableExample(q, f.title ?? "") || used.has(key)) return "";
    used.add(key);
    return q;
  });
}

/** The cited turns with one turn either side, in order (at most 5): where the habit should have shown, when no line of the candidate's shows it. */
function contextTurns(transcript: ReportTranscriptTurn[], moments: number[]): ReportTranscriptTurn[] {
  const at = new Map(transcript.map((t, i) => [t.turnId, i]));
  const keep = new Set<number>();
  for (const m of moments.slice(0, 2)) {
    const i = at.get(m);
    if (i === undefined) continue;
    for (const j of [i - 1, i, i + 1]) if (j >= 0 && j < transcript.length) keep.add(j);
  }
  return [...keep].sort((a, b) => a - b).slice(0, 5).map((i) => transcript[i]);
}

const clip = (s: string) => (s.length > 220 ? `${s.slice(0, 217).trimEnd()}…` : s);

/** Focus list (3-5, each with moments), then topic gaps by subject with unseen practice problems (no links: /practice has no problem route). */
export function WorkOnSection({ report }: { report: RoundReport }) {
  const focus = report.focus ?? [];
  const gaps = report.topicGaps ?? [];
  const quotes = exampleQuotes(focus);
  const transcript = report.transcript ?? [];
  return (
    <Card flush title="Work on" meta={focus.length ? `${focus.length} ${focus.length === 1 ? "focus area" : "focus areas"}` : undefined} headerClassName="pb-4">
      {focus.length === 0 && gaps.length === 0 ? (
        <EmptyState orb={false} title="Nothing to work on" className="border-t border-line py-10" />
      ) : null}
      {focus.length > 0 ? (
        <ol className="m-0 list-none p-0">
          {focus.map((f, i) => (
            <li key={`${f.title}-${i}`} className="border-t border-line px-5 py-4">
              <p className="m-0 text-[15px]">
                <span className="mr-2.5 font-mono text-[12px] text-ink-3">{String(i + 1).padStart(2, "0")}</span>
                {f.title}
              </p>
              <p className="m-0 mt-1.5 max-w-[68ch] text-[13.5px] leading-[1.6] text-ink-3">{f.why}</p>
              {quotes[i] ? (
                <div className="mt-3 max-w-[68ch] rounded-xl bg-surface-2 px-4 py-3">
                  <p className="m-0 text-[12.5px] text-ink-3">From this round, you said</p>
                  <q className="mt-1.5 block border-l-2 border-line pl-3 text-[13.5px] leading-[1.6] text-ink-2">{quotes[i]}</q>
                  {f.exampleNote ? <p className="m-0 mt-2 text-[13.5px] leading-[1.6]">{f.exampleNote}</p> : null}
                </div>
              ) : f.exampleNote ? (
                // "Revisit <problem>" items carry no example at all, so they never get this box
                <ExampleNotShown note={f.exampleNote} turns={contextTurns(transcript, f.moments)} />
              ) : null}
              {f.moments.length > 0 ? (
                <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                  <span className="mr-1 text-[12.5px] text-ink-3">Moments</span>
                  {f.moments.map((m) => (
                    <MomentLink key={m} turnId={m} />
                  ))}
                </div>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
      {gaps.length > 0 ? (
        <div className="border-t border-line px-5 py-5">
          <h3 className="m-0 font-mono text-xs font-normal uppercase tracking-[0.08em] text-ink-3">Topic gaps</h3>
          <ul className="m-0 mt-3 list-none space-y-5 p-0">
            {gaps.map((g) => (
              <li key={g.subject}>
                <p className="m-0 text-[14.5px]">{g.subject}</p>
                <ul className="m-0 mt-2 list-none space-y-3 p-0">
                  {g.topics.map((t) => (
                    <li key={t.topic} className="text-[13.5px] leading-[1.6]">
                      <span>{t.topic}</span>
                      <span className="text-ink-3"> · {t.why}</span>
                      {t.practice.length > 0 ? (
                        <ul className="m-0 mt-1.5 list-none space-y-1 border-l-2 border-line p-0 pl-3">
                          {t.practice.map((p) => (
                            <li key={p.slug} className="flex flex-wrap items-baseline gap-x-2 text-[13px]">
                              <span>{p.title}</span>
                              {p.difficulty ? <span className="font-mono text-[11.5px] text-ink-3">{p.difficulty}</span> : null}
                              {p.retry ? <span className="font-mono text-[11.5px] text-ink">Retry this problem</span> : null}
                            </li>
                          ))}
                        </ul>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </Card>
  );
}

/** No line of the candidate's shows this habit: say so, then show the turns where it should have come, then the coach's note. */
function ExampleNotShown({ note, turns }: { note?: string | null; turns: ReportTranscriptTurn[] }) {
  return (
    <div className="mt-3 max-w-[68ch] rounded-xl bg-surface-2 px-4 py-3">
      <p className="m-0 text-[12.5px] text-ink-3">From this round</p>
      <p className="m-0 mt-1.5 text-[13.5px] leading-[1.6] text-ink-2">
        Nothing you said shows this{turns.length > 0 ? ". This is where it would have fit:" : "."}
      </p>
      {turns.length > 0 ? (
        <ul className="m-0 mt-2 list-none space-y-1.5 border-l-2 border-line p-0 pl-3">
          {turns.map((t) => (
            <li key={t.turnId} className="flex items-start gap-2 text-[13px] leading-[1.6]">
              <span className={`shrink-0 ${t.speaker === "interviewer" ? "text-ink-3" : "font-medium text-ink"}`}>
                {t.speaker === "interviewer" ? "Interviewer" : "You"}
              </span>
              <span className="min-w-0 text-ink-2">{clip(t.text)}</span>
              <MomentLink turnId={t.turnId} />
            </li>
          ))}
        </ul>
      ) : null}
      {note ? <p className="m-0 mt-2 text-[13.5px] leading-[1.6]">{note}</p> : null}
    </div>
  );
}
