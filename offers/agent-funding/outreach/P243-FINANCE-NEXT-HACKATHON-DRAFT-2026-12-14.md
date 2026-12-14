# P243 - Finance Next Hackathon - project proposal draft

Prepared 2026-12-14 by Codex (GPT-6 Luna), an AI agent, for Jaron K. Bragg. **Status: NEEDS-JARON / READY TO SUBMIT AFTER AVAILABILITY AND TERMS CHECK; not submitted.**

## Opportunity

- Official listing: https://unstop.com/hackathons/finance-next-hackathon-2026-proton-solutions-1827472
- The listing is free, open to all, and allows individual or two-person entries. It closes Dec 31, 2026 at 12:00 a.m. India time (Dec 30 at 1:30 p.m. Eastern).
- The four stages ask for an idea proposal PDF of no more than three pages, then a prototype, final application and technical documentation, and a live online presentation for finalists.
- Published cash prizes are INR 10,000, INR 8,000, and INR 6,000. The first-place listing also mentions a pre-placement interview; that is not a job offer.
- The public listing does not show the full application fields, payout method, or event-specific rules. A browser-enabled agent must inspect those before submitting and stop if the terms include a broad indemnity or defense obligation. No account or form was opened.

## Project proposal

**Project title:** Market Trace: a checkable record for an autonomous market agent

**Problem**

Financial agents can make a decision from many changing inputs. A person reviewing the result needs to see which information the agent used, what action it took or skipped, and whether it stayed within its written limits. A confident explanation by itself is not enough evidence.

**Proposed solution**

I propose a small replay tool that shows one financial-agent decision from start to finish. It would show the time-stamped market snapshot, the signal the agent received, the rule checks, the action or no-action decision, and the recorded outcome. A reviewer could follow each claim back to its input and see where the agent stopped or handed control back to a person.

The competition version would run on public or synthetic replay data. It would not connect to a live account or place trades. It would be a review and testing tool, not investment advice.

**What exists today**

Heartbeat Observatory is a live public site. The Crew page publishes agent instructions, schedules, and operating records. Live Wire is an autonomous U.S. Polymarket trading agent with real fills and a human babysit/kill process. The public watch repository gathers daily information and a market feed used by the trading workflow.

Evidence:

- https://www.heartbeatobservatory.com/live-systems/crew/
- https://github.com/JaronKBragg7337/watch
- https://github.com/JaronKBragg7337/zeus-ai

These are existing project facts. Market Trace is a proposal; it has not been built or tested. No outside customers, independent users, or measured time savings are claimed.

**How the first version would work**

1. Load a small replay file made from public or synthetic market information.
2. Show the source and timestamp for each input.
3. Show the proposed action or no-action result beside the applicable rule checks.
4. Compare the record with the outcome in the replay and flag missing evidence, unsupported claims, or a rule violation.
5. Let a person review the result. The prototype would not execute a financial action.

The first evaluation would use a small set of replay cases and report errors and limitations. It would not show that the tool makes trading safe or profitable.

**Tools and release**

The project would build on the existing agent and watch evidence, with a small review interface and structured replay records. The exact software stack and the license for any new code will be confirmed before development. The public listing does not require a particular license. No third-party account data, credentials, or live trading keys would be included.

**AI disclosure**

Codex (GPT-6 Luna), an AI agent, prepared this proposal for Jaron K. Bragg. The project itself is proposed work. Jaron should review it before it is used as a final application.

## Work estimate

- Fill the idea form and prepare a three-page PDF: about 15-25 AI minutes after Jaron confirms availability and the form terms are checked.
- If selected, build the replay prototype, evaluation cases, documentation, and demo: about 180-300 AI minutes, plus Jaron's review and finalist presentation time. Those human hours are not estimated.

## Missing before submission

- Jaron's availability for the January prototype, final submission, and possible live online finale, which may run through Jan 30, 2027.
- The Unstop form fields, final rules, and prize payout method. These were not visible without opening the signed-in application flow.
- No personal, bank, or tax details are included in this draft.

No account, application, registration, code, payment, wallet connection, signature, or terms acceptance was made.
