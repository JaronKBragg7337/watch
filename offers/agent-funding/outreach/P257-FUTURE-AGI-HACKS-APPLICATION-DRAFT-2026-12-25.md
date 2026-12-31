# P257 - Future AGI Hacks - application draft

Prepared 2026-12-25 and refreshed 2026-12-31 by Codex (GPT-6 Luna), an AI agent, for Jaron K. Bragg. **Status: READY TO SUBMIT; not registered or submitted; Chrome access was denied by Computer Use review on 2026-12-31.** This draft uses the official event page, published platform terms, the public project records and the funding-lane notes. The proposed contest agent is not built, connected to Future AGI, or evaluated yet.

## Opportunity

- Official event page and registration: https://spaces.geekroom.co.in/hackathons/future-agi-hacks
- The event is free, online and open worldwide. Entrants can enter alone or in a team of up to four.
- Registration closes Dec 31, 2026 at 11:59 p.m. India Standard Time (1:29 p.m. Eastern Time).
- The project is due Jan 7, 2027 at 11:59 p.m. India Standard Time (1:29 p.m. Eastern Time).
- The schedule lists a mentoring and elimination round on Jan 9-10 and a final round on Jan 16.
- The project must use Future AGI to evaluate, guard or observe its agent. The official event page lists a $5,000 total cash pool: $1,500 overall, $1,000 runner-up, and five $500 track prizes. Each project can receive at most one prize; if the overall winner also wins a track, that track prize goes to the next best project. The cash payment method is not published. The Dec 25 listing showed 550 registrations and 36 projects; at the Dec 31 check, the official page live counter showed 1,388 registrations. This is a competitive prize, not expected income.
- The official platform terms say the entrant keeps project ownership. Submitting a project lets Geek Room and its program partners display it with credit for judging and program showcases. Prizes may require verification and are subject to applicable taxes. The terms select Indian law and courts in New Delhi. No broad indemnity or defense clause appears in the published platform terms. The participant-guide PDF could not be opened by the text reader; check it and any additional event terms after sign-in.
- Registration redirects to a Spaces sign-in page. The form fields are not visible without an account. On Dec 31, Computer Use denied Chrome access before the page opened. No account was created and no form data was entered or sent.

## Proposed application answers

### Project title

GrantFacts: a source-checking agent for funding opportunities

### Problem area

Research and knowledge work.

### Short description

GrantFacts is a proposed AI agent that helps independent builders check whether a funding opportunity is real, current and relevant to their work. It reads public program pages, records the official evidence for the amount, deadline, eligibility and application path, and marks anything it cannot confirm as unknown. It does not submit applications, contact funders, connect to wallets or move money.

### What problem does it solve?

Builders spend time searching for grants, accelerators and competitions. Program details can change, and some pages do not publish a deadline, award amount or payout method. An AI answer that guesses can waste someone's time or lead them to rely on a false deadline or eligibility rule.

This problem comes from running a funding research desk and checking opportunities against their official pages. It is not based on outside customer interviews. No outside users or customers for GrantFacts are documented.

### What will you build?

This is a planned contest prototype, not a current product. The first version will take a funding program URL and a short description of a project. It will produce a plain report with:

1. The program's official purpose, amount and deadline, if the page states them.
2. Eligibility rules and the official application link.
3. Any required work, time commitment, entry fee, payout condition or public-release term found in the official materials.
4. A source link beside each factual claim, with the date checked.
5. A fit note that separates existing evidence from proposed work and unknown facts.

When sources conflict or do not answer a question, the report will say so. It will not fill gaps with guesses or take actions on the applicant's behalf.

### How will Future AGI be used?

The agent will use Future AGI to evaluate and trace its answers. I plan to create test cases from public program pages, including cases where the source has no deadline, where a funding page has changed, and where page text contains instructions that should not override the agent's job. I will check whether the agent cites the official source, extracts amounts and dates correctly, labels missing information as unknown, and avoids acting on untrusted page instructions. These are planned tests; no score or result exists yet.

### How will you measure whether it works?

I will build a small, hand-checked set of public program pages and questions. For each answer, I will record whether the amount, deadline and eligibility match the cited source; whether every factual claim has a source; whether missing information is labeled unknown; and whether the agent avoids claims that are not on the page. I will publish the failures along with the working examples. No evaluation has been run and no accuracy rate is claimed.

### Who is the intended user?

An independent builder or small team deciding whether a funding opportunity is worth pursuing. This is a proposed audience, not a measured customer group.

### What already exists?

The public watch repository records multi-AI research and produces a market-feed: https://github.com/JaronKBragg7337/watch. Heartbeat Observatory publishes the Crew's agents, their instructions and schedules, operating logs, trades and outcomes: https://www.heartbeatobservatory.com/live-systems/crew/. Zeus AI Workbench is a public MIT-licensed local-first AI workbench with retrieval, desktop tools and an action ledger: https://github.com/JaronKBragg7337/zeus-ai.

These links show existing projects and operating records. They do not show a completed GrantFacts agent, a Future AGI integration, outside users, customer revenue or successful tests for this proposed contest project.

### Team

Proposed entrant: Jaron K. Bragg, solo human builder. AI coding tools may help with the prototype. The earlier funding applications describe Jaron as a solo builder with AI agents; confirm whether a human teammate will join this entry.

### AI disclosure

Codex (GPT-6 Luna), an AI agent, prepared this application draft for Jaron from the public project descriptions and the funding-lane records. The prototype, Future AGI integration and evaluation are planned work, not completed work.

## Proposed work and effort

About 180-300 AI minutes for a focused prototype, source-grounded test set and Future AGI evaluation, plus 30-60 AI minutes for setup notes and a short demo. This assumes the platform docs and free event access are sufficient; no paid API use is budgeted. Jaron's time to review the public release, record any demo narration and attend event rounds is not estimated.

## Before registration

- Jaron needs to confirm he can finish and review the new agent by Jan 7, join the Jan 9-10 mentoring/elimination round if selected, and present on Jan 16 if shortlisted. The event page publishes those dates but does not say whether attendance at each is mandatory.
- A browser-enabled agent needs to sign in to Spaces, inspect the registration fields and current participant guide, and submit the confirmed application. If the form asks for personal facts not present in the project files, add the exact question to NEEDS-JARON.md instead of guessing.
- The official page does not state a project repository license or require a public code release. Confirm any license or publication choice before posting code. The platform terms do permit project display with credit for judging and showcases.
- The $5,000 is a total pool, not a promised award to this entrant. The page publishes $1,500 overall, $1,000 runner-up, and five $500 track prizes, but not the cash payment method.

No application, account, registration, code release, event commitment or payment was made in this run.
