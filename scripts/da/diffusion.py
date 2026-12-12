"""Conditional pilot using Rozet & Louppe's released SDA modules (CPU)."""

import json, sys, time, resource
from pathlib import Path
import numpy as np
import torch
from sda.score import ScoreNet, VPSDE

out = Path(sys.argv[1])
torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
torch.manual_seed(407)
train = torch.tensor(np.load(out / "train.npy"), dtype=torch.float32)
mu, scale = train.mean(), train.std()
windows = train.unfold(1, 3, 1).transpose(-2, -1).reshape(-1, 3, 40)
net = ScoreNet(
    40, context=201, hidden_features=(192, 192, 192), activation=torch.nn.SiLU
)
sde = VPSDE(net, (40,), eta=0.08)
opt = torch.optim.AdamW(net.parameters(), lr=0.001)
sites = torch.arange(40)
B, N = 128, 32


def context(obs, mask, latest, sigma):
    active = torch.stack([mask, mask, mask * latest], dim=1)
    return torch.cat(
        [
            (((obs - mu) / scale) * active).flatten(1),
            mask,
            mask * latest,
            sigma / scale,
        ],
        1,
    )


start = time.perf_counter()
for i in range(3000):
    batch = windows[torch.randint(len(windows), (B,))]
    mask = (sites % (2 + 2 * torch.randint(2, (B, 1))) == 0).float()
    sigma = 1.5 * (1 + torch.randint(2, (B, 1)))
    obs = batch + torch.randn_like(batch) * sigma[:, :, None]
    ctx = context(obs, mask, torch.randint(2, (B, 1)), sigma)
    loss = sde.loss((batch[:, -1] - mu) / scale, ctx)
    opt.zero_grad()
    loss.backward()
    opt.step()
torch.save(net.state_dict(), out / "weights.pt")
summary = dict(
    trainingSeconds=time.perf_counter() - start,
    seed=407,
    parameters=sum(p.numel() for p in net.parameters()),
    runs={},
)
net.eval()
config = json.loads((out / "config.json").read_text())
for seed in config["test"]:
    for case in config["cases"]:
        key = f"{case}-{seed}"
        # Never read test truth or the held-out observations.
        with np.load(out / f"{key}.npz") as f:
            obs = torch.zeros(520, 40)
            obs[:, f["sites"]] = torch.tensor(f["measurements"]).float()
            mask = torch.zeros(120, 40)
            mask[:, f["sites"]] = 1
            sigma = torch.full((120, 1), float(f["assumed"]))
        obs = obs[398:].unfold(0, 3, 1).transpose(1, 2)
        start = time.perf_counter()
        samples = []
        for latest in (0, 1):
            torch.manual_seed(seed + 3000)  # paired draws for before/after
            ctx = context(obs, mask, latest, sigma).repeat_interleave(N, 0)
            samples.append(
                sde.sample((len(ctx),), c=ctx, steps=24).reshape(120, N, 40) * scale
                + mu
            )
        summary["runs"][key + "-sda"] = dict(
            seconds=time.perf_counter() - start,
            rssMiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        )
        np.savez(
            out / f"{key}-sda.npz",
            prior=samples[0].mean(1).numpy(),
            draws=samples[1].numpy(),
            weights=np.full((120, N), 1 / N),
        )
(out / "pilot.json").write_text(json.dumps(summary))
