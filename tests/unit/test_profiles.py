"""Tests for domain profiles and core-unmodified cross-domain transfer (U-01..U-07, E5)."""

from __future__ import annotations

import pytest

from tsi.bootstrap.wiring import make_runner, make_simulator
from tsi.modules.detection.candidates import (
    ModeConditionedRelationDetector,
    ModeRelationConfig,
    fit_mode_references,
)
from tsi.modules.evaluation.contracts import ExperimentSettings
from tsi.modules.profiles import (
    ALL_PROFILES,
    AUTOMOTIVE_PROFILE,
    GENERIC_PROFILE,
    IT_INFRA_PROFILE,
    SMART_CITY_PROFILE,
    DomainProfile,
)

SIM = make_simulator()
RUNNER = make_runner()
SETTINGS = ExperimentSettings()


class TestDomainProfiles:
    @pytest.mark.parametrize("profile", ALL_PROFILES, ids=lambda p: p.name)
    def test_profile_builds_valid_clean_and_faulty_scenarios(self, profile: DomainProfile) -> None:
        assert profile.build_c0 is not None
        assert profile.build_c1 is not None
        assert profile.build_s2 is not None
        assert profile.build_s3a is not None
        c0 = SIM.generate(profile.build_c0(901))
        s2 = SIM.generate(profile.build_s2(701))
        s3a = SIM.generate(profile.build_s3a(701))
        assert c0.observations.n_channels == profile.n_entities + 1
        assert s2.observations.n_channels == profile.n_entities + 1
        assert s3a.observations.n_channels == profile.n_entities + 1
        assert profile.validate_batch(s2.observations) == []

    def test_plausibility_validator_flags_out_of_range_values(self) -> None:
        spec = SMART_CITY_PROFILE.build_s2(701)  # type: ignore[misc]
        run = SIM.generate(spec)
        strict_profile = DomainProfile(
            name="tight",
            entity_kind="sensor",
            context_label="ctx",
            step_seconds=60,
            n_entities=10,
            autocorrelation=0.7,
            seasonal_amplitude=0.5,
            seasonal_period_steps=288,
            base_rho=0.8,
            mode1_rho=0.2,
            mean_shift=0.8,
            plausibility_bounds=(-0.01, 0.01),
        )
        assert strict_profile.validate_batch(run.observations)

    def test_same_unmodified_core_runs_across_smart_city_automotive_and_it(self) -> None:
        """Smoke check for RQ2 / E5: zero core changes across three distinct domain profiles."""
        for profile in (GENERIC_PROFILE, SMART_CITY_PROFILE, AUTOMOTIVE_PROFILE, IT_INFRA_PROFILE):
            assert profile.build_c0
            assert profile.build_c1
            assert profile.build_s3a
            fit_runs = [SIM.generate(profile.build_c0(951)), SIM.generate(profile.build_c1(951))]
            ref = fit_mode_references([r.observations for r in fit_runs], fit_runs[0].channels)
            m3_factory = lambda ch, r=ref: ModeConditionedRelationDetector(  # noqa: E731
                ModeRelationConfig(), channels=ch, reference=r
            )
            th = RUNNER.calibrate(
                [profile.build_c0(901), profile.build_c1(901)], [m3_factory], SETTINGS
            )
            res = RUNNER.run_calibrated(profile.build_s3a(701), [m3_factory], th, SETTINGS)
            assert res.results[0].strict.recall is not None
            assert res.results[0].strict.recall >= 0.5, profile.name
