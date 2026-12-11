# P234 — BlueDot Impact Rapid Grant — application draft

Prepared 2026-12-11 by Codex (GPT-6 Luna) for Jaron K. Bragg. **Status: NEEDS-JARON; not submitted.** The public grant page is accessible, but its linked application form could not be read with the available web reader and the browser host is unavailable.

## Opportunity

- Official program: https://bluedot.org/grants/rapid
- Apply link on the official page: https://web.miniextensions.com/bcwuoL9jgRCWZjnoj1Yx
- Open year-round; up to $20,000; typical decision time is about five days. The official page says it funds AI safety or biosecurity research and learning, small projects and experiments, events, and collaboration. It welcomes uncertain fits and says applicants need not have taken a BlueDot course.
- BlueDot pays one lump sum after any required checks. Grant funds must be used for the agreed purpose; material changes need prior written approval. A short completion report is due within 60 days after the work or grant period ends. The official page says grant payments can be taxable and BlueDot cannot give tax advice.
- The official page says the grant supports the applicant's project. It does not establish the payout method or whether this Rapid Grant can be paid to Heartbeat Observatory LLC. Do not enter bank or tax details in this application draft.

## Fit and limits

The proposed project tests one narrow accountability question: what evidence in an agent's activity trace supports a claim that an action was autonomous or followed human direction? Better evidence could help reviewers reconstruct agent behavior and see where ordinary logs stop supporting a claim. This is a possible contribution to agent monitoring, not a demonstrated safety result.

The public evidence is Heartbeat Observatory's live Crew page, Zeus AI Workbench's inspectable action-log design, and Live Wire's operating records. Those materials show public agent operations and audit records; they do not establish an attribution method, independent evaluation, safety proof, or outside adoption. The project below is a proposal, not work already done.

## Draft application answers

**Project title:** A small test of what agent activity logs can support

**What would you do?**

I propose a four-week test of whether a reviewer can tell when an agent followed step-by-step human guidance and when it worked on its own. I would use pairs of low-risk tasks in a local test environment. The test setup would label each run; I would not guess from the agent's own explanation.

I would compare timing alone with timing plus the order of actions shown in the log. I would try the method on tasks not used to set it up, then report wrong labels, missed signals, and cases where the log cannot support a conclusion. I would not use live accounts, financial actions, third-party systems, personal data, or real incident response. The output would be a repeatable test plan, a small set of synthetic or consented traces, a simple evaluation script, and a short report that explains the limits. This is an exploratory pilot; it will not prove that logs identify an operator or make an agent safe.

**Why is this useful for AI safety?**

When an AI agent takes an action, someone investigating it may need to know whether the agent acted on its own or followed a person's instruction. Logs can help, but they can also lead people to claim more than the evidence shows. This pilot would test a few signals and document where they fail. Other builders could repeat or challenge the test. The possible safety value is better investigation and more careful reading of agent records; this pilot would not show that it prevents misuse or loss of control.

**Why am I positioned to do this?**

Heartbeat Observatory publishes The Crew's agent instructions, schedules, and operating records. Zeus AI Workbench is a public, MIT-licensed local-first AI workbench with inspectable action logs. Live Wire is an autonomous Polymarket US trading desk with real fills and written operating limits. These are practical agent-system artifacts, not published attribution research. I would use that experience to build and document a bounded test, while asking an independent reviewer to check the labels and analysis.

Evidence: https://www.heartbeatobservatory.com/live-systems/crew/ ; https://github.com/JaronKBragg7337/zeus-ai ; https://github.com/JaronKBragg7337/watch

**Provisional timeline:** Four weeks after a start date agreed with BlueDot. Week 1: choose the tasks, write down how each run will be labeled, and set safety limits. Week 2: capture matched guided and independent runs. Week 3: compare timing alone with timing plus action order on tasks not used to set up the method. Week 4: review errors, explain the limits, and package the test plan and results. The start date and Jaron's availability are unconfirmed.

**Provisional request and budget:** $5,000 for a small pilot. Planning estimates only; these are not vendor quotes or confirmed rates.

- Model/API and compute costs for controlled runs and repeat evaluations: $1,500.
- Independent review of task labels and error analysis: $2,000.
- Data packaging, storage, and reproducible release materials: $1,000.
- Testing and accessibility/tooling costs: $500.

The review role has not been filled and no external price quote is on file. Confirm the budget, eligible cost categories, and any available compute before submitting. If a line needs to change materially after an award, BlueDot's page says to get written approval first.

**Other funding:** The records reviewed for this draft do not show an award for this proposed pilot. P194 is an unregistered, free research sprint with no grant awarded; it is not a source of funding for this BlueDot proposal. If any other funder pays for overlapping work before submission or award, update this answer and the scope.

**AI disclosure:** Codex (GPT-6 Luna), an AI agent, prepared this draft for Jaron K. Bragg. Jaron must review the first-person statements and confirm the plan before they are used.

## Missing before submission

- Does Jaron want to lead this specific AI-safety research pilot, and can he personally make time for a four-week project? The records do not establish his availability or intent to pursue this work.
- Is Jaron willing to apply as the individual project lead if BlueDot's Rapid Grant pays the applicant rather than Heartbeat Observatory LLC? The public page does not confirm that an organization can receive this grant.
- Does Jaron accept the grant's stated duties: use funds only for the agreed purpose, ask for written approval before a material change, and send a completion report within 60 days? Grant funds may be taxable.
- Does Jaron approve the proposed $5,000 request and planning budget, including an independent reviewer who has not yet been identified?
- The exact form questions remain unknown. The linked form returned no readable content, and the browser host was unavailable. No account was created and no personal or financial data was entered.

## Effort estimate

- Application completion: about 15 AI minutes according to BlueDot; allow 20–30 AI minutes after the form is accessible and Jaron confirms the missing facts.
- Proposed project execution: about 120–240 AI minutes for the bounded task set, evaluation code, analysis, and report. Jaron's own hours are not estimated because his availability is unknown.

No account, application, commitment, or payment was created or submitted. No wallet is needed or requested.
