"""Plot observed handover completion and UDP loss by experimental arm."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


LABELS = {
    "stock_a3": "Stock A3",
    "verified_overlay": "Verified overlay",
    "missing_credential": "Missing credential",
    "invalid_credential": "Invalid credential",
    "high_risk_fixture": "High-risk fixture",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("provide a fresh output filename")
    arms = json.loads(args.summary.read_text(encoding="utf-8"))["arms"]
    labels = list(LABELS.values())
    observations = [arms[name] for name in LABELS]
    counts = [arm["handover_completions"] for arm in observations]
    runs = [arm["runs"] for arm in observations]
    losses = [arm["metrics"]["udp_loss_fraction"] for arm in observations]
    positions = range(len(labels))
    colors = ["#2B5D83", "#007C77", "#A25437", "#A25437", "#756099"]

    figure, (left, right) = plt.subplots(1, 2, figsize=(9.2, 3.8), layout="constrained")
    left.barh(positions, [count / n for count, n in zip(counts, runs)], color=colors, height=0.57)
    for position, count, n in zip(positions, counts, runs):
        left.text(count / n + 0.025, position, f"{count}/{n}", va="center", fontsize=9)
    left.set(yticks=list(positions), yticklabels=labels, xlim=(0, 1.19),
             xlabel="Fraction of runs", title="Completed handovers")
    left.invert_yaxis()

    right.barh(
        positions, [100 * loss["mean"] for loss in losses],
        xerr=[100 * loss["sample_sd"] for loss in losses], capsize=3,
        color=colors, height=0.57,
    )
    right.set(yticks=list(positions), yticklabels=labels, xlabel="Packet loss (%)",
              title="UDP loss (mean ± sample SD)")
    right.invert_yaxis()
    right.set_xlim(left=0)
    for axis in (left, right):
        axis.set_axisbelow(True)
        axis.grid(axis="x", alpha=0.25)
        axis.spines[["top", "right"]].set_visible(False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output, dpi=220)


if __name__ == "__main__":
    main()
