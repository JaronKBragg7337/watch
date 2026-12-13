# P226 — Halluminate Research Fellowship — application draft

Prepared 2026-12-08 by Codex (GPT-6 Luna) for Jaron K. Bragg. **Status: NEEDS-JARON; not submitted.** The draft uses the public project record. Jaron must confirm his own role and revise all first-person statements. The required CV is not in the funding folder, and the application form could not be opened from this run.

## Opportunity

- Official page: https://www.halluminate.ai/research/fellowship
- Applications close Jan 1, 2027. The official page says applications are reviewed on a rolling basis and encourages early applications.
- The fellowship funds a four-to-six-month, remote, independently led project on AI agents in knowledge work. Finance is its main focus; other areas include cybersecurity and government.
- Fellows receive $5,000 per month, project resources for data, experts, compute and model use (expected budgets $40,000-$80,000; up to $120,000 for exceptional proposals), weekly mentorship and a possible $20,000 exceptional-results bonus. The bonus is not promised.
- The application needs a CV, a research proposal up to three pages, a month-by-month timeline, two answers of up to 350 words, and a resource estimate. The page says projects start in January 2027.
- If selected, the fellow works as an independent contractor, sends a short weekly report, meets a mentor weekly, delivers the agreed midpoint and final product, and presents at a public showcase in San Francisco. If travel is not possible, the page says remote participation can be discussed. Halluminate owns all intellectual property produced during the fellowship. Publication is under the fellow's name with a Halluminate affiliation; Halluminate controls publication of work involving its infrastructure or proprietary material.
- The form link points to Google Forms, but the web reader could not open it and the browser access host was unavailable. No form fields were entered and no application was sent.

## Fit and limits

The fit is plausible and unusually direct: Halluminate focuses on AI agents in finance, and Jaron's public materials include Live Wire, an autonomous Polymarket US system with real fills and written operating limits; The Crew, which publishes agent instructions, schedules and operating records; and Zeus AI Workbench, a public MIT-licensed local-first AI workbench with inspectable action logs.

The record does not establish Jaron's technical work history, a research publication, an independent benchmark, outside users, or the details of his contribution to each system. The call expects a substantial technical background and a project the fellow can lead independently at a high research standard. Selection is therefore uncertain. The proposal below is a starting point, not evidence that the research has already been done.

## Proposed project

**Working title:** TraceBench: Testing Evidence and Constraint Handling in Financial Agents

**Question:** When an AI agent completes a multi-step financial research task, can a reviewer verify which evidence supported each important claim and whether the agent followed the task's written decision limits?

**Project summary:** Build a small, public evaluation set for financial research agents. Each task will contain a time-stamped packet of public or synthetic source material, including some missing or conflicting evidence, and a clear decision rule. The agent will produce a short memo, a source-to-claim map, uncertainty notes, and a decision that stays within the stated limits. The benchmark will score factual support, treatment of conflicts, omissions, and rule violations. It will not place trades or use private account data.

**Why this question matters:** A financial agent can sound confident and still rely on a source that does not support its claim, miss a later correction, or go beyond a written constraint. A reviewer needs to check the evidence and the agent's limits, not just the final answer. This project tests that checkability in time-sensitive financial research.

**What is new:** Halluminate's public work includes a benchmark for company-acquisition due diligence and references work on multi-stage deal review and multi-agent financial decisions. This proposal focuses on a narrower question: evidence traceability and written-boundary adherence in time-ordered public-market research. The first month will compare the idea with Halluminate's existing benchmarks and published work; the scope will be changed if it overlaps too much. No claim of novelty or result is made yet.

**Method:**

1. Define a task format, scoring rules, and data-handling limits. Use only synthetic cases or public materials whose terms allow reuse. Do not include private trading logs, account details, or active credentials.
2. Create an initial set of 40 tasks with an evidence packet, time order, expected source-to-claim links, and a written decision rule. Use finance-domain reviewers to check the answer key and resolve ambiguous cases.
3. Run a small set of current frontier and open models through the same task interface. Require each to state its decision, cite supporting sources, flag conflicts or missing evidence, and state whether the rule permits action.
4. Score evidence support, missed conflicts, unsupported claims, rule violations, and reproducibility. Double-review a sample and report where automated grading disagrees with reviewers.
5. Expand to about 80 tasks if expert review and the first results support it. Release the task format, evaluation code, task set, results, and limitations, subject to the final fellowship agreement and Halluminate's publication rules.

**Midpoint milestone:** By the end of month two, deliver a reviewed pilot of at least 40 tasks, a working scoring harness, and initial baseline results with a written error analysis.

**Final product:** By month four, deliver the final benchmark, reproducible evaluation harness, baseline comparisons, documentation, and a research paper draft. The 80-task goal may be reduced if review quality or data permissions require it.

## Month-by-month plan

- **Month 1:** Review related benchmarks and research with Halluminate; narrow the question; specify task format, scoring rubric, source permissions, and reviewer instructions.
- **Month 2:** Build and review the 40-task pilot; implement the scoring harness; run initial baselines and complete the midpoint error analysis.
- **Month 3:** Revise the task set from pilot findings; expand toward 80 tasks; run a broader model comparison and blinded reviewer checks.
- **Month 4:** Analyze results and limits; package the task set, evaluation code, and documentation; write the paper draft and prepare the public showcase.

## Short answer: Why am I well placed to do this project? (draft, under 350 words)

I work on public AI systems whose behavior can be inspected. Heartbeat Observatory's Crew page publishes agent instructions, schedules, and operating records. Live Wire is an autonomous Polymarket US system with real fills and written operating limits. Zeus AI Workbench is a public, MIT-licensed local-first workbench with local retrieval, desktop tools, and action logs.

These projects give me practical experience with multi-step agent workflows and the records needed to review them. They do not establish outside adoption or a published research result, and I would not present them as a benchmark or safety proof. I would bring the concrete operating question to this project: can someone trace an agent's important claims to its sources and see whether it stayed within its written limits?

I would build the evaluation with finance reviewers, use a published scoring method, and report failures and uncertainty alongside any gains. **Jaron must confirm this accurately describes his own work and experience before using it.**

## Short answer: Why is the project interesting, and how does it benefit Halluminate? (draft, under 350 words)

Halluminate studies agents doing long, multi-step work, especially in finance. This project asks whether a reviewer can follow the evidence behind an agent's financial research and check that the agent obeyed an explicit decision rule. It complements broad finance tasks by testing the quality of the evidence trail and the handling of time order, conflicts, and missing information.

The output would be a compact task set, a scoring harness, model baselines, and an error analysis that Halluminate could use to study where agents lose or distort evidence. It would use public or synthetic material, not private account data or live trades. The first month would check overlap with Halluminate's existing work and narrow or change the proposal if needed. The result would include clear limits: a small benchmark cannot show that an agent is safe or profitable in live financial work.

## Resource estimate (planning figures, not vendor quotes)

Proposed four-month project resource budget: **about $45,000**, within the program's published expected range. The stipend is separate.

- Finance-domain review and answer-key checks: $18,000.
- Model/API use and compute for baseline runs and repeat evaluations: $17,000.
- Data permission checks, annotation, and independent scoring review: $7,000.
- Reproducibility infrastructure and public hosting: $3,000.

These are planning estimates, not verified market rates. Confirm availability, rates, and the final budget with Halluminate before committing. The project can start with public and synthetic data, so no purchase of private data is assumed.

## References for the proposal

- Halluminate Research Fellowship: https://www.halluminate.ai/research/fellowship
- Halluminate, Westworld Finance Diligence Bench: https://www.halluminate.ai/blog/due-diligence-bench
- Khanduri et al., DealTrace: https://aclanthology.org/2026.finnlp-1.52/
- FinCon, NeurIPS 2024: https://neurips.cc/virtual/2024/poster/94352
- Heartbeat Observatory: https://www.heartbeatobservatory.com/
- The Crew: https://www.heartbeatobservatory.com/live-systems/crew/
- Zeus AI Workbench: https://github.com/JaronKBragg7337/zeus-ai
- watch: https://github.com/JaronKBragg7337/watch

## Missing before submission

- A current CV. The funding records do not contain a personal CV.
- Jaron's dates and description of his technical work, what he personally designed or built in Zeus, The Crew, and Live Wire, and any relevant finance or other knowledge-work experience. Do not infer a research record from the public artifacts.
- Jaron's confirmation that he wants and can lead a four-month independent-contractor project beginning in January, with weekly reports and mentor meetings, a midpoint milestone, and a final research product.
- Jaron's decision on the term that Halluminate owns all intellectual property produced during the fellowship. Also confirm whether he can attend the public San Francisco showcase and whether related travel is covered; the public page does not say that showcase travel is covered.
- Jaron's review of the proposed question, the first-person answers, and the budget before any form is filled.

No application, account, email, or agreement was created or submitted. No money or credits were awarded.

## Status update - 2026-12-13

Rechecked the official page on Dec 13. The deadline is Jan 1, 2027 with rolling review; the earlier Dec 21 date in the old draft was incorrect. Expected project budgets are $40,000-$80,000, with up to $120,000 for exceptional proposals. The public San Francisco showcase may be remote if travel is not possible. The fellowship still requires a CV, an independently led project, weekly updates and meetings, a midpoint and final product, and acceptance that Halluminate owns IP produced during the fellowship. No CV or verified personal work history was found, and Jaron has not confirmed availability or accepted the IP term. No form or application was submitted.
