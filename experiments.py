"""Schedulability and tightness against bus load. Writes results/."""
import json
import random
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from can import frame_bits, random_set, response_time, simulate, worst_case_bits

rng = random.Random(10)
loads = [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95]
rows = []
for load in loads:
    ok, ratios = 0, []
    for trial in range(300):
        messages = random_set(rng, 20, load)
        bounds = [response_time(messages, m) for m in messages]
        good = all(r is not None and r <= m.period for r, m in zip(bounds, messages))
        ok += good
        if trial < 60 and good:
            low = messages[-1].identifier
            seen = simulate(messages, 10 * messages[-1].period, first=low)
            ratios += [seen[m.identifier] / r for m, r in zip(messages, bounds)]
    rows.append({"load": load, "schedulable_percent": 100 * ok / 300,
                 "observed_over_bound": sum(ratios) / len(ratios) if ratios else None})
    print(rows[-1], flush=True)
lengths = [len(frame_bits(rng.randrange(2048), [rng.randrange(256) for _ in range(8)])) for _ in range(20000)]
frames = {"mean": sum(lengths) / len(lengths), "max_seen": max(lengths), "bound": worst_case_bits(8)}
print(frames)
out = Path("results")
out.mkdir(exist_ok=True)
(out / "results.json").write_text(json.dumps({"rows": rows, "frames": frames}, indent=1))
fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
ax[0].plot(loads, [r["schedulable_percent"] for r in rows], "o-")
ax[0].set(xlabel="Bus load", ylabel="Schedulable message sets (%)")
ax[1].hist(lengths, bins=range(min(lengths), 137))
ax[1].axvline(135, color="red", ls="--", label="analytical bound")
ax[1].set(xlabel="Frame length, 8 data bytes (bits)", ylabel="Frames")
ax[1].legend()
for a in ax:
    a.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(out / "can.png", dpi=160)
