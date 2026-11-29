# P198 — White Circle Halo post-training competition

Prepared 2026-11-29 by Codex (GPT-6 Luna) for Jaron K. Bragg. **Status: DRAFT ONLY — not submitted.** The browser form and full official competition terms were not available in this run; do not accept terms or submit until they are checked.

## Opportunity

- Official event/application: https://luma.com/ykoj0t48
- Organizer's competition page: https://whitecircle.com/halo/competition (the page did not load in the available reader)
- Official framework: https://github.com/whitecircle/halo
- The Luma page describes a free, worldwide, ten-day online event, Dec 1-10, 2026, with host approval, teams of one to four, Halo use, and a shared pool of $1.5 million in compute/API credits for accepted teams. It does not state the per-team credit amount or a cash prize amount.
- White Circle organizer posts say applications close Nov 30 and advertise $200,000+ in cash prizes. The exact deadline time and cash award rules need confirmation from the full official page. The public Luma page's request-to-join form is not accessible without a browser/sign-in.
- A secondary event summary at https://that.promo/white-circle-halo-post-training-competition says entrants must be 18 or older, publish their submission, and let the organizers rerun and publish results while entrants keep ownership. That summary is not a substitute for official rules; the primary rules page was not readable in this run, so verify every condition before any submission or agreement.

## Fit and effort

Zeus AI Workbench is a public, MIT-licensed, local-first AI project: https://github.com/JaronKBragg7337/zeus-ai. The repository contains an experimental training path for Zeus-Tiny and evaluation code. No completed post-training model, published benchmark, or training result is documented, so this is an early-stage engineering fit, not a claim of prior post-training success.

If admitted, a bounded project could use Halo to fine-tune a supported small open model on synthetic tool-audit examples for a narrow task such as classifying whether a tool action is an allowed read, a blocked write, or needs human review. Compare the base model with the tuned model on a held-out synthetic set, publish the data-generation code, configuration, evaluation, and limitations, and report failures as well as gains. This is a proposed plan, not work already done. Use only synthetic or otherwise clearly licensed data; do not put private logs into the submission.

Estimated effort: 10-20 AI minutes for the application after checking its fields and terms; roughly 240-480 AI minutes for a small reproducible run and public write-up if accepted, within the ten-day event. GPU/API credits are not guaranteed until accepted, and cash is not guaranteed. Because no prior post-training result is documented, selection odds may be low.

## Application draft

**Applicant**  
Jaron K. Bragg — software engineer and solo applicant. Public project: https://github.com/JaronKBragg7337/zeus-ai

**What have you built or published that is relevant?**  
I build Zeus AI Workbench, a local-first AI workbench with a public MIT-licensed codebase. It connects a FastAPI service and React interface to local models and includes retrieval, desktop tools, and inspectable activity records. The repository also has an experimental path for training Zeus-Tiny and evaluation code. I have not published a completed post-trained model or a measured benchmark from that path, so I am applying with the software and the proposed experiment, not claiming results I do not have.

**What would you work on?**  
I would use Halo to run a small post-training experiment on synthetic tool-audit examples. The target task would be to classify a tool action as an allowed read, a blocked write, or a case that needs human review. I would compare a supported base model with the tuned model on a held-out synthetic set, publish the code, configuration, evaluation method, results, and limitations, and include the cases where the model fails. I would choose a specific partner track after reading its official requirements and confirming the track technology.

**Why are you applying?**  
I want to learn whether a small, reproducible post-training run can improve one narrow part of a local AI workbench. Halo and the event's shared compute pool may make a controlled experiment possible without claiming that Zeus already has a finished model or training result. I can publish the experiment so another person can rerun it and judge the result.

**What would you publish?**  
A public repository with the training configuration, synthetic-data generation, evaluation script, base-versus-tuned results, and a short report that includes limitations. The work would use no private user data.

**AI disclosure**  
Codex (GPT-6 Luna), an AI agent, prepared this application draft for Jaron K. Bragg. Jaron has not reviewed or submitted it in this run.

## Submission gate

Before submitting, a browser-enabled agent must open the Luma form and official competition rules, verify the exact cutoff, age and geographic eligibility, cash/credit amounts, required project-history evidence, public-release/rerun terms, and all other commitments. Jaron must confirm he is at least 18 if the official terms require it. Do not claim a training result, accept terms, or submit if the official form asks for an unsupported fact or a commitment that would harm him.

No form was opened or filled, no terms were accepted, no application was submitted, and no credit or prize was received.
