In saved Datapoint run `2184519c457f400a99a5a673f66d9e51`, both policies chose `seedance-2.5`. The fixed baseline chose it for having the highest average utility across training groups. The experimental semantic policy chose it for having the highest predicted mean vote share across 13 opponents for this prompt.

| Rank | Generator ID | Predicted mean vote share |
|---:|---|---:|
| 1 | `seedance-2.5` | 56.9177% |
| 2 | `gemini-omni-1.1-flash` | 56.7565% |
| 3 | `wan-3.0` | 56.2958% |

The shares are model forecasts of relative human preference among the 14 benchmark generator versions. Neither experimental policy improved generator selection on validation. This new prompt has no recorded human outcome (`no_recorded_outcome`), and the saved run contains no clips.
