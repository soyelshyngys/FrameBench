# Can a better preference forecast choose a better generator?

[Explore the live study](https://soyelshyngys.github.io/FrameBench/#research) · [Compare strategies](https://soyelshyngys.github.io/FrameBench/#benchmarks) · [Run a historical prediction](https://soyelshyngys.github.io/FrameBench/#playground)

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

## Why did the hindsight winner look so much better?

The central test of model routing is the decision before generation. A forecast can change the estimated chance of beating each opponent without ever changing the top pick. That distinction matters when the application can choose only one generator.

On 40,950 Datapoint AI validation votes, MiniLM reduced group-weighted log loss from 0.675365 for Bradley–Terry to 0.674655. Its selection credit was 56.69% against 57.00% for the fixed policy. The paired difference was −0.309 percentage points with a 95% group interval of −0.871 to +0.081. It picked the training winner, Seedance 2.5, on 42 of 45 prompts. Of the three changes, only one helped.

That suggests a specific experiment without another fit. Imagine a veto with access to the outcomes. It keeps each beneficial switch and rejects every harmful one. Even that rule gains only **0.0405 percentage points** over Seedance after averaging within and across the 38 prompt families. A threshold on those proposals could do no better in this sample.

A second diagnostic asked what happens when selection and scoring reuse human judgments. For every comparison we split the ten votes at random into two equal panels. We selected a generator using one panel, scored against Seedance with both panels and exchanged roles. Averaging over 512 allocations, the apparent advantage fell from **15.13 to 9.61 points** under disjoint scoring. The paired difference was **5.53 points** using unrounded values. Panel winners agreed only 37.29% of the time.

This still gives the selector access to judgments of the exact clips it will be judged on. With a single clip per prompt and generator, we cannot separate repeatable stylistic strengths from unusually good draws. Only one of eight creative categories kept the same leader across development partitions. Repeated validation inspection limits the strength of any subgroup result.

The next useful input is an independent set of creative briefs with blinded human preferences and repeated draws from version-matched generators. Further modeling is deferred. The [technical report](../portfolio/site/report.md) gives the denominators, uncertainty procedure and precision scenarios, with [source credits](../portfolio/site/sources.txt).

### Reproducing a decision without a backend

For public review, a small JavaScript module applies the frozen historical vocabulary, inverse document frequencies and coefficients. It scores 12 study generators locally. The ranking and the historical credit lookup are separate operations. The browser only requests the second file after the visitor chooses to reveal. Anyone can inspect those files, so this illustrates data flow rather than creating a blind evaluation.

Direct comparison with Python covered 58 historical validation prompts and four additional inputs, including an unknown term. All rankings agreed across the 62 inputs and all 4,092 matchup probabilities agreed to within 10⁻¹². The contemporary example comes from one previously released interaction on original text. The site cannot score new contemporary prompts.

## Shipping the evidence

A [shared service](architecture.md) projects predictions before allowing a separate lookup of observed judgments. Digests protect identities, preprocessing and fits. SQLite lets another interface retrieve the exact saved selection. Public reviewers can replay the historical study and inspect contemporary aggregates. Authorized verification additionally checks every validation probability against the frozen record. This separation keeps negative results inspectable without exposing gated records. [Distribution review](distribution.md) · [Recorded agent session](modern-v2/workbench/agent-response.md)
