"""Regime models: Gaussian HMM with causal filtering, and 1-D Wasserstein k-means."""
from __future__ import annotations

import numpy as np
from hmmlearn.hmm import GaussianHMM
from scipy.stats import multivariate_normal
from sklearn.cluster import KMeans


# ---------- HMM ----------

def fit_hmm(x_train: np.ndarray, k: int, seeds=range(8), **hmm_kwargs) -> GaussianHMM:
    """EM is seed-sensitive; keep the fit with the best training log-likelihood.
    States are relabelled 0..k-1 by increasing variance of the first feature.
    hmm_kwargs go to GaussianHMM. When many observations are exactly equal (zero returns on
    1-second bars), pass covars_prior / covars_weight: a prior on each state's covariance that
    keeps EM from spending a state on that point mass (hmmlearn's min_covar does not stop it)."""
    best = None
    for s in seeds:
        m = GaussianHMM(k, covariance_type="full", n_iter=500, random_state=s,
                        **hmm_kwargs).fit(x_train)
        ll = m.score(x_train)
        if best is None or ll > best[0]:
            best = (ll, m)
    m = best[1]
    order = np.argsort(m.covars_[:, 0, 0])
    m.startprob_, m.transmat_ = m.startprob_[order], m.transmat_[order][:, order]
    m.means_, m.covars_ = m.means_[order], m.covars_[order]
    return m


def hmm_filter(m: GaussianHMM, x: np.ndarray) -> np.ndarray:
    """P(state_t | x_1..x_t): the forward algorithm only, so no future data is used.
    (hmmlearn's predict / predict_proba are *smoothed* and look ahead.)"""
    logb = np.column_stack([multivariate_normal(m.means_[j], m.covars_[j]).logpdf(x)
                            for j in range(m.n_components)])
    out = np.zeros_like(logb)
    a = m.startprob_.copy()
    for t in range(len(x)):
        if t:
            a = a @ m.transmat_
        a = a * np.exp(logb[t] - logb[t].max())
        a /= a.sum()
        out[t] = a
    return out


# ---------- Wasserstein k-means (1-D) ----------
# For two empirical distributions with the same number n of samples on the real line,
#   W2(mu, nu)^2 = (1/n) * sum_i (x_(i) - y_(i))^2,
# with x_(i), y_(i) the sorted samples (the quantile functions). The W2 barycenter is the
# average of the sorted samples. So Wasserstein k-means is exactly ordinary k-means
# on sorted windows. Horvath et al. (2021) use W1 with median barycenters; W2 is the
# closely related, simpler variant.

def sorted_windows(r: np.ndarray, n: int) -> np.ndarray:
    """Row t = sorted returns r[t-n+1 .. t] (trailing, causal)."""
    from numpy.lib.stride_tricks import sliding_window_view
    return np.sort(sliding_window_view(r, n), axis=1)


def moments(w: np.ndarray) -> np.ndarray:
    """Baseline from the paper: describe each window by its first four moments."""
    mu, sd = w.mean(1), w.std(1) + 1e-12
    z = (w - mu[:, None]) / sd[:, None]
    return np.column_stack([mu, sd, (z ** 3).mean(1), (z ** 4).mean(1)])


def kmeans_fit_predict(train: np.ndarray, allx: np.ndarray, k: int, sort_key=None):
    km = KMeans(k, n_init=20, random_state=0).fit(train)
    lab = km.predict(allx)
    if sort_key is not None:  # relabel by a per-cluster statistic (e.g. vol) for readability
        order = np.argsort([sort_key[lab == j].mean() for j in range(k)])
        lab = np.argsort(order)[lab]
    return lab
