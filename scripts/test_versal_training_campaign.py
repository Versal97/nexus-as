from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from versal_training_campaign import campaign_config, load_or_create_state, parse_args, run_campaign


def valid_dataset(path: Path) -> None:
    rows = [
        {"messages": [
            {"role": "user", "content": f"Question {index}?"},
            {"role": "assistant", "content": f"Answer {index}."},
        ]}
        for index in range(10)
    ]
    path.write_text("".join(json.dumps(row) + "\\n" for row in rows), encoding="utf-8")


class CampaignTests(unittest.TestCase):
    def test_bounds_reject_unbounded_cycles(self):
        with self.assertRaises(SystemExit):
            parse_args(["--dataset", "x", "--base-model", "m", "--output-root", "out",
                        "--max-cycles", "1000000"])

    def test_state_resume_requires_identical_configuration(self):
        args = parse_args(["--dataset", "x", "--base-model", "m", "--output-root", "out"])
        config = campaign_config(args, ["/tmp/x"])
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "campaign-state.json"
            state = load_or_create_state(state_path, config)
            state_path.write_text(json.dumps(state), encoding="utf-8")
            self.assertEqual(load_or_create_state(state_path, config)["status"], "ready")
            changed = dict(config, epochs=2.0)
            with self.assertRaises(ValueError):
                load_or_create_state(state_path, changed)

    def test_dry_run_validates_dataset_without_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "data.jsonl"
            valid_dataset(dataset)
            args = parse_args(["--dataset", str(dataset), "--base-model", "m",
                               "--output-root", str(Path(tmp) / "campaign"), "--dry-run"])
            with patch("versal_training_campaign.subprocess.run") as run:
                self.assertEqual(run_campaign(args), 0)
                run.assert_not_called()
            self.assertFalse((Path(tmp) / "campaign" / "campaign-state.json").exists())

    def test_dry_run_rejects_unvalidated_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "bad.jsonl"
            dataset.write_text('{"messages":[]}\\n', encoding="utf-8")
            args = parse_args(["--dataset", str(dataset), "--base-model", "m",
                               "--output-root", str(Path(tmp) / "campaign"), "--dry-run"])
            with self.assertRaises(ValueError):
                run_campaign(args)

    def test_lock_prevents_concurrent_campaigns(self):
        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "data.jsonl"
            valid_dataset(dataset)
            root = Path(tmp) / "campaign"
            root.mkdir()
            (root / ".campaign.lock").write_text("locked")
            args = parse_args(["--dataset", str(dataset), "--base-model", "m",
                               "--output-root", str(root), "--dry-run"])
            with self.assertRaises(RuntimeError):
                run_campaign(args)


if __name__ == "__main__":
    unittest.main()
