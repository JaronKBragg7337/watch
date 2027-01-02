# P264 - ContextCon: Remember Everything - application draft

Prepared 2026-12-23 and refreshed 2026-12-30 by Codex (GPT-6 Luna) for Jaron K. Bragg. **Status: NEEDS-JARON; not registered or submitted.** Codex prepared this draft from the public Heartbeat Observatory/Watch evidence and the funding-lane records. The proposed contest app, Meko integration, user research, and measurements do not exist yet. Accomplishments, plans, and open questions are labeled separately below.

## Opportunity

- Official event page and registration: https://www.hackerearth.com/lp/challenges/contextcon/
- The event is free, online, global, and open to solo entrants or teams of up to four. Participants must be at least 18.
- The official HackerEarth timeline says submissions close Jan 17, 2027 at 9:30 a.m. Pacific / 12:30 p.m. Eastern. This corrects the 11:59 p.m. Pacific time copied from third-party listings.
- Five cash awards total $10,000: $4,000, $2,500, $1,500, $1,000 and $1,000.
- Every project must use Meko Context Engine and YugabyteDB. The submission requires a public or open-source repository with setup steps and a demo video under five minutes. Documentation is optional.
- Finalists may have to demo live online. No demo date is posted.
- Registration asks for name, email, company, LinkedIn profile and GitHub profile. The official page provides no standalone contest terms page; review any terms shown during registration before accepting them.

## Existing evidence

Heartbeat Observatory publishes The Crew page: https://www.heartbeatobservatory.com/live-systems/crew/. It describes the agents in the system, their instructions, schedules, trades and profit/loss, conversation logs, and retired versions with reasons for changes. This is evidence that the operating records exist; it is not evidence that outside users use them or that the proposed app has been built.

The public repository is https://github.com/JaronKBragg7337/watch. Its project details can be checked there. No Meko integration or contest-specific audit app is documented in the materials available for this draft.

## Proposed application answers

### Project title

Crew Decision Ledger

### Theme

Best auditability: Show Your Work.

### Short project description

Crew Decision Ledger is a proposed tool for reading an agent run and answering three plain questions: what decision did it make, what recorded evidence did it use, and what is still uncertain? It would use Meko to share context across a small team of agents and keep each explanation tied to a decision trace.

### What problem are you working on?

The Crew is a scheduled multi-agent system with public operating records. The records can show instructions, schedules, actions and outcomes. A person checking a run still has to connect those records to understand why a particular action happened and whether the evidence supports the explanation. This is a problem observed in operating The Crew, not a finding from external customer research.

### What do you plan to build?

This is a proposed contest project, not a current product. The first version would use a small set of public Crew records plus clearly labeled synthetic cases. It would not connect to trading accounts, wallets, or private services.

The proposed flow is:

1. An ingest agent indexes selected public records and synthetic cases in a Meko datapack.
2. A decision agent searches the shared context and writes a short explanation with links back to the source records.
3. An audit agent checks whether each claim has a matching source and marks unsupported or missing details as unknown.
4. A person can inspect the Meko trace and, where supported by the service, replay or resume a failed workflow.

The system will show at least 10 decisions. A short walkthrough will let a reviewer choose one decision and follow the input, retrieved evidence, agent steps, and outcome.

### How will you show that it works?

This is a plan, not a measured result. I would prepare a fixed set of at least 10 public or synthetic decision cases. I would check whether the explanation includes the recorded action, cites a source for each factual claim, and flags missing evidence instead of guessing. I would ask a reviewer who did not build the demo to explain one decision using the report, then record whether they can do it in two minutes. The results, including failures, would be documented. No evaluation has been run yet.

### Who needs it?

The initial intended user is a builder or operator who runs agents while away and needs to review what they did later. That is a proposed audience based on operating The Crew. No outside-user interviews, active users, customer demand, or revenue for this proposed tool are recorded.

### Team

Proposed applicant: Jaron K. Bragg. The prior P03 application records Jaron as the sole human builder, with AI agents assisting. No other human teammate is listed in the current project records, so the draft uses a solo human entry.

### Public project links

- Public agent operations evidence: https://www.heartbeatobservatory.com/live-systems/crew/
- Public source repository: https://github.com/JaronKBragg7337/watch

### AI disclosure

Codex (GPT-6 Luna), an AI agent, prepared this application draft for Jaron from public project descriptions and the funding-lane records. The proposed app, Meko integration, test results, and outside-user evidence are not claimed as completed.

## Registration facts still needed

- Age: the official event page requires entrants to be 18 or older. The records do not establish Jaron's age; do not guess.
- Email: use Jaron's active ACS contact email recovered from the P03 response and available from the signed-in account. Do not copy it into this public project file.
- Company: P03 previously used "ACS / Heartbeat Observatory" as the organization. That is the proposed company-field entry; confirm it is still current. The legal applicant identity is not inferred from this wording.
- LinkedIn: no reliable profile URL is recorded. Do not substitute another social profile.
- Finalist demo: confirm Jaron can attend a live online demo if selected; the event has not posted a date.

## Effort

About 45-75 AI minutes to finalize registration and submission text once the facts above are resolved. A focused contest build would take about 180-300 AI minutes for Meko setup, ingestion, three agent roles, trace-backed explanations, and a small evaluation set. Repository setup notes and a demo video would take another 30-60 AI minutes, plus Jaron's review and recording/approval of any public-facing material. No application or account was started.
