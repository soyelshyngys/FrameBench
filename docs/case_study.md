# Can a better preference forecast choose a better generator?

For a given request, a ranking system only gets credit for the generator it picks. A probability model can improve on dozens of lower-ranked matchups without once changing that choice. FrameBench measured both quantities and exposed the gap through an offline workbench.

## Experiment design

**Historical.** KlingAI Research’s VideoGen-RewardBench contains 25,234 comparisons over 400 prompt strings. We adapted a reward-model benchmark to pre-generation selection. Only generator identities and text enter the router. We canonicalized orientation, retained ties for utility, reconciled duplicate labels and grouped related prompts and shared clips before splitting. Training-only grouped cross-validation controlled vocabulary and regularization. The fixed selection came from training slates. Testing used a committed prediction freeze. Pooled descriptive outcomes had been inspected during the original audit.

**Contemporary.** Rapidata’s 823,169 votes cover three questions over 79 prompts. The ten-generator pilot used prompt alignment alone. Datapoint AI’s 325,520 votes represent 32,552 clip comparisons across 314 prompts. The complete original cohort has 14 generators. Excluding a partial slate left 218 training prompts in 186 groups. Frozen grouping, a publisher-aware reserve, training-only cross-validation and prediction hashes preceded the validation outcome join. These tasks have different judgments and opponent sets.

## From pair forecasts to one choice

For Datapoint, let `sᵢ(x) = aᵢ + bᵢᵀφ(x)`. The probability a judge prefers i to j is `sigmoid(sᵢ − sⱼ)`. Aggregate counts support a penalized binomial working likelihood. The intercept-only Bradley–Terry model shares statistical strength across matchups. Smoothed head-to-head rates can capture pair-specific deviations. Independent identity ablations isolate the contribution of features.

The challengers used a 96-term lexical budget or the pretrained Sentence Transformers all-MiniLM-L6-v2. Its frozen 384-dimensional output passed through a 16-component PCA fit on the training fold. The generator with highest mean predicted vote share wins the ranking. **Observed utility** then averages the selected arm’s actual vote fraction over its 13 opponents. A 5–5 split contributes half. This is retrospective slate scoring. No video was generated.

## Results and interpretation

- [Historical test](../reports/routing_v1_readout.md) — 2,847 decisive judgments across 39 groups. Lexical accuracy improved by 0.48 points over head-to-head [−0.29, +1.23], missing the registered two-point objective. Secondary observed selection rose 0.02159 [−0.01399, +0.06294] on 40 complete slates. The prompt-level log-loss improvement against Bradley–Terry was supporting evidence only.
- [Rapidata development](../reports/modern-v2/closeout.md) — six validation groups. TF-IDF beat fixed by 2.05 points but trailed matched identity by 1.01 points. Both intervals include zero.
- **Datapoint development** — 45 prompts in 38 groups. TF-IDF matched every fixed decision. Semantic log loss fell from Bradley–Terry’s 0.675365 to 0.674655, a nominal difference of −0.000710 [−0.001232, −0.000200]. The comparison against head-to-head included zero. Semantic switched three choices, helping once and hurting twice. Utility fell from 0.56997 to 0.56689, a paired −0.309 points [−0.871, +0.081]. Both contemporary studies stopped before the reserved partitions.

Intervals resample whole prompt groups in pairs, conditional on the observed clips and fits. Ten votes about one pair reuse the same two clips. A judge can contribute across partitions. Residual prompt similarity, judge dependence and variation across generation seeds remain outside these intervals. One clip per Datapoint cell cannot measure repeated-generation performance.

## Shipping the evidence

A [shared service](architecture.md) projects predictions before allowing a separate lookup of observed judgments. Digests protect identities, preprocessing and fits. SQLite lets another interface retrieve the exact saved selection. Public reviewers can replay the historical study and inspect contemporary aggregates. Authorized verification additionally checks every validation probability against the frozen record. This separation keeps negative results inspectable without exposing gated records. [Distribution review](distribution.md) · [Recorded agent session](modern-v2/workbench/agent-response.md)
