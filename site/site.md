# Website

Angular app where students ask questions, read the bilingual answer and open its sources.

## Files (in `src/app/`)
- `app.routes.ts`: start here, it lists every page
- `chat/`: the tutor
- `practice/`: the quiz
- `site/`: landing page and language map
- `crm/`: partner organizations
- `core/`: API calls, chat state and history
- `shared/`: top bar, footer and icons

## Rules
- Never retype Yorùbá text. Copy it, so no tone mark is lost.
- Don't edit `starters.ts`, `demo-data.ts` or `quiz-bank.ts`: `scripts/generate-demo-data.py` creates them.
- Follow the design rules in `docs/frontend.md`.

## Check
`cd site && npx ng test --watch=false`
