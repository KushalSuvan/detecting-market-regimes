"""Contrastive time-series encoder.

Two views of a market window count as a positive pair when they are
  (a) the same window under light augmentation, and
  (b) shifted a few days in time (regimes persist, so neighbours should embed close).
Every other window in the batch is a negative (NT-Xent / SimCLR loss).
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class ResBlock(nn.Module):
    def __init__(self, d, dilation):
        super().__init__()
        self.conv1 = nn.Conv1d(d, d, 3, padding=dilation, dilation=dilation)
        self.conv2 = nn.Conv1d(d, d, 3, padding=dilation, dilation=dilation)
        self.norm = nn.GroupNorm(8, d)

    def forward(self, x):
        h = F.gelu(self.conv1(x))
        h = self.conv2(h)
        return F.gelu(self.norm(x + h))


class WindowEncoder(nn.Module):
    """(B, T, C) -> (B, emb). Dilated residual conv stack, then max+mean pooling."""

    def __init__(self, c_in, d=64, emb=32, n_blocks=5):
        super().__init__()
        self.inp = nn.Conv1d(c_in, d, 1)
        self.blocks = nn.Sequential(*[ResBlock(d, 2 ** i) for i in range(n_blocks)])
        self.out = nn.Linear(2 * d, emb)
        # projection head is used only for the loss; downstream uses `out`
        self.proj = nn.Sequential(nn.Linear(emb, emb), nn.GELU(), nn.Linear(emb, emb))

    def embed(self, x):
        h = self.blocks(self.inp(x.transpose(1, 2)))
        h = torch.cat([h.max(-1).values, h.mean(-1)], dim=-1)
        return self.out(h)

    def forward(self, x):
        return self.proj(self.embed(x))


def augment(x, jitter=0.05, scale=0.1, crop=0.85):
    """Mild augmentations. Scale is kept small on purpose: volatility level IS regime info."""
    B, T, C = x.shape
    x = x * (1 + scale * torch.randn(B, 1, C, device=x.device))
    x = x + jitter * torch.randn_like(x)
    # random crop, resized back to T
    L = int(T * crop)
    start = torch.randint(0, T - L + 1, (1,)).item()
    x = x[:, start:start + L].transpose(1, 2)
    x = F.interpolate(x, size=T, mode="linear", align_corners=False).transpose(1, 2)
    return x


def nt_xent(z1, z2, tau=0.1):
    z = F.normalize(torch.cat([z1, z2]), dim=1)
    sim = z @ z.T / tau
    n = z1.shape[0]
    sim.fill_diagonal_(-1e9)
    target = torch.cat([torch.arange(n, 2 * n), torch.arange(0, n)]).to(z.device)
    return F.cross_entropy(sim, target)


def train_encoder(X: np.ndarray, epochs=60, batch=256, lr=2e-3, max_shift=5, emb=32,
                  device=None, seed=0, verbose=True):
    """X: (N, T, C) standardized windows in time order. Returns (model, loss history)."""
    torch.manual_seed(seed)
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    Xt = torch.tensor(X, device=device)
    N = len(Xt)
    model = WindowEncoder(X.shape[2], emb=emb).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    hist = []
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(N, device=device)
        tot = 0.0
        for i in range(0, N - batch + 1, batch):
            idx = perm[i:i + batch]
            shift = torch.randint(-max_shift, max_shift + 1, idx.shape, device=device)
            idx2 = (idx + shift).clamp(0, N - 1)  # temporal-neighbour positive
            loss = nt_xent(model(augment(Xt[idx])), model(augment(Xt[idx2])))
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item()
        sched.step()
        hist.append(tot / max(1, N // batch))
        if verbose and (ep % 10 == 0 or ep == epochs - 1):
            print(f"epoch {ep:3d}  loss {hist[-1]:.3f}")
    return model, hist


@torch.no_grad()
def embed(model, X: np.ndarray, batch=1024) -> np.ndarray:
    model.eval()
    dev = next(model.parameters()).device
    out = [model.embed(torch.tensor(X[i:i + batch], device=dev)).cpu() for i in range(0, len(X), batch)]
    return torch.cat(out).numpy()
