---
title: "Latency Budgets for Local Inference"
subtitle: "Measuring decode throughput, quantization tradeoffs, and memory bandwidth on unified-memory hardware"
eyebrow: "Technical Note"
date: "December 2026"
author: "Next Chapter Research"
organization: "Systems Benchmarking"
contact: "github.com/tranquilo12/next-chapter"
footer: "Latency Budgets for Local Inference"
palette: riso
contents: false
paper: letter
tables: flow
---

## Problem Statement {#problem-statement desc="Frame why memory bandwidth dominates single-stream token decode."}

[Build this paper with `NC_WRITING_STYLE=horizon` for a panoramic Instrument Serif header, or `NC_WRITING_STYLE=index` for a crisp Swiss Instrument Sans opening.]{.aside} Autoregressive decoding reads the full active weight footprint from memory for every generated token. On unified-memory workstations, arithmetic throughput sits largely idle during batch-one generation while memory bandwidth sets a hard ceiling on tokens per second.

Across our synthetic calibration suite, dropping from 16-bit weights to 4-bit group quantization delivered a [2.9× throughput gain (+191 percent)]{.gain} while costing only [0.14 perplexity points (−0.6 percent quality)]{.loss}. Moving below 3 bits crossed the coherence cliff and was [✗ Rejected]{.verdict-fail} despite further bandwidth savings.

::: {.callout title="Summary verdict"}

**4-bit group-64 quantization is [✓ Promoted]{.verdict-pass}** as the default local operating point: it clears the 60 tokens/sec interactive fluency bar while keeping accuracy within 1 percent of the FP16 baseline.

:::

## Benchmark Comparison {#benchmarks desc="Compare throughput, memory footprint, and quality across quantization tiers."}

Every numeric column aligns cleanly on the decimal point using `numeric="2,3,4"`, while semantic spans call out promoted and rejected configurations inline.

| Precision Tier | Footprint (GB) | Decode (tok/s) | Perplexity Delta | Status |
|:---------------|---------------:|---------------:|-----------------:|:-------|
| FP16 baseline | 14.8 | 21.4 | 0.00 | Reference |
| INT8 per-channel | 7.9 | 38.6 | +0.03 | [✓ Promoted]{.verdict-pass} |
| INT4 group-64 | 4.3 | 62.3 | +0.14 | [✓ Promoted]{.verdict-pass} |
| INT3 group-32 | 3.4 | 74.1 | +0.89 | [Caveat: drift]{.caveat} |
| INT2 ultra-low | 2.6 | 85.0 | +4.72 | [✗ Rejected]{.verdict-fail} |

: Single-stream decode benchmarks across five quantization regimes on a 7B parameter model. {#tbl-benchmarks width="full" numeric="2,3,4"}

::: {.callout .caveat title="Measurement conditions"}

All numbers reflect batch size 1 with a 2,048-token prompt cache on a warm runtime. Longer contexts shift pressure from weight reads toward KV-cache bandwidth and require separate KV quantization measurements.

:::

## Engineering Takeaways {#takeaways desc="Translate bandwidth bounds into concrete deployment defaults."}

[Keep prompt prefill and token decode budgets separate: prefill is compute-bound, whereas decode is bandwidth-bound.]{.aside} Optimizing local inference starts with identifying which bound governs the user experience. For interactive coding and writing assistants, time-to-first-token depends on prompt processing speed while perceived smoothness tracks decode bandwidth.

::: {.story-sequence}

1. **Measure effective bandwidth first.** Compare achieved gigabytes per second against hardware peak before tuning kernel launches.
2. **Promote 4-bit weights with FP16 norms.** Retaining high precision on normalization layers and embeddings recovers most lost accuracy at negligible memory cost.
3. **Gate regressions in CI.** Track both latency and quality deltas side by side so speedups never slip past quality floors unnoticed.

:::
