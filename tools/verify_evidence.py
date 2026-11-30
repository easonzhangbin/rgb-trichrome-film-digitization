"""Recompute the report's claims from the published measurement summaries."""

import csv
import json
from pathlib import Path
from statistics import median


DATA = Path(__file__).resolve().parents[1] / "data"
CHANNELS = ("r", "g", "b")
TARGET = 1.0


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pwm(row):
    return tuple(int(row[f"pwm_{channel}"]) for channel in CHANNELS)


def error(row):
    return float(row["max_relative_deviation_pct"])


def score(values):
    return ", ".join(f"{value:.4f}%" for value in values)


def check_conditions(rows, shutter, settle=""):
    for row in rows:
        check(
            int(row["iso"]) == 100
            and float(row["aperture"]) == 8
            and abs(float(row["shutter_seconds"]) - shutter) < 1e-9
            and row["extra_settle_seconds"] == settle,
            f"{row['case']}/{row['round']}: unexpected exposure or settle time",
        )


def timing_contrast(rows):
    check_conditions(rows, 1 / 25)
    methods = [row["capture_method"] for row in rows]
    check(
        methods == ["sequential", "fast_rgb", "fast_rgb", "sequential", "sequential", "fast_rgb"],
        "A: unexpected acquisition order",
    )
    check({pwm(row) for row in rows} == {(843, 694, 932)}, "A: PWM mismatch")
    sequential = [row for row in rows if row["capture_method"] == "sequential"]
    fast = [row for row in rows if row["capture_method"] == "fast_rgb"]
    slow_time, fast_time = [median(float(row["round_seconds"]) for row in group)
                            for group in (sequential, fast)]
    slow_analysis, fast_analysis = [
        median(float(row["last_raw_to_result_seconds"]) for row in group)
        for group in (sequential, fast)
    ]
    passes = sum(error(row) <= TARGET for row in fast)
    check(passes == 1, "A: expected one fast repeat at or below target")
    print(f"A  Round median {slow_time:.4f} → {fast_time:.4f} s "
          f"({100 * (1 - fast_time / slow_time):.1f}% shorter); "
          f"last RAW to result {slow_analysis:.4f} → {fast_analysis:.4f} s; "
          f"fast passes {passes}/{len(fast)}")


def same_pwm_verification(passing, diagnostic):
    check_conditions(passing + diagnostic, 1 / 20, "0.24")
    check({pwm(row) for row in passing + diagnostic} == {(843, 694, 932)}, "B/C: PWM mismatch")
    check([row["phase"] for row in passing] == ["tuning", "verification", "verification", "verification"],
          "B: expected a tuning round and three fresh verification rounds")
    check([row["phase"] for row in diagnostic] == ["diagnostic"] * 3,
          "C: expected three diagnostic rounds")
    check(all(error(row) <= TARGET for row in passing), "B: target missed")
    over = sum(error(row) > TARGET for row in diagnostic)
    check(over == 2, "C: expected two diagnostic repeats above target")
    print(f"B  Tuning {score([error(passing[0])])}; same-PWM confirmation {score(map(error, passing[1:]))}")
    print(f"C  Diagnostic {score(map(error, diagnostic))}; above target {over}/{len(diagnostic)}")


def tuning_trajectory(rows):
    check_conditions(rows, 1 / 30)
    check(len(rows) == 5 and all(error(row) > TARGET for row in rows[:-1])
          and error(rows[-1]) <= TARGET, "D: expected first pass in round five")
    print(f"D  {len(rows)} rounds; error {score(map(error, (rows[0], rows[-1])))}; "
          f"PWM {pwm(rows[0])} → {pwm(rows[-1])}")


def roi_replay(row):
    with (DATA / "replay.json").open(encoding="utf-8") as stream:
        replay = json.load(stream)
    check_conditions([row], 1 / 20, "0.24")
    check(replay["experiment"] == row["case"]
          and abs(replay["max_relative_deviation_pct"] - error(row)) < 1e-9, "E: replay row mismatch")
    full = tuple(replay["full_frame_clipped_sites_rgb"])
    selected = tuple(replay["selected_roi_clipped_sites_rgb"])
    peaks = tuple(replay["selected_roi_peak_rgb"])
    check(len(full) == len(selected) == len(peaks) == 3 and all(count > 0 for count in full),
          "E: expected three full-frame clipping counts")
    selected_safe = all(0 < peak < 0.998 for peak in peaks) and selected == (0, 0, 0)
    check(selected_safe and replay["rebased_exposure_safe"] is selected_safe,
          "E: selected ROI exposure check failed")
    check(error(row) > TARGET and replay["precision_passed"] is False,
          "E: expected a usable ROI measurement above target")
    print(f"E  Clipped sites full frame {full}, selected ROI {selected}; "
          f"ROI exposure safe; error {score([error(row)])}")


def mixed_light(rows):
    with (DATA / "mixed-light.json").open(encoding="utf-8") as stream:
        mixed = json.load(stream)
    check_conditions(rows, 1 / 20)
    check(len(rows) == 2 and mixed["experiment"] == rows[-1]["case"]
          and abs(mixed["source_sequential_error_pct"] - error(rows[-1])) < 1e-9
          and error(rows[0]) > TARGET >= error(rows[-1]), "F: separate RGB measurements mismatch")
    before, after = mixed["mixed_before_error_pct"], mixed["mixed_after_error_pct"]
    check(before > after > TARGET, "F: expected mixed-light improvement with residual error")
    print(f"F  Separate RGB {score([error(rows[-1])])}; "
          f"mixed-light {score([before])} → {score([after])}")


def main():
    cases = {case: [] for case in "ABCDEF"}
    with (DATA / "rounds.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            rounds = cases[row["case"]]
            check(int(row["round"]) == len(rounds) + 1, f"{row['case']}: round out of order")
            check(0 <= error(row) and all(1 <= count <= 1599 for count in pwm(row)),
                  f"{row['case']}/{row['round']}: invalid measurement or PWM")
            rounds.append(row)
    timing_contrast(cases["A"])
    same_pwm_verification(cases["B"], cases["C"])
    tuning_trajectory(cases["D"])
    replay, = cases["E"]
    roi_replay(replay)
    mixed_light(cases["F"])
    print("All published summaries reconcile. Original RAW and timing events are outside this verification.")


if __name__ == "__main__":
    main()
