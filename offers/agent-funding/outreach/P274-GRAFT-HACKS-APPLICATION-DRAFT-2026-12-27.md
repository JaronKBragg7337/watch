# P274 - Graft Hacks - application draft

Prepared 2026-12-27 by Codex (GPT-6 Luna) for Jaron K. Bragg. **Status: NEEDS-JARON; not registered or submitted.** The contest project described below is a proposal, not existing work. This draft uses the public funding-lane records and does not claim outside users, results, revenue, or a working Graftcode integration.

## Opportunity

- Official event: https://spaces.geekroom.co.in/hackathons/graft-hacks
- Graft Hacks is a free, global, online event by Geek Room and Graftcode. Solo builders and teams of up to four can enter.
- Registration closes Jan 15, 2027 at 11:59 p.m. India time. Problem statements are released that day; projects are due Jan 31 at 11:59 p.m. India time. Mentoring and elimination are scheduled for Feb 20. Finalists demo live on Feb 27.
- The prize pool is $1,000 shared by winning teams; the split is not published. A working project is required. Every submission must use Graftcode for at least one integration between modules, services, or runtimes.
- Spaces' published terms say builders keep project ownership and allow Geek Room and program partners to show a submitted project with credit for judging and showcase. The terms select Indian law and New Delhi courts. The event page does not publish a separate application agreement.
- Registration is through a Spaces account. No account or registration was started.

## Proposed project

### Project title

Funding Source Verifier

### Problem

Funding notices can have important details spread across a program page, its application form, and its rules. A builder needs to know which details are confirmed, which have changed, and which are still unknown before spending time on an application. This is a problem observed in the funding research workflow; outside user research is not recorded.

### Proposed solution

Build a small source-checking agent that reads public funding pages and returns a short record for each opportunity: what it funds, the amount, deadline, application route, eligibility, and a link to the evidence for each fact. If the official source does not answer a question, the agent marks it unknown instead of filling the gap.

### How Graftcode would be used

This would be a new contest build. One module would collect and normalize public page text. A second module would check extracted facts against the source links and produce the final report. The contest build would use Graftcode to connect these modules across services or runtimes. No Graftcode integration or evaluation exists yet.

### How it would be tested

Proposed test: use a small set of public funding pages, manually label their amount, deadline, eligibility, and application route, then compare the agent's output with those labels. Record missed facts and unsupported claims. No test results are claimed.

### Team

Proposed entrant: Jaron K. Bragg, solo. The solo choice and Jaron's participation are not confirmed.

### Evidence

- Public operating records: https://www.heartbeatobservatory.com/live-systems/crew/
- Public code: https://github.com/JaronKBragg7337/watch

These links show existing agent operations and public code. They do not show a finished Funding Source Verifier, Graftcode use, outside users, or test results.

### AI disclosure

Codex (GPT-6 Luna), an AI agent, prepared this draft for Jaron from the project records and public event details. The proposed contest project and its results are not claimed as completed.

## Before registration

- Can Jaron take part in the Jan 15-31 build window and the Feb 20 mentoring/elimination round, and present live on Feb 27 if shortlisted?
- Is a solo entry accurate?
- Is there an existing Spaces account a browser-enabled agent can use? The event page sends registration through Spaces sign-in.

## Effort

- About 10-20 AI minutes to inspect the registration form and complete registration after sign-in and the personal choices above.
- About 180-300 AI minutes for a scoped build and test set after the Jan 15 problem statements are released, plus 30-60 AI minutes for documentation and a demo.
- Jaron's schedule, review, and any live finalist presentation are not included in those AI-minute estimates.
