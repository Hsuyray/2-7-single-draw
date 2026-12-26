"""
scripts/diagnose_draw_phase.py (draw-phase diagnosis, day83).
"""

from collections import defaultdict
from pathlib import Path

from scripts import diagnose_draw_phase, save_training_checkpoint


def train_tiny(tmp_path: Path) -> tuple[Path, Path]:
    checkpoint = tmp_path / "tiny.chk.gz"
    state = tmp_path / "tiny.state.gz"

    save_training_checkpoint.main(
        [
            "--stack", "20",
            "--max-draw", "2",
            "--abstraction", "bucket",
            "--bet-sizing", "fast",
            "--average-mode", "simple",
            "--draw-action-sampling", "4",
            "--seed", "42",
            "--iterations", "20",
            "--output", str(checkpoint),
            "--state-output", str(state),
        ]
    )

    return checkpoint, state


def test_tables_account_for_every_played_draw_decision(
    tmp_path: Path,
    monkeypatch,
) -> None:
    checkpoint, state = train_tiny(tmp_path)

    # The exact shares take ~30 s; any positive share works here.
    monkeypatch.setattr(
        diagnose_draw_phase,
        "bucket_shares",
        lambda: defaultdict(lambda: 1e-3),
    )

    report = diagnose_draw_phase.main(
        [str(checkpoint), "--state", str(state), "--deals", "200"]
    )

    decisions = report["played_multi_action_draw_decisions"]

    assert decisions > 0

    for rows in report["tables"].values():
        assert abs(sum(row["decision_share"] for row in rows) - 1) < 1e-9
        assert abs(
            sum(row["share_of_near_uniform"] for row in rows) - 1
        ) < 1e-9 or report["near_uniform_rate"] == 0

    breakdown = report["near_uniform_breakdown"]

    assert breakdown["decisions"] == round(
        report["near_uniform_rate"] * decisions
    )
    assert (
        breakdown["no_regret_update"]
        + breakdown["updated_but_current_still_uniform"]
        + breakdown["updated_and_current_moved"]
        == breakdown["decisions"]
    )
