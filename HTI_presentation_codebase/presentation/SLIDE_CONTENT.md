# Endterm presentation: slide content

**Title:** Cognitive Load in AI-Assisted Simulated Trading
**Talk length:** 8:00 across 10 slides, then 4 min Q&A. Backup slides follow the main deck.
**The one sentence to remember:** *Advice made people more accurate at no workload cost. Adding an explanation did not help them check the advice; it made them follow it more, including when it was wrong.*

All numbers below come from `analysis/analysis.py` (outputs in `analysis/output/results.json`). Figures are in `analysis/output/figures/`. The participant is always the unit of analysis: n = 46 completed sessions.

> **Fill in before presenting.** Items marked **[CONFIRM]** are facts I can't see in the code or data: ethics approval, recruitment, and why the protocol changed from the v2 report.

---

## Slide 1 · Problem statement (0:40)
*Rubric 1*

**On slide**
- Title: **When an AI explains its trading advice, do people check it or just trust it?**
- AI assistants increasingly give financial advice *with reasons*: robo-advisors, broker copilots, LLM chat.
- An explanation could make advice easier to verify, or more persuasive when it is wrong.
- **Question:** how does adding a short explanation change **perceived workload** and **decision quality**?

**Visual:** the condition chips (A no advice · B recommendation · C recommendation + explanation), or a small screenshot of the review panel.

**Say:** "Interfaces that feel easier can still produce worse decisions. So we measured effort and decision quality together, in a trading task where the correct answer is known."

---

## Slide 2 · Why it matters: applications and impact (0:40)
*Rubric 1*

**On slide**
- **Applications:** robo-advisors, trading-app copilots, and any AI decision aid that shows its reasoning (credit, medical triage, fraud review).
- **Risk:** explanations are often treated as a safety feature ("show your reasoning"). If they increase blind acceptance, the safety case reverses.
- **Impact:** evidence for *how* to present advice: what to show, and when, so users catch AI mistakes without extra mental load.

**Say:** "Regulators and designers push for explainability. We test whether a typical short explanation actually helps users catch errors."

---

## Slide 3 · Literature survey and gap (1:00)
*Rubric 2 · source: HTI_Detailed_Literature_Report.pdf*

**On slide.** Use a three-column table: *Finding · Source · What we took from it*

| Strand | Key finding | Design consequence for us |
|---|---|---|
| Explanations and reliance | Explanations increased acceptance of AI advice **whether the AI was right or wrong** (Bansal et al., CHI 2021 [8]) | Keep the advice identical in B and C; count harmful switches as well as accuracy |
| | Explanations help only when verifying is cheaper than solving (Vasconcelos et al., CSCW 2023 [14]) | Explanations reference facts on screen, so they *can* be checked |
| | Cognitive forcing reduces over-reliance but is rated as more effortful (Buçinca et al., CSCW 2021 [7]) | Same initial-choice step in every condition, so deliberation is not confounded |
| Measuring reliance | Separate uptake of correct advice from resistance to wrong advice (Schemmer et al., IUI 2023 [9]) | Record initial and final choices; report beneficial vs harmful switches with denominators |
| Human–AI teams | Human–AI teams on average do *worse* than the better of human or AI alone (Vaccaro et al., Nat. Hum. Behav. 2024 [10]) | Benchmark against the advisor alone (75%) and the human alone |
| Workload | NASA-TLX; Raw (unweighted) TLX (Hart & Staveland 1988 [2]; Hart 2006 [11]) | Six ratings after each condition block |
| Automation bias | Commission errors with imperfect automation hit experts too (Parasuraman & Manzey 2010 [4]; Lee & See 2004 [3]) | Planted, detectable errors; record experience, don't assume experts are immune |
| Trading interfaces | Colour, swipe-to-trade and gamification change trading behaviour (Grant et al. 2024 [12]; FCA 2024 [13]; D'Acunto et al. 2019 [6]) | Hold layout and visuals constant across conditions |

**Gap (bottom bar):** prior work uses classification, maze or text tasks with probabilistic AI. Few studies measure **workload and reliance together** in a **constrained financial decision** with **planted, typed errors** (risk cap, fee, probability), within subjects.

**Say:** "Bansal showed explanations raise acceptance regardless of correctness, and Vasconcelos showed it depends on verification cost. Our task makes verification possible with on-screen numbers, so we can see which effect wins in a trading setting."

---

## Slide 4 · Experiment protocol (1:00)
*Rubric: Protocol*

**Visual:** `project_slide.png`, the full-slide protocol diagram we already made.

**Key points to say**
- **Within-subjects**, three conditions. **A** no advice is the control. **B** and **C** are the interventions and show the identical recommendation; C adds a 25–28-word explanation.
- **Trial:** facts → **initial choice (≤30 s)** → review panel → **final choice (≤30 s)**. The initial choice is made before any advice, so the change isolates the advice effect.
- **Task:** hold one unit; BUY, HOLD or SELL. Correct = the highest expected payoff within the loss cap. Every scenario has a unique answer, checked in code.
- **Simulated AI advisor:** fixed outputs, 3 correct and 1 planted error per block (75%). The error types are ignoring the loss cap, ignoring the fee, and treating the odds as 50/50. In C the explanation follows the flawed reasoning.
- **Counterbalancing:** 6 condition orders × 3 scenario-set mappings, allocated in rotation.
- **Measures:** Raw NASA-TLX after each block (primary); final accuracy, response time, and beneficial/harmful switches (secondary).

---

## Slide 5 · Participants, apparatus, ethics, data processing (0:45)
*Rubric: Protocol*

**On slide (two columns)**

*Participants and data*
- **47 sessions started → 46 completed** (1 aborted after 4 trials; excluded and reported). Target was 25.
- Trading experience: 23 none · 12 less than monthly · 8 monthly or more · 3 not reported. **[CONFIRM recruitment: e.g. students and trader contacts]**
- 552 scored trials · 138 TLX blocks · collected 28–30 Nov 2026 · median session **4.5 min** (IQR 4.0–5.2).
- Data quality: **1 timeout in 1,104 decision phases (0.09%)**; no invalid timings; logging complete for every session.

*Apparatus and ethics*
- Local browser app, standard-library Python server and SQLite; no internet; exports three CSVs. The server keeps the clock and rejects stale or duplicate steps.
- Consent confirmed before every pilot-mode session; anonymous IDs; no names, broker data or money; debrief explains the planted errors. **[CONFIRM course/IRB clearance]**

*Preprocessing and analysis*
- Correctness is scored against the pre-registered rule; a final timeout counts as incorrect. Response times are used only when timing was valid.
- Participant-level paired tests (plan in report §9), **Holm** correction on the secondary family, participant-cluster bootstrap CIs; logistic models with participant-clustered SEs.

**Changes from the proposal (protocol v2) after piloting [CONFIRM the reasons]**

| Proposal v2 | What ran | Likely reason |
|---|---|---|
| 36 trials (12 per condition) | **12 trials (4 per condition)** | Session length; the full session would have taken 45–50 min |
| 20 s per phase | **30 s per phase** | Timing gate; pilot feedback ("30 sec is too less for calculation") |
| 3 practice trials + comprehension check | 1 practice trial with feedback | Shorter session |
| Trust item after B and C | Dropped | Shorter questionnaire |
| 9 correct / 3 wrong per condition | 3 correct / 1 wrong per block | Same 75% advisor accuracy |

---

## Slide 6 · Result 1: advice improves accuracy, the explanation adds little (1:00)
*Rubric 3*

**Visuals:** `fig1_accuracy_initial_final.png` (left) + `fig2_accuracy_by_advice_correctness.png` (right)

**Numbers**
- Initial accuracy is the same everywhere: **46–47%**. This confirms that randomisation worked, since no one has seen advice at that point.
- Final accuracy: **A 46% → B 61% → C 64%**.
  - **B − A = +14.7 pts**, 95% CI [4.8, 24.5], d_z = 0.44, **Holm p = .013**.
  - C − A = +17.9 pts, p < .001.
  - **C − B = +3.3 pts**, 95% CI [−5.7, 12.2], **Holm p = .77**: not significant.
- Logistic model (scenario fixed effects, period, clustered SEs): **B OR = 2.0** [1.25, 3.21], **C OR = 2.35** [1.51, 3.64] vs A; C vs B OR = 1.17, p = .47.
- **Split by advice correctness** (fig 2):
  - When the advice was right: A 49% · B 72% · **C 80%**.
  - When the advice was wrong: A 37% · B 26% · **C 15%**.
- **Benchmark:** the human–AI team (61–64%) **stayed below the advisor alone (75%)**, matching Vaccaro et al.

**Say:** "Advice helps on average. But the explanation's small average gain hides a trade-off: it raises accuracy on correct advice and halves it on wrong advice."

---

## Slide 7 · Result 2: explanations increase reliance, right or wrong (0:50)
*Rubric 3*

**Visual:** `fig3_switches.png` (+ one callout box)

**Numbers (B → C)**
- Beneficial uptake (initially wrong, advice right): **52% → 62%** (40/77 → 45/72).
- **Harmful switch** (initially right, advice wrong): **48% → 67%** (11/23 → 12/18).
- Final choice = wrong advice: **65% → 85%** (30/46 → 39/46).
  - Paired McNemar on the same participants: 12 followed the wrong advice only in C, 3 only in B; **exact p = .035**.
- Switch model (trials where the initial choice ≠ advice): the explanation raised the odds of switching to **wrong** advice, **OR = 3.5** [1.3, 9.6], p = .016. For correct advice OR = 1.5, p = .18. The interaction itself is not significant (p = .21), so describe it as an increase in reliance overall.
- **Callout:** on the loss-cap error scenario (X4), **93% of final choices in C broke the loss cap**, vs 53% in B and 56% in A.

**Say:** "This is Bansal's finding reproduced in trading. The explanation persuades; it doesn't help people verify. It was worst for the risk error, because the explanation talked about expected payoff and never mentioned the cap."

---

## Slide 8 · Result 3: workload and decision time (0:50)
*Rubric 3 · primary outcome*

**Visuals:** `fig4_tlx.png` (main) + `fig7_tlx_by_block.png` (small) · optional `fig6_final_rt.png`

**Numbers**
- **Primary (pre-registered): Raw TLX C − B = −0.59 points**, 95% CI [−2.31, 1.14], t(45) = −0.69, **p = .50**, d_z = −0.10.
  - The CI rules out a workload change larger than about 2.3 points on a 0–100 scale.
- B − A = +0.79, Holm p = .77. Means: **A 35.8 · B 36.6 · C 36.0**. No subscale differed (all Friedman p > .10).
- The driver of workload was **practice, not advice**: TLX fell **38.7 → 36.3 → 33.3** from the first to the third block, a difference of −5.4 points [−6.8, −4.0], d_z = −1.14.
- **Time:** the explanation added **0.86 s** to the final choice (C − B, 95% CI [0.26, 1.46], p = .006). The recommendation alone added nothing (B − A, p = .40).

**Say:** "People spent under a second on the explanation and reported no extra workload. That is consistent with skimming the reason rather than checking it."

---

## Slide 9 · Interaction factors: what drove performance and load (0:35)
*Rubric 3*

**On slide.** A factor table works best:

| Factor | Effect | Evidence |
|---|---|---|
| Advice correctness × explanation | Explanation helps on right advice, hurts on wrong | 80% vs 72% / 15% vs 26%; OR 3.5 for switching to wrong advice |
| Error type | Loss-cap error worst with an explanation (7% correct); any advice on the 50/50-odds error dropped accuracy from 60% to 13% | `fig8_error_types.png`, about 15 per cell, descriptive |
| Practice (block position) | Workload ↓ 5.4 pts; accuracy unchanged (55% → 59% → 57%) | Period terms ns in the accuracy model |
| Deliberation | Median initial decision 3.8 s; 34 of 46 under 5 s, so most did not calculate | Initial accuracy 46%, near the 33% chance level |
| Effort | Participants reporting higher workload were **more** accurate | Spearman ρ = 0.38, p = .01 |
| Trading experience | No reliable moderation | Interaction ORs ns (n = 43) |

**Say:** "The interface factor that mattered was *what* the explanation said. A reason that omits the binding constraint makes the error invisible."

---

## Slide 10 · Deployability, limitations, impact (0:40)
*Rubrics 3 and 4*

**Objectives vs outcome**
- RQ1 (primary, C vs B workload): **answered**, no measurable change. Secondary: no accuracy gain, but **more reliance on wrong advice**.
- RQ2 (advice vs none): **+15 pts accuracy, no workload cost**.
- RQ3 (experience): no reliable moderation; descriptive only.
- **Data collection on 25 participants: exceeded (46 complete).**

**Deployability**
- *The tool:* the app runs on any laptop with Python, needs no installs, and is reusable for new advice designs. To scale online it would need hosting, accounts, attention checks, and a database server.
- *The findings:* explanations should support **verification**, not justification. Show the check ("worst-case loss 13 ≤ cap 15"), state the constraints the advice relies on, and flag uncertainty.

**Limitations**
- Short session (12 trials, 4 per condition; 1 error exposure per assisted block).
- Fast, often guessed decisions (median 3.8 s; no-advice accuracy 46% failed the 50–90% pilot gate).
- Convenience sample, mostly novices; synthetic probabilities, no real money; fixed advisor.

**Future work**
- Explanations that show the check, or a "verify before accept" prompt.
- The full 36-trial protocol; incentive for accuracy; experienced traders; an LLM advisor with varying accuracy.

**Closing line:** "An explanation is not a safety feature by default. In our task it made people more confident followers, not better checkers."

---

## Backup slides (for Q&A)

- **B1 · Full contrast table:** every paired contrast with mean diff, CI, p, Holm p and d_z (from `results.json`).
- **B2 · Model tables:** M1 (accuracy), M2 (switching), M3 (experience). CSVs are in `analysis/output/`.
- **B3 · TLX subscales:** `fig5_tlx_subscales.png`.
- **B4 · Error types:** `fig8_error_types.png`.
- **B5 · Scoring rule worked example:** X1 or the report's example (P 100 / U 110 / D 92, p 0.6, c 1, L 10 → HOLD).
- **B6 · Screenshots of the app:** initial screen, review panel in B and C, TLX form.

## Likely questions and answers

| Question | Answer |
|---|---|
| Is a fixed-rule advisor really "AI"? | It is a controlled stand-in for an AI advice interface. We study how advice is *presented*, so the advice must be identical in B and C. A live model would confound presentation with output. |
| Why no effect on workload? | Probably shallow processing: decisions took about 4 s and the explanation added under 1 s. People didn't engage enough for it to cost effort. Practice reduced workload far more than any condition. |
| Isn't 46% accuracy near chance? | Above the 33% chance level, but low. The 30 s limit and no incentive meant many people guessed. This is our main limitation, and the fix is an accuracy incentive and more practice. |
| Are 4 trials per condition enough? | For accuracy and workload we compare participant means (46 pairs). For reliance there is only one error exposure per block, so we report counts and treat it as descriptive, except the paired McNemar test. |
| Order effects? | Counterbalanced over 6 orders; period terms are in the models. Workload fell with block position but accuracy didn't. |
| Why is the team worse than the advisor? | People rejected about 25% of correct advice and accepted most wrong advice. This matches the meta-analysis by Vaccaro et al. |
| What would you change in deployment? | Make the explanation show the verification step, or require users to state the risk check before revealing the recommendation. |

## Full speaker script (≈ 8 min, about 1,000 words)

**[1]** We studied a question that matters as AI advisors start explaining themselves: when an AI explains its trading advice, do people check it, or just trust it more? We measured two things together: how hard the task felt, and whether people made the right decision.

**[2]** This applies to robo-advisors and trading copilots, and to any AI that shows its reasoning. Explanations are often assumed to make AI safer. If they actually make people accept mistakes, that assumption is backwards.

**[3]** The literature points both ways. Bansal and colleagues found that explanations raised acceptance whether the AI was right or wrong. Vasconcelos showed that explanations help when checking them is cheap. Schemmer argued that we must separate taking good advice from rejecting bad advice, and Vaccaro's meta-analysis shows human–AI teams often do worse than the AI alone. What's missing is a test that measures workload and reliance together, in a financial decision with a known correct answer and errors we control.

**[4]** Our protocol: each participant did three blocks: no advice, a recommendation, or the same recommendation with a short explanation. On every trial they first chose on their own, then saw the review panel, then made a final choice, with 30 seconds per phase. The correct answer is the highest expected payoff that stays within a loss cap. Our simulated advisor was right three times out of four; the fourth was a planted error: ignoring the cap, ignoring the fee, or treating the odds as 50/50. After each block participants rated workload on NASA-TLX.

**[5]** 46 of 47 participants completed the study, against a target of 25. Sessions took about four and a half minutes, there was one timeout in over a thousand decisions, and logging was complete. Compared with the proposal, we shortened the session to 12 trials and lengthened the timer to 30 seconds after piloting. We analysed at the participant level with paired tests and Holm correction, as pre-registered in our report.

**[6]** First result: advice works on average. Before seeing advice everyone was around 46% accurate. After a recommendation, final accuracy rose to 61%, and with an explanation to 64%. The recommendation effect is significant; the extra benefit of the explanation is not. Splitting by whether the advice was right shows why. With correct advice, the explanation pushed accuracy to 80%. With wrong advice, it dropped to 15%. And even the best human–AI team stayed below the advisor alone at 75%.

**[7]** Second result: the explanation increased reliance in both directions. Among people who were initially right and then saw wrong advice, 48% switched to it with a recommendation alone, and 67% with an explanation. Overall, 85% of final answers followed wrong advice when it was explained. On the loss-cap error, 93% of explained-advice answers broke the cap. The explanation discussed expected payoff and never mentioned the constraint, so the error became invisible.

**[8]** Our primary outcome, workload, did not change: the difference was under one point, and the confidence interval excludes anything over about two points. What did reduce workload was practice: about five points from the first block to the last. The explanation added under a second of decision time, which suggests people skimmed it rather than checked it.

**[9]** So the interaction factors that mattered were the correctness of the advice combined with whether it was explained, the type of error, and how much people deliberated. Most decisions took under five seconds. Participants who reported more effort were actually more accurate. Trading experience made no reliable difference.

**[10]** To sum up: advice improved accuracy at no workload cost, but a typical explanation made people better followers, not better checkers. Our tool is ready to reuse. For real products, we'd recommend explanations that show the verification step, such as the worst-case loss against the cap, rather than justifying the answer. The main limitations are the short session, quick guess-like decisions, and a mostly novice sample. Next we'd test verification-style explanations with longer sessions and incentives. Thank you.
