# ssir: small experiments on market regimes, memory, and encoders

Four short notebooks. Each one tests **one falsifiable hypothesis** against the **same strong baseline** and the same honest test.

## The common test

- **Target:** log realized SPY volatility over the next 21 trading days. Volatility clusters, so it *is* forecastable
  and "regime" information should show up here first. Returns are used only as a placebo.
- **Baseline to beat:** HAR (Corsi 2009; realized vol over 1w / 1m / 1q) **plus log VIX**. VIX alone lifts HAR's
  out-of-sample R² from 0.34 to 0.48, so the options market already prices a lot of "regime".
- **Split:** fit on 2007–2015 (includes the GFC), test on 2016–2026 (includes 2018, 2020, 2022, 2025),
  with an h-day purge gap at the boundary.
- **Scoring:** OOS R² vs. a point-in-time expanding mean (Campbell & Thompson 2008), plus Diebold–Mariano tests
  with Newey–West errors, because overlapping 21-day targets give autocorrelated errors.
- **No look-ahead:** HMM probabilities are *filtered* (forward algorithm, not Viterbi/smoothing). An analog memory
  at date t only sees days whose 21-day outcome finished before t.
- **Sanity checks first:** methods that claim to find regimes are first run on synthetic data with known planted regimes (`ssir/data.py`).

## Results

| # | Hypothesis | Grounding | Result |
|---|---|---|---|
| 01 | A 2-state HMM's P(turbulent) adds to HAR+VIX | Hamilton 1989; Ang & Bekaert 2002 | **Falsified.** Finds planted crises (AUC 0.97) and gives interpretable regimes, but adds nothing once VIX is in (Δ R² −0.002) |
| 02 | Return-distribution *shape* (Wasserstein k-means) adds information | Horvath, Issa & Muguruza 2021 | **Mostly falsified.** Beats moment k-means on synthetic (ARI 0.50 vs 0.17); on real data shape adds +0.005 R², not significant after multiple-testing correction |
| 03 | Analog memory (kNN over past states) adds information | Lorenz 1969; Fernández-Rodríguez et al. 1999; Khanna et al. 2025 | **Falsified, and it hurts** (DM t = −2.1). Placebo on returns: R² +2.0%, p = 0.041, a lead to follow up |
| 04 | A contrastive encoder on raw cross-asset windows finds what hand features miss | TNC (Tonekaboni 2021), TS2Vec (Yue 2022) | **Falsified** at this data size. Probes recover only part of vol; embedding features hurt slightly |

**Overall:** for next-month volatility, HAR+VIX is a wall that regime labels, distribution shape, analog retrieval,
and learned embeddings don't climb. Each regime method does *describe* something real (sanity checks pass,
clusters are interpretable). The forward-looking part of that is already in VIX.

## Grounded next steps (if continuing)

1. **Change the target to something VIX doesn't price.** Next-month *stock/bond correlation* is a good candidate: it flipped sign in 2022,
   inflation vs. deflation regimes are about exactly that, and VIX says nothing about it. Same harness, new `y`.
2. **Follow up the return placebo properly.** Test "higher returns after stressed states" on an independent sample
   (pre-2007 SPY/VIX only, which is available) before believing it.
3. **More data for the encoder:** many assets or intraday bars, so contrastive learning has more than about 30 independent quarters.

## Layout

```
ssir/features.py   one feature frame (state features + forward targets)
ssir/evaluate.py   OOS fit / R² / Diebold–Mariano with Newey–West
ssir/regimes.py    HMM fit + causal filter; 1-D Wasserstein k-means (= k-means on sorted windows)
ssir/memory.py     point-in-time kNN analog forecaster
ssir/encoder.py    dilated-conv encoder, NT-Xent with temporal-neighbour positives
ssir/data.py       Yahoo download (cached) + synthetic regime-switching market
notebooks/01–04    one hypothesis each
```

Run: `uv run jupyter lab` (torch is the CPU build; the whole thing runs on a laptop CPU, with notebook 04 taking about 5 minutes).
