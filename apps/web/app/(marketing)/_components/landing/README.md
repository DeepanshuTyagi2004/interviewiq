# Landing Page Sections (route-private)

## Overview

Sections, primitives and static copy for the marketing home page. Copy and fixture data live in `content.ts`; most sections are Server Components.

## Interface

- Sections: `Hero` and `CompanyLogos`, `FeatureRow` (with `ResearchPanel`, `InterviewDemo`, `DebriefPanel`), `HowItWorks`, `ReadinessTimeline`, `WhyCards`, `Universities`, `Personas` (`PersonaCarousel`), `ClosingCta`, `Faq` (`Accordion`), `HeroScene`, `SourceStack`, `LayerArt`, `GlyphIcon`.
- Client components: `Accordion`, `InterviewDemo`, `PersonaCarousel`, `SourceStack`, `SignupForms` (`HeroSignup`, `CtaSignup`: email carried to `/signup?email=`), `LandingMotion` (scroll reveal, text scramble and count-up via `data-reveal`, `data-scramble`, `data-count`).
- `primitives.tsx`: `CONTAINER`, `FeatureList`, `OutlineLink`.
- `content.ts`: `COMPANIES`, `FAQS`, `TRACKS`, `LIST_RESEARCH`, `LIST_INTERVIEW`, `LIST_DEBRIEF` and other typed fixtures.

## Invariants

- Copy must not imply company endorsement or certificates; readiness is mock-interview readiness.
- Do not promise LinkedIn post analysis.
- `LandingMotion` skips everything under `prefers-reduced-motion` and renders nothing itself.
- Sample data in `content.ts` is illustrative, not live.

## Side Effects

- `SignupForms` navigates with `router.push` (reads `useAuth`).
- `LandingMotion` registers an `IntersectionObserver`, timers and animation frames, cleaned up on unmount.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
