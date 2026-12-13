"""Paired holdout lots. Keep development seeds outside range 1000..1039."""

import csv, json
from pathlib import Path
import numpy as np
from visionpick.cell import run

OUT = Path(__file__).parent / "results"


def save(name, rows):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    lots = []
    picks = []
    for seed in range(1000, 1040):
        for scenario, method in [
            ("Nominal", "best"),
            ("Nominal", "fixed"),
            ("Nominal", "medium"),
            ("Nominal", "direct"),
            ("Severe dimming", "best"),
            ("Dim light", "best"),
            ("Occluded", "best"),
        ]:
            r = run(seed, scenario, method, False)
            setup = dict(seed=seed, scenario=scenario, method=method)
            lots.append(
                dict(
                    **setup,
                    detected=r["detected"],
                    verified=r["passed"],
                    seconds=r["duration"],
                    fault=r["fault"],
                    **r["stats"],
                )
            )
            for p in r["rows"]:
                picks.append(
                    dict(
                        **setup,
                        **{
                            k: p[k]
                            for k in [
                                "tx",
                                "name",
                                "route",
                                "valid",
                                "pick_mm",
                                "pick_deg",
                                "place_mm",
                                "verify_mm",
                            ]
                        },
                    )
                )
    save("lots.csv", lots)
    save("picks.csv", picks)
    info = {}
    for key in sorted({r["scenario"] + " " + r["method"] for r in lots}):
        group = [r for r in lots if r["scenario"] + " " + r["method"] == key]
        full = [r["seconds"] for r in group if r["verified"] == 6]
        info[key] = dict(
            complete=len(full),
            parts=sum(r["verified"] for r in group),
            lot_mean_s=float(np.mean(full)) if full else None,
        )
    paired = {
        m: {
            r["seed"]: r["seconds"]
            for r in lots
            if r["method"] == m and r["scenario"] == "Nominal" and r["verified"] == 6
        }
        for m in ["medium", "best"]
    }
    matched = sorted(paired["medium"].keys() & paired["best"].keys())
    diff = np.array([paired["medium"][i] - paired["best"][i] for i in matched])
    if matched:
        ci = np.percentile(
            np.random.default_rng(291).choice(diff, (5000, len(diff))).mean(1),
            [2.5, 97.5],
        )
        info["paired_seconds_saved"] = dict(
            n=len(diff), mean=float(diff.mean()), ci95=ci.tolist()
        )
    nom = [p for p in picks if p["method"] == "best" and p["scenario"] == "Nominal"]
    for k in ["pick_mm", "pick_deg", "place_mm", "verify_mm"]:
        vals = [p[k] for p in nom]
        info[k] = dict(mean=float(np.mean(vals)), p95=float(np.percentile(vals, 95)))
    (OUT / "summary.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
