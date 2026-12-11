## Abstract

This project asks whether market regimes, persistent calm and turbulent states, can be detected causally, and whether knowing the regime improves a forecast beyond what the options market already prices. Three components were built in parallel. First, a paper-trading bot whose core property is reconciliation: it treats the exchange, not its own memory, as the source of truth. Second, a data pipeline that captures the Binance order book live, stores it untouched in a bronze layer, and refines it into silver and gold tables with Spark; it ran on an Azure VM under Prometheus monitoring. Third, two regime-detection methods, a hidden Markov model and Wasserstein k-means, each first validated on synthetic data and then tested out of sample against a HAR + VIX baseline for next-month SPY volatility.

Both methods describe real structure: the HMM detects planted crises with AUC 0.97, and Wasserstein clustering recovers planted regimes three times better than clustering on moments. Neither adds significant forecasting power once VIX is included; the changes in out-of-sample R² range from −0.012 to +0.005. The methods also run live in a regime observatory, and a case study of the 3 December 2026 BTC sell-off shows that early alarms are cheap when a detector is noisy. The current research direction, KV bounds, aims at learned regime embeddings by treating masked modelling of a time series as context compaction, an idea imported from language models; a first test in natural language reached an AUROC of 0.67.

{{stats}}

## 1. Introduction

### 1.1 Motivation

Financial markets do not behave the same way all the time. Volatility clusters: long calm stretches alternate with shorter turbulent ones, and a trading rule tuned in one regime behaves differently in the other. A system that could recognise the current regime, using only information available at that moment, could in principle adapt its behaviour. The open question is whether such a regime signal carries information the market has not already priced, most obviously through the VIX volatility index.

Answering that question needs more than a model. It needs trustworthy data and a trustworthy way to act on it. A model trained on a corrupted order book, or a bot that loses track of what it holds after a crash, makes any conclusion about regimes unreliable. The project therefore developed the infrastructure alongside the research.

### 1.2 Problem statement

Detect the current market regime causally, and measure whether the regime adds forecasting power beyond a strong baseline (HAR realized volatility plus VIX). Build the supporting systems so that market data can be captured, replayed and acted on with verifiable correctness.

### 1.3 Objectives

1. Build a trading bot whose state always reconciles with the exchange, so that crashes, retries and partial failures cannot leave it holding something it did not intend.
2. Build a data pipeline that captures the full Binance order book continuously, keeps the raw record untouched, and can rebuild every derived table by replaying it.
3. Implement regime-detection methods, validate each on synthetic data with known regimes, and test each out of sample against the same baseline.
4. Lay the groundwork for learned regime embeddings.
5. Run the methods live on exchange data, with no look-ahead, so their behaviour in real events can be inspected.

### 1.4 Contributions

- A reconciliation design shared by the trader and the pipeline's ingestor: snapshot plus sequenced deltas, explicit gap detection, and re-anchoring on any break.
- A medallion (bronze, silver, gold) lakehouse on PySpark, deployed to Azure by a single `git push`, with Prometheus evidence of continuous operation.
- A common evaluation harness and two falsification experiments, an HMM and Wasserstein k-means, with every fitting and testing step documented.
- KV bounds: a proposal, new to the time-series domain as far as we know, to learn regime embeddings by treating masked-span modelling as context compaction, with a first test in natural language.
- A live regime observatory that runs the same methods on Binance bars and replays any past moment without hindsight.

### 1.5 Structure of this report

Section 2 covers order-book reconciliation and the trader. Section 3 describes the data pipeline. Section 4 presents the data, the evaluation harness, the two regime-detection methods and the KV-bounds research direction, and Section 5 the results. Section 6 covers the live observatory and a case study. Section 7 discusses limitations and future work, and Section 8 concludes.

## 2. Reconciliation and the trader

An order book can only be trusted if every change since a known state has been applied, in order, with none missing. This section describes what the exchange provides, why keeping a correct book is hard, and how both the pipeline's ingestor and the trading bot reconcile their state against the exchange.

### 2.1 What Binance sends

Binance publishes the book through two channels. Over WebSocket, a diff arrives every 100 ms listing only the price levels that changed, with absolute quantities; a quantity of zero removes the level. Each diff carries a range of update IDs, `U` (first) to `u` (final). A real frame from our lake, prices shortened:

```
{
  "e": "depthUpdate",
  "E": 1796826359614,
  "s": "BTCUSDT",
  "U": 104978293192,
  "u": 104978293228,
  "b": [["49515.04", "1.45626"], ["44563.00", "0.00000"]],
  "a": [["49515.05", "0.82038"]]
}
```

Over REST, a snapshot of the whole book (up to 5,000 levels per side) can be requested; it is stamped with a single ID, `lastUpdateId` (for example 104978331166). Diffs carry changes; the snapshot carries state. Everything rests on lining the two up.

### 2.2 System design challenges

| Challenge | Why it matters |
| --- | --- |
| Changes, not state | A diff is meaningless without the book it applies to, so every book must start from a snapshot. |
| Two channels race | The snapshot arrives by REST and the diffs by WebSocket; neither knows when the other was taken. |
| Order is everything | Skipping or reordering one diff makes the book silently wrong from then on. |
| Connections drop | Networks fail, and Binance closes every connection after 24 h; each reconnect is a possible hole. |
| Snapshots are costly | A 5,000-level snapshot costs 250 request weight, so it cannot be refetched on every doubt. |
| Numbers must be exact | Prices arrive as decimal strings; floating point would drift a book apart over millions of updates. |

The first three are correctness problems; the last three are operational.

### 2.3 Fetching a consistent book

The synchronisation procedure, following the exchange's documentation:

1. Open the WebSocket stream and buffer the diffs before requesting anything else.
2. Request a REST snapshot; call its `lastUpdateId` L.
3. Drop every buffered diff with `u` ≤ L: the snapshot already contains it.
4. The first diff applied must satisfy `U` ≤ L + 1 ≤ `u`, so it bridges the snapshot exactly.
5. Every subsequent diff must satisfy `U` = previous `u` + 1: no hole, no overlap.
6. If the chain ever breaks, the book is invalid: discard it, take a fresh snapshot and start again.

{{fig:sync}}

Buffering before the snapshot guarantees that the buffer overlaps the snapshot, so step 4 can always succeed.

### 2.4 How the system reconciles

The procedure is split across the pipeline so that capture never depends on processing.

- **Ingestor (live, always on).** Stores every frame untouched and reads only `U` and `u`. On a gap (`U` ≠ previous `u` + 1) it requests a snapshot at once, and it also takes a snapshot every 10 minutes as a fresh anchor.
- **Silver (batch).** Drops duplicate diffs on (symbol, `U`, `u`), flags every gap with `is_gap`, assigns a `segment_id` to each gap-free stretch, and pins each snapshot to the segment it bridges.
- **Gold (batch).** Rebuilds each segment from its own anchor and emits the best bid and ask every second in exact decimals. A crossed book (bid ≥ ask) is flagged as evidence that reconciliation failed.

> Gaps are data, not secrets. Nothing is silently filled; every hole is recorded, and the book restarts from a snapshot that provably bridges it.

### 2.5 The same pattern on other exchanges

| Exchange | Snapshot | Sequencing | Integrity check | On a break |
| --- | --- | --- | --- | --- |
| Binance | REST, `lastUpdateId` | next `U` = previous `u` + 1 | ID continuity | new snapshot |
| OKX | first WebSocket message | `prevSeqId` = previous `seqId` | CRC32 of top levels | resubscribe |
| Bybit | snapshot on subscribe | update ID `u` increases by 1 | ID continuity | new snapshot |
| Kraken | snapshot on subscribe | ordered updates | CRC32 of top 10 | resubscribe |

Snapshot, sequenced deltas and gap detection are the common shape of exchange book feeds, so the ingestor's contract (store raw, detect, re-anchor) carries over and only the field names change.

### 2.6 The trader: trust the exchange, not memory

The trading bot applies the same principle to its own state. Each hourly cycle runs closed bars → strategy → orders → guards → exchange → verify. The strategy is a moving-average crossover on BTC/USDT 1-hour bars (fast 10, slow 100), run on the Binance testnet.

- **Orders from the real balance.** Every cycle reads balances from the exchange and computes orders from the gap between the actual and target holdings, so after a crash whatever already happened is simply accounted for.
- **Once per bar.** The bar a decision was made on is saved; running the same cycle twice does nothing the second time.
- **Deterministic order IDs.** Client order IDs are derived from strategy, bar time and asset, so a retried order is recognised rather than duplicated.
- **Verify, or halt.** After trading, holdings are checked against the target. If they are off by more than 2% of equity (or twice the exchange minimum, if larger), the bot halts until a human clears it.

Pre-trade guards cap a single order at 50 USDT and a position at 100 USDT, halt on a 10% drawdown from the high-water mark, and refuse signals from bars older than 130 minutes. The behaviour is covered by 25 tests against a fake exchange.

## 3. Data pipeline

The pipeline captures the full Binance spot order book for BTCUSDT and ETHUSDT live, and refines it on a schedule into tables that can always be rebuilt from the raw record. It was developed spec-first: a constitution of rules, seven component specs and six architecture decision records (ADRs).

### 3.1 Architecture

The system has two halves joined by a file contract. Capture must be live, so a small Python ingestor runs continuously and only writes files. Refinement can catch up, so PySpark jobs run every 15 minutes. Metrics from the ingestor and from each job run flow to Prometheus (job results through a Pushgateway) and are shown in Grafana.

{{fig:arch}}

### 3.2 Why Spark, not Flink

Flink is the textbook choice for stream processing, offering true per-event streaming with managed state and lower latency. This project's need is different: capture now, refine later. Spark was chosen (ADR-0001, ADR-0002) because:

- replaying history is just a batch job over bronze;
- PySpark is a first-class Python API, matching the rest of the project;
- the lakehouse formats (Parquet, Delta) are native to it;
- on Azure, managed Flink is no longer available since HDInsight on AKS was retired.

The trade-off accepted is that rebuilding the book, which is sequential and stateful, runs as a grouped pandas function (`applyInPandas`) per (symbol, segment) rather than as event streaming. The ingestor stays outside Spark entirely, so capture never waits on processing.

### 3.3 Bronze, silver, gold

The pipeline follows the Databricks medallion pattern. The reason is specific to market data: an order book that was not captured live cannot be downloaded again.

> Raw is the only truth we can replay. Fixing a bug means changing code and replaying from bronze, never patching data by hand.

| Layer | Role | Contents and rules |
| --- | --- | --- |
| Bronze | Ground truth | Append-only; payload stored byte-for-byte as a string inside an envelope (`schema_version`, `kind`, `ingest_ts`, `run_id`, `conn_id`, `conn_seq`, `symbol`, `http_status`, `payload`); partitioned by hour |
| Silver | Clean and checked | Typed (prices as `DECIMAL(38,18)`); duplicates dropped; `is_gap` and `segment_id` on every diff; snapshots linked to their segment |
| Gold | Ready to use | Best bid and ask with sizes every second, spread in basis points, crossed-book flag |

### 3.4 Storage layout

```
data/
├─ landing/binance_spot/
│    date=2026-12-09/
│      1426_21384f9c.jsonl.gz
├─ bronze/depth/
│    hour=2026-12-09T14/  *.parquet
├─ silver/diffs/          *.parquet
├─ silver/snapshots/      *.parquet
└─ gold/top_of_book_1s/   *.parquet
```

- **Landing.** One gzip file per minute, named by minute and run ID. Files are written as `.part` and renamed when complete, so a reader never sees half a file.
- **Bronze.** Loads whatever is in landing, then deletes it: what is still in landing is what is new, so no streaming checkpoint is needed.
- **Silver and gold.** Plain Parquet, rewritten each run (ADR-0006). Delta Lake is deferred until two jobs share a table.
- **Retention.** In storage-saving mode a rolling window keeps the disk from filling (ADR-0005); on cloud storage everything would be kept.

### 3.5 Deployment on Azure

Deployment is deliberately minimal: `git push` to `main` triggers a GitHub Actions workflow, which rsyncs the repository to the VM (leaving `data/` untouched) and runs `docker compose up`, restarting only changed services. The VM is an Ubuntu B2s (2 vCPU, 4 GB) in Central India: Binance blocks US IP addresses and the Azure for Students subscription restricts regions (ADR-0004), and Spark needs about 2 GB of memory. One script creates the VM, and cloud-init installs Docker on first boot.

| Container | Role |
| --- | --- |
| `ingestor` | captures the book, exposes metrics |
| `lakehouse` | runs bronze → silver → gold every 15 minutes |
| `pushgateway` | receives each job's result |
| `prometheus` | stores metrics for 30 days |
| `grafana` | dashboard on port 3000 |

### 3.6 Operational evidence

Prometheus has scraped the ingestor since 30 November 2026. Over the 9 days to 9 December it recorded 6.97 million order-book frames stored, 99.79% ingestor uptime while the stack was running, and zero sequence gaps. When Binance dropped the WebSocket on 30 November, the ingestor reconnected 1.25 seconds later and resynced from fresh snapshots.

{{fig:grafana}}

## 4. Regime-detection methods

Two regime models were implemented and tested in full: a hidden Markov model and Wasserstein k-means. Each was first required to recover regimes planted in synthetic data, then tested out of sample on real data in the same harness. A third line of work, KV bounds, is the current research direction towards learned regime embeddings (Section 4.5).

### 4.1 Data

Daily closing prices, adjusted for splits and dividends, were downloaded from Yahoo Finance for seven series from 11 April 2007 to 1 December 2026: 4,943 trading days on which every series has a price. The sample starts in April 2007 because HYG only begins trading then.

| Ticker | What it is | Used for |
| --- | --- | --- |
| SPY | S&P 500 ETF | the returns every method sees, and the target |
| VIX | Cboe implied 30-day S&P 500 volatility | the baseline |
| TLT, HYG | long Treasuries; high-yield credit | the synthetic market |
| QQQ, GLD, UUP | Nasdaq-100; gold; US dollar | the synthetic market |

The real-data experiments use only SPY and VIX. One feature table (`ssir/features.py`) is shared by every experiment, and every column is computed from data up to day *t* only, except the target.

| Variable | Definition | Role |
| --- | --- | --- |
| *r* | SPY daily log return, ln(*P*ₜ / *P*ₜ₋₁) | input to both methods |
| lrv_5, lrv_22, lrv_66 | log annualised realized volatility of *r* over the last 5, 22 and 66 days | HAR baseline |
| lvix | log VIX close | baseline |
| *y* | log annualised realized volatility of *r* over the **next** 21 days | target |

After the longest look-back is filled, the table runs from 16 July 2007, 4,877 rows. The synthetic market (`data.synthetic_market`) generates 5,000 days for the same seven series from four planted regimes with known labels: calm bull, choppy, crisis and inflation. The regimes differ in drift, volatility and stock–bond correlation, and switch by a sticky Markov chain.

### 4.2 Evaluation harness

- **Target.** Log realized volatility of SPY over the next 21 trading days. Volatility is forecastable, so if regime information is useful it should show up here first.
- **Baseline.** HAR (Corsi, 2009): the target regressed on realized volatility over the past week, month and quarter, plus log VIX. HAR is the standard backward-looking volatility forecast; VIX is the options market's forward-looking one.
- **Split.** Ordinary least squares fitted on 13 August 2008 to 1 December 2015 (1,839 days) and scored on 4 January 2016 to 30 October 2026 (2,723 days). The last 21 training days are purged, because their targets reach into the test period.
- **Scoring.** Out-of-sample R², measured against an expanding historical-mean forecast. Differences between models are tested with the Diebold–Mariano test using Newey–West standard errors, and corrected for multiple testing.
- **Sanity first.** Each method must recover the regimes planted in synthetic data before it is allowed onto real data.

The regression is

{{math:har}}

where *x* is the candidate method's output (absent in the baseline). HAR alone reaches an out-of-sample R² of 0.335; adding VIX lifts it to 0.477. Every method has the same two-stage shape: build a regime signal from returns, then add it to this regression and ask whether the out-of-sample R² improves. The baseline is deliberately strong: a regime signal only counts if it carries information that past volatility and the option price do not.

### 4.3 Hidden Markov model

**Why.** The Markov-switching model (Hamilton, 1989) is the textbook definition of a regime: the market is in one of a few hidden states, each with its own return distribution, and switches between them with fixed probabilities. Unlike a rolling volatility window, it has persistence built in, so one large day does not flip it, and it reports a probability rather than a hard label. It is the baseline any more elaborate regime method has to beat.

**Model.** Two hidden states, each a normal distribution of daily returns, and a 2 × 2 transition matrix *A* giving the probability of moving from today's state to tomorrow's. The expected stay in state *i* is 1 / (1 − *A*ᵢᵢ).

**Fit.** The input is one number per day: 100 × *r*, the SPY daily log return in percent. The model is fitted on the 2,133 days from 16 July 2007 to 31 December 2015 by expectation–maximisation (Baum–Welch): starting from a guess, each day is given a soft weight for each state, the two normal distributions and the transition matrix are re-estimated from those weights, and the loop repeats until it converges (at most 500 iterations). Because EM can stop in a poor local optimum, it is run from 8 random starts and the fit with the highest training log-likelihood is kept. States are then relabelled so that state 0 has the lower variance, which removes the arbitrary numbering EM produces. The fitted parameters:

| State | Mean daily return | Daily s.d. | Annualised volatility | Stay probability | Typical stay |
| --- | --- | --- | --- | --- | --- |
| Calm | +0.07% | 0.82% | 13% | 0.9914 | 116 trading days |
| Turbulent | −0.14% | 2.47% | 39% | 0.9711 | 35 trading days |

**Filtering.** The library's `predict_proba` is smoothed: it uses the whole sample, including later days, to judge each day, which would leak the future into any forecast test. The turbulence probability is therefore computed with the forward recursion only. Each day the previous belief is carried through the transition matrix, multiplied by how likely today's return is under each state's distribution, and normalised:

{{math:hmm}}

For example, from a belief of 5% turbulent, the prediction step gives 5.7%. A −3% day is 3.7 standard deviations out under the calm distribution (density 0.0004) but only 1.2 under the turbulent one (density 0.083), so after normalising the belief is 92% turbulent. A +0.3% day from the same start gives 2%. The filtered probability is 0.999 on 10 October 2008, 0.006 on 1 June 2017, and 1.000 on both 16 March 2020 and 13 June 2022.

{{fig:hmm}}

### 4.4 Wasserstein k-means

**Why.** A two-state HMM on returns mostly measures the size of moves. Two periods can share the same volatility but differ in shape: steady drift, or a few violent days among quiet ones. Negative skew and fat tails are associated with stress. Horvath, Issa and Muguruza (2021) proposed clustering the whole distribution of returns in each window under the Wasserstein distance, and reported that it beats both the HMM and moment-based clustering on synthetic regime data. This tests whether shape carries information that size does not.

**Windows.** For every day *t*, the 20 returns from *t* − 19 to *t* are sorted from smallest to largest. Sorting discards the order of the days and keeps the month's distribution: position 1 is its worst day and position 20 its best. This gives 4,858 windows, the first ending on 10 August 2007; 2,114 end on or before 31 December 2015 and form the training set.

**Distance.** In one dimension, the 2-Wasserstein distance between two samples of equal size is the Euclidean distance between their sorted values, paired worst with worst and best with best, and the barycentre of a set of windows is the element-wise mean of their sorted values:

{{math:w2}}

Wasserstein-2 k-means is therefore exactly ordinary k-means on sorted windows. This is exact, not an approximation. Horvath et al. used the 1-Wasserstein distance with median barycentres; the 2-Wasserstein form was chosen because it reduces to standard k-means.

**Fit.** k-means with *k* = 3 (20 random starts) is fitted on the training windows only. Every window from 2007 to 2026 is then assigned to its nearest centroid, so the labels are causal. Three variants separate scale from shape:

| Variant | Input to k-means | Captures |
| --- | --- | --- |
| `wk_raw` | sorted returns as they are | scale and shape |
| `wk_shape` | each sorted window minus its mean, divided by its own s.d. | shape only |
| `moment_km` | mean, s.d., skew and kurtosis of each window, standardised | the paper's baseline |

**Clusters.** With raw windows the clusters are volatility levels:

| `wk_raw` cluster | Days | Annualised volatility | Worst day | Median day | Best day |
| --- | --- | --- | --- | --- | --- |
| Calm | 4,019 | 12% | −1.6% | +0.05% | +1.5% |
| Normal | 761 | 29% | −3.8% | −0.1% | +3.6% |
| Wild | 78 | 77% | −9.5% | −1.2% | +9.5% |

With scale removed, the clusters separate shape, at nearly the same raw volatility (0.95–1.06% a day):

| `wk_shape` cluster | Skew | Kurtosis | Worst day (s.d.) | Best day (s.d.) | Share of days |
| --- | --- | --- | --- | --- | --- |
| Left-skewed | −0.73 | 3.9 | −2.60 | +1.71 | 34% |
| Symmetric | −0.12 | 2.2 | −1.90 | +1.74 | 36% |
| Right-skewed | +0.55 | 3.5 | −1.81 | +2.43 | 30% |

{{fig:wk}}

The shape centroids differ almost only at their extremes: the left-skewed cluster is a month with one unusually bad day. Twenty observations make that fragile. The window ending 1 June 2017, nineteen quiet days and one −1.8% day, has a skew of −2.17 and is labelled left-skewed. The shape label changes about 32 times a year, against about 5 for the raw label.

### 4.5 Research direction: KV bounds

**Motivation.** Both methods above are specified by hand: the HMM decides that a regime is a normal distribution, and Wasserstein k-means decides that it is the distribution of a 20-day window. The direction this project is working towards is an encoder-based regime embedding, a representation learned from the data, in which the regime is whatever about the past is needed to predict what comes next.

**From BERT to compaction.** In natural language, general-purpose encoders such as BERT (Devlin et al., 2019) are trained by masked language modelling: part of the input is hidden and the model learns to recover it. Masked modelling has been carried over to time series (for example PatchTST; Nie et al., 2023). The step taken here is to view masking in an autoregressive setting. A return series is autoregressive: each step is generated conditioned on the history. Masking a section of an autoregressive process means removing a span of that history and asking whether what follows can still be predicted. In a transformer language model this operation already exists under another name, context compaction: a span of the context is removed and replaced by a shorter summary, and the model continues from the summary instead. If the continuation is unchanged, the summary holds what mattered about the span. The summary's key–value (KV) cache entries, the state the model actually attends to, are then a compressed representation of the span: an embedding. Applied to market data, the compacted state of a stretch of history is a candidate regime embedding.

**Novelty.** To our knowledge, treating masked-span modelling of a time series as context compaction, and using the compacted KV state as the representation, has not been done in the time-series domain. The idea is imported from compaction and summarisation methods for language models.

**Experiment.** Before building it for time series, the idea was tested where compaction is best understood, in natural language. A context is given to a transformer language model together with a question whose answer depends on one span. That span's KV entries are replaced by the KV entries of a summary of the span, and the experiment asks whether the model can still make the required inference from the replaced KV. The KV bounds compare the summary's keys with the keys of the span they replace: a summary can under-cover the span, losing information a later query needs, or over-cover it.

{{fig:kv}}

**Result.** The KV bounds distinguished cases where the replaced summary KV still supported the required inference from cases where it did not with an AUROC of 0.67: above chance (0.5), but too weak to rely on. The reading is that natural language is the harder domain. A span of text can carry many independent facts, any one of which a later question may need, so no short summary preserves all of them and no simple bound can tell which were kept. A span of returns is far lower-dimensional: Sections 4.3 and 4.4 suggest its predictive content is largely its volatility level and, more weakly, its shape. Compaction should therefore be easier to bound on time series than on language, which is the next experiment.

## 5. Results

Both regime models pass their synthetic sanity checks and describe real structure, but neither adds significant forecasting power over HAR + VIX.

### 5.1 Synthetic sanity checks

- **HMM.** Fitted on the synthetic SPY returns, its filtered turbulence probability detects the planted crisis regime with an AUC of 0.97. The planted inflation regime splits about evenly between the two states. That is expected: it differs mainly in the stock–bond correlation, which a model that sees only stock returns cannot observe.
- **Wasserstein k-means** (*k* = 4, one cluster per planted regime), scored by the adjusted Rand index (1 = perfect recovery, 0 = chance):

| Variant | ARI |
| --- | --- |
| `wk_raw` | 0.495 |
| `moment_km` | 0.165 |
| `wk_shape` | 0.013 |

Clustering the distribution recovers regimes three times better than clustering on moments, reproducing the direction of Horvath et al. The shape-only variant scoring zero is the intended negative control: the planted regimes are Gaussian and differ only in drift and scale, so a method that cannot see scale should find nothing. Had it scored high, it would have been leaking scale.

### 5.2 Out-of-sample forecasts

{{fig:score}}

| Model | OOS R² | Change | Diebold–Mariano *t* | *p* |
| --- | --- | --- | --- | --- |
| HAR | 0.335 | | | |
| HAR + P(turbulent) | 0.371 | +0.036 | 1.63 | 0.10 |
| HAR + VIX (baseline) | 0.477 | | | |
| + P(turbulent) | 0.475 | −0.002 | −0.16 | 0.87 |
| + `wk_raw` clusters | 0.465 | −0.012 | −0.69 | 0.49 |
| + `wk_shape` clusters | 0.482 | +0.005 | 1.05 | 0.29 |
| + `moment_km` clusters | 0.473 | −0.004 | −0.53 | 0.60 |
| + 20-day skew and kurtosis | 0.482 | +0.005 | 1.99 | 0.047 |

Cluster labels enter the regression as two dummy variables, with the first cluster as reference.

### 5.3 Discussion

**HMM.** Its turbulent periods line up with 2008, 2011, 2020 and 2022, and against HAR alone it helps marginally (R² 0.335 to 0.371, *p* = 0.10). With VIX in the regression it adds nothing. The reason is visible in its inputs: volatility clusters, so a two-state model of returns is in effect a smoothed, two-level volatility estimate. Its filtered probability correlates 0.71 to 0.75 with realized volatility and with log VIX, and VIX already prices what it knows about the coming month.

**Wasserstein k-means.** The raw clusters are volatility levels, which HAR measures more precisely, so they slightly worsen the forecast. Removing scale leaves interpretable shape clusters, which add half a point of R². The one nominally significant result, continuous skew and kurtosis at *p* = 0.047, is one of four variants tested against the same baseline; the Bonferroni threshold is 0.05 / 4 = 0.0125, so it does not survive. Twenty daily returns are too few to estimate a distribution's shape: a single day decides it.

> Both hypotheses are falsified cleanly. Regimes describe the market well, but the forward-looking part of what they say is already priced in VIX. That is the reason to move from hand-specified regimes to learned embeddings, and to test KV bounds on time series.

## 6. Live observatory

### 6.1 The regime observatory

The observatory runs the HMM and the Wasserstein shapes on live Binance bars at three resolutions (10 seconds, 1 minute and 1 hour), served from a Python engine to a browser front end.

- **Causal by construction.** Models are refitted only on past data, and a bar receives the same numbers whether it is computed live or in replay; this equivalence is tested. Any past moment can be replayed without hindsight.
- **One representation.** Each bar is described by nine method outputs: the HMM turbulence probability, the distances to the calm, normal and wild shapes, volatility over 10, 60 and 240 bars, the 60-bar return and the 240-bar drawdown. The last five are simple state features of the bar series. All nine are standardised against a fixed reference window and projected onto three principal components, so each bar becomes a point in a state-space map where nearby points mean similar market states. The reference window forms a grey cloud of what normal looked like.
- **Robust to the feed.** The WebSocket reader only queues incoming bars; a separate worker does the computation. This separation was introduced after per-bar model refits blocked the socket long enough for Binance to drop the connection on a keep-alive timeout.

{{fig:obs}}

### 6.2 Case study: the 3 December 2026 BTC sell-off

On 3 December 2026 BTC fell 14.6% from high to low within the window studied. On the observatory's map, the market moved far outside its usual cloud (the first component reached about +4σ at 12:00 UTC). The figure compares when each detector first raised an alarm relative to the first leg of the sell-off (05:00 UTC, BTC 1-minute bars) with how often it raises alarms on ordinary days.

{{fig:race}}

The HMM and the representation jump fired over an hour early, but at 28 and 13.5 alarms a day an early alarm carries little information. Among detectors with a usable alarm rate (about 2 a day), the Wasserstein shape detector fired at the same minute as the simple volatility-ratio baseline, 31 minutes after the first leg: once the noise is controlled, neither regime model saw the move earlier than plain volatility did. This is a single event, so it is a case study, not a statistic.

## 7. Limitations and future work

### 7.1 Limitations

- **Monitoring coverage.** The 99.79% uptime is measured over the time the monitoring stack itself was running. The stack was not running continuously across the 9 days (it was down from 5 to 8 December), and the longest unbroken monitored stretch was 13.5 hours. A longer, unbroken run is needed before claiming multi-week reliability.
- **Retention.** In storage-saving mode the lake keeps only a rolling window, so the captured order book has not yet accumulated into a research dataset.
- **Gold validation.** The rebuilt book is checked with the crossed-book flag, but not yet against later snapshots, which would be a stronger correctness test.
- **Statistical power.** The test period 2016–2026 contains only a handful of independent volatility episodes.
- **KV bounds.** The only test so far is in natural language, and its AUROC of 0.67 is weak. The time-series version has not yet been built.
- **Single event.** The live comparison rests on one sell-off.
- **Trader scope.** The trader runs a single moving-average strategy on the testnet with small position limits; it demonstrates the reconciliation design, not profitability.

### 7.2 Future work

- Feed order-book features from the gold layer (spread, depth, imbalance) into the regime methods, since they are not priced by VIX in the way realized volatility is.
- Gate the trader by regime and backtest it with and without the gate.
- Move the lake to Azure Data Lake Storage Gen2 and keep everything, so captured history grows into a dataset.
- Build KV bounds for time series: train a small autoregressive transformer on returns, compact spans of history into summary KV, measure whether the forecast survives, and test the summary KV as a regime embedding in the same harness.
- Choose targets that VIX does not price directly, such as the stock–bond correlation.

## 8. Conclusion

The project built a trader and an ingestor that trust the exchange rather than their own memory: they reconcile, record gaps and re-anchor. It built a pipeline that can be replayed from an untouched raw record, deployed by a single push and monitored as it ran. On that foundation, two regime-detection methods were fitted and tested with every step documented. Both describe real regimes, and neither forecasts next-month volatility beyond what VIX already prices. That negative result is clean and reproducible. It points future work two ways: towards information the options market does not already price, starting with the order book the pipeline now captures, and towards learned regime embeddings, through KV bounds on time series.

## References

1. Binance. *Spot API: How to manage a local order book correctly.* Binance developer documentation.
2. Hamilton, J. D. (1989). A new approach to the economic analysis of nonstationary time series and the business cycle. *Econometrica*, 57(2), 357–384.
3. Corsi, F. (2009). A simple approximate long-memory model of realized volatility. *Journal of Financial Econometrics*, 7(2), 174–196.
4. Diebold, F. X., & Mariano, R. S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics*, 13(3), 253–263.
5. Newey, W. K., & West, K. D. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. *Econometrica*, 55(3), 703–708.
6. Horvath, B., Issa, Z., & Muguruza, A. (2021). Clustering market regimes using the Wasserstein distance. arXiv:2110.11848.
7. Devlin, J., Chang, M.-W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of deep bidirectional transformers for language understanding. *NAACL 2019*.
8. Nie, Y., Nguyen, N. H., Sinthong, P., & Kalagnanam, J. (2023). A time series is worth 64 words: Long-term forecasting with transformers. *ICLR 2023*.
9. Armbrust, M., et al. (2021). Lakehouse: A new generation of open platforms that unify data warehousing and advanced analytics. *CIDR 2021*.

## Appendix: reproducibility

All code is at [github.com/KushalSuvan/detecting-market-regimes](https://github.com/KushalSuvan/detecting-market-regimes). Data, virtual environments and API keys are not included.

| Component | Repository | Run |
| --- | --- | --- |
| Trader | `trader/` | `uv run python main.py` (testnet); `uv run pytest` (25 tests) |
| Pipeline | `pipeline/` | `docker compose up -d --build`; `git push` deploys to the Azure VM |
| Methods | `ssir/notebooks/` | notebooks 01 (HMM) and 02 (Wasserstein k-means) |
| Observatory | `ssir/ssir/observatory/`, `fe/` | `fe/run.sh`, then open the browser view |

Design decisions for the pipeline are recorded in `pipeline/docs/adr/` (ADR-0001 to ADR-0006), and component specifications in `pipeline/specs/`.
