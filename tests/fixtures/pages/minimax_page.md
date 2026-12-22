## LLM

[Recharge Now](https://platform.minimax.io/user-center/payment/balance)

### Official Models

| **Model** | **Input** \$ / M tokens | **Output** \$ / M tokens | **Prompt caching Read** \$ / M tokens |
| :- | :-: | :-: | :-: |
| **MiniMax-M4** | \$0.80 | \$3.10 | \$0.05 |
| **MiniMax-M4-Highspeed** | \$1.60 | \$6.20 | \$0.10 |
| **MiniMax-M4** US Hosting (by partners) | \$1.20 | \$4.65 | \$0.075 |
| **MiniMax-M4-Highspeed** US Hosting (by partners) | \$2.40 | \$9.30 | \$0.15 |
| **MiniMax-M3.1-Flash** | \$0.15 | \$0.60 | \$0.015 |

> [!NOTE]
>
> <ol>
>   <li>The billing item is token count; the token-to-character ratio varies slightly depending on the usage scenario, subject to actual consumption</li>
>   <li>Token to English word ratio (estimate): approximately 750 English words consume 1000 tokens</li>
>   <li>**US Hosting (by partners)**: Dedicated U.S.-based inference endpoint (`api-us.minimax.io`, pay-as-you-go only). [View details](https://platform.minimax.io/docs/guides/models-intro.md).</li>
> </ol>

### Third-Party Models

| **Model** | **Input** \$ / M tokens | **Output** \$ / M tokens | **Prompt caching Read** \$ / M tokens |
| :- | :-: | :-: | :-: |
| **DeepSeek-Flash** (Peak) | \$0.30 | \$1.20 | \$0.006 |
| **DeepSeek-Flash** (Off-peak) | \$0.15 | \$0.60 | \$0.003 |

> [!NOTE]
>
> <ol>
>   <li>Current model version: `DeepSeek-V4.1-Flash-1214`</li>
>   <li>`DeepSeek-Flash` follows DeepSeek's official peak/off-peak schedule: Peak is 01:00–04:00 and 06:00–10:00 UTC Monday through Friday (excluding Chinese public holidays), and all other hours, weekends, and Chinese public holidays are Off-peak (50% off).</li>
> </ol>

> [accordion] Legacy Models
>
> > [tab] Standard
> >
> > | **Model** | **Input** \$ / M tokens | **Output** \$ / M tokens | **Prompt caching Read** \$ / M tokens |
> > | :- | :-: | :-: | :-: |
> > | **MiniMax-M3** ≤ 512k input tokens Permanent 50% off | ~~\$0.60~~ \$0.30 | ~~\$2.40~~ \$1.20 | ~~\$0.12~~ \$0.06 |
> > | **MiniMax-M3** > 512k input tokens\* Permanent 50% off | ~~\$1.20~~ \$0.60 | ~~\$4.80~~ \$2.40 | ~~\$0.24~~ \$0.12 |
>
> > [tab] Priority\*
> >
> > | **Model** | **Input** \$ / M tokens | **Output** \$ / M tokens | **Prompt caching Read** \$ / M tokens |
> > | :- | :-: | :-: | :-: |
> > | **MiniMax-M3** ≤ 512k input tokens Permanent 50% off | ~~\$0.90~~ \$0.45 | ~~\$3.60~~ \$1.80 | ~~\$0.18~~ \$0.09 |
> > | **MiniMax-M3** > 512k input tokens Permanent 50% off | ~~\$1.80~~ \$0.90 | ~~\$7.20~~ \$3.60 | ~~\$0.36~~ \$0.18 |
> >
> > \* Priority provides priority admission for faster response times and improved request reliability. Set `service_tier` to `priority` to enable it. Pricing is 1.5x standard.

## Video

### Context-IR

| **Model / API** | **Input Price** per M tokens | **Output Price** per M tokens |
| :- | -: | -: |
| MiniMax-H3-Context-IR | \$0.90 | \$3.60 |
