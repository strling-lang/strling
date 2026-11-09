from __future__ import annotations

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tooling import production_certification as production
from tooling import storage_capacity as capacity


class CapacityTests(unittest.TestCase):
    def test_native_capacity_requires_no_interop(self) -> None:
        with (
            patch.object(capacity.platform, "system", return_value="Windows"),
            patch.object(
                capacity.shutil, "disk_usage", return_value=SimpleNamespace(free=123)
            ),
            patch.object(capacity, "_run", side_effect=AssertionError("interop")),
        ):
            result = capacity.capacity_snapshot(Path.cwd())
        self.assertEqual(123, result["effective_free_bytes"])

    def probe(self, *, fstype="9p", host_free=12):
        responses = [json.dumps({"filesystems": [{"fstype": fstype}]})]
        if fstype == "9p":
            responses.append("D:\\project's $(literal) path")
        responses.append(
            json.dumps(
                {
                    "free_bytes": host_free,
                    "backing_path": "D:\\WSL\\Ubuntu\\ext4.vhdx",
                    "volume": "D:\\",
                }
            )
        )
        return patch.object(capacity, "_run", side_effect=responses)

    @patch.object(capacity.platform, "system", return_value="Linux")
    @patch.object(capacity.platform, "release", return_value="5.15-microsoft-WSL2")
    @patch.object(
        capacity.shutil, "disk_usage", return_value=SimpleNamespace(free=1000)
    )
    def test_drvfs_checks_host_and_passes_paths_as_data(self, *_mocks) -> None:
        with self.probe() as run:
            result = capacity.capacity_snapshot(Path.cwd())
        self.assertEqual(12, result["effective_free_bytes"])
        self.assertEqual(capacity.HOST_PROBE, run.call_args.args[0][-1])
        env = run.call_args.kwargs["env"]
        self.assertIn("$(literal)", env["STRLING_CAPACITY_WINDOWS_PATH"])
        self.assertIn("STRLING_CAPACITY_WINDOWS_PATH", env["WSLENV"])

    @patch.object(capacity.platform, "system", return_value="Linux")
    @patch.object(capacity.platform, "release", return_value="microsoft")
    @patch.object(capacity.shutil, "disk_usage", return_value=SimpleNamespace(free=5))
    @patch.dict("os.environ", {"WSL_DISTRO_NAME": "Ubuntu"})
    def test_native_ext4_uses_registration_and_minimum_capacity(self, *_mocks) -> None:
        with (
            self.probe(fstype="ext4", host_free=100) as run,
            patch.object(Path, "stat", return_value=SimpleNamespace(st_dev=1)),
        ):
            # resolve is mocked separately because it otherwise uses the fake stat.
            with patch.object(Path, "resolve", return_value=Path("/workspace")):
                result = capacity.capacity_snapshot(Path("/workspace"))
        self.assertEqual(5, result["effective_free_bytes"])
        env = run.call_args.kwargs["env"]
        self.assertEqual("Ubuntu", env["STRLING_CAPACITY_DISTRO"])
        self.assertNotIn("STRLING_CAPACITY_WINDOWS_PATH", env)

    @patch.object(capacity.platform, "system", return_value="Linux")
    @patch.object(capacity.platform, "release", return_value="microsoft")
    @patch.object(
        capacity.shutil, "disk_usage", return_value=SimpleNamespace(free=1000)
    )
    def test_unknown_backing_or_malformed_host_fails_closed(self, *_mocks) -> None:
        for fstype, free in (("overlay", 12), ("9p", -1), ("9p", "100")):
            with (
                self.subTest(fstype=fstype, free=free),
                self.probe(fstype=fstype, host_free=free),
            ):
                with self.assertRaises(capacity.CapacityProbeError):
                    capacity.capacity_snapshot(Path.cwd())

    def test_host_shortfall_rejects_admission_and_stage_boundary(self) -> None:
        snapshot = {
            "guest_free_bytes": 500 * production.GIB,
            "physical_free_bytes": 8 * production.GIB,
            "effective_free_bytes": 8 * production.GIB,
        }
        contract = production.load_capacity_contract()
        with (
            patch.object(production, "capacity_snapshot", return_value=snapshot),
            patch.object(
                production.shutil,
                "disk_usage",
                return_value=SimpleNamespace(free=500 * production.GIB),
            ),
        ):
            self.assertEqual(
                "failed", production.available_capacity(Path.cwd(), contract)["status"]
            )
            with self.assertRaisesRegex(
                production.ProductionCertificationError, "backing"
            ):
                production.require_runtime_capacity_reserve(
                    contract=contract, root=Path.cwd()
                )

    def test_probe_error_blocks_admission(self) -> None:
        with patch.object(
            production,
            "capacity_snapshot",
            side_effect=capacity.CapacityProbeError("unknown"),
        ):
            with self.assertRaisesRegex(
                production.ProductionCertificationError, "unknown"
            ):
                production.available_capacity(
                    Path.cwd(), production.load_capacity_contract()
                )

    def test_stage_checks_before_and_after_command(self) -> None:
        with (
            patch.object(production, "require_runtime_capacity_reserve") as reserve,
            patch.object(production, "run_live") as run,
        ):
            production.run_capacity_checked(["example"], cwd=Path.cwd(), contract={})
        self.assertEqual(2, reserve.call_count)
        run.assert_called_once()

    @patch.dict("os.environ", {"CARGO_INCREMENTAL": "1"})
    def test_no_reuse_runs_have_zero_optional_incremental_budget(self) -> None:
        env = production.build_certification_environment()
        self.assertEqual("0", env["CARGO_INCREMENTAL"])
        self.assertEqual("1", env["STRLING_CERTIFICATION_NO_REUSE"])
