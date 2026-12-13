# FrameBench v0.2.0 · Contemporary research closeout

**Decision C. No contemporary candidate qualifies for a held-out readout.** Development ended with Phase 6F at `ab69bcda2cbf00e7a3cf043f0e02a549d97b226a`. The [workbench integration](../../docs/modern-v2/workbench/README.md) replays those decisions and exposes experimental inference. It changes no production routing rule. Neither contemporary reserved partition was evaluated.

## Datapoint AI · Prompt fulfillment and overall quality

The source audit (checkout only), training controls (checkout only), preregistration (checkout only) and full challenger report (checkout only) document the frozen 14-generator study. Excluding one incomplete training slate left 218 eligible prompts in 186 groups. Validation comprised 45 complete prompts in 38 groups. The 50 reserved prompts in 30 groups remain outside the workbench.

| Policy | Training out-of-fold utility | Validation group utility | Paired change from fixed, points [95%] | Individual log loss |
| --- | ---: | ---: | ---: | ---: |
| Training-fixed Seedance 2.5 | 0.58399 | 0.56997 | Reference | — |
| Head-to-head | 0.58399 | 0.56997 | 0 [0, 0] | 0.675005 |
| Bradley–Terry | 0.58399 | 0.56997 | 0 [0, 0] | 0.675365 |
| Experimental TF-IDF | 0.58196 | 0.56997 | 0 [0, 0] | 0.675244 |
| Experimental MiniLM | 0.57857 | 0.56689 | −0.309 [−0.871, +0.081] | 0.674655 |

TF-IDF was nominated by training cross-validation. It always chose the same generator as fixed on validation. MiniLM changed three decisions, helped once and hurt twice. It reduced mean selection utility by approximately **0.31 percentage points**. Its loss persisted under judge reweighting. Neither challenger cleared positive training improvement or the one-point validation threshold. No inspected constant arm was promoted.

MiniLM's log loss was slightly lower than Bradley–Terry's, with a paired difference of −0.000710 [−0.001232, −0.000200]. Its difference against head-to-head included zero. This is a nominal supporting result after multiple development comparisons. Small improvements across the 91 matchups need not change the top choice. The registered endpoint was the mean vote share earned by the chosen generator against its 13 opponents. An always-Seedance decision estimates a training-based reference for these versions, clips and judges. It says little about universal generator quality.

## Rapidata · Prompt alignment

The separate alignment pilot (checkout only) fit ten arms on 55 prompts in 28 groups. On 12 validation prompts across six groups, TF-IDF scored 0.60909, training-fixed `veo31` scored 0.58856 and matched identity scored 0.61923. Lexical minus fixed was +2.05 points [−0.31, +6.46]. Against matched identity the change was −1.01 points [−6.76, +5.21]. Its probability losses also worsened. This failed the pilot's advancement rule. Its 12 reserved prompts in six groups remain closed. The application exposes only aggregates for this pilot.

These studies differ in criteria, cohorts, prompt distributions and annotation design. Do not pool them. Both estimates average prompts within detected groups and weight groups equally. The paired whole-group intervals condition on the selected fits and observed clips. Development exposure, shared annotators, small group counts and finite generation samples limit interpretation. The initial audits examined pooled outcomes. No new independent generation, costs, provider latency or visual assessment followed from this work.

## Scope of this integration

- [Source fingerprints](../../experiments/workbench-v2/sources.json) pin 87 modern files at the phase boundary. [Verification](../../docs/modern-v2/workbench/verification.json) covers those files and all 63 frozen v1 research hashes. The historical study alone retains its completed test-results viewer.
- The real application reproduced all 45 archived selections for each included method and all 16,380 pair forecasts within 1.12 × 10⁻¹⁶. The three switched MiniLM runs matched recorded differences after separate reveals and database reopens. These checks concern implementation fidelity only.
- The authenticated [Codex trace](../../docs/modern-v2/workbench/codex-trace.json) and [reply](../../docs/modern-v2/workbench/agent-response.md) demonstrate the synthetic prompt workflow. The client had no need for gated prompts, raw ballots or any video. No additional paid service, model fit, encoder download or policy change occurred.
- **Local development only.** No candidate is recommended for a reserved evaluation. The v0.1.0 release archive stays intact. The workbench changes do not constitute a distribution-ready v0.2.0 package. The [release boundary](../../docs/modern-v2/workbench/README.md#distribution-boundary) lists the outstanding reviews.
