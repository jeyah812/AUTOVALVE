"""
AutoValue v2 - Regression Benchmark Suite
File: AutoValue_v2/05_backend/tests/test_regression_benchmark.py
"""

from __future__ import annotations
import pytest
from pricing_service import PricingService


class TestRegressionBenchmark:
    """
    Executes regression benchmarks against authentic model baseline.
    Ensures zero price drift across all 8 representative vehicle benchmarks.
    """

    def test_benchmark_dataset_loaded(self, regression_baseline_data):
        """Regression baseline dataset contains all 8 benchmark vehicles."""
        benchmarks = regression_baseline_data.get("benchmarks", [])
        assert len(benchmarks) == 8, f"Expected 8 benchmarks, found {len(benchmarks)}"

    @pytest.mark.parametrize("benchmark_idx", list(range(8)))
    def test_regression_benchmark_vehicle(self, pricing_service: PricingService, regression_baseline_data, benchmark_idx):
        """
        Validates that prediction for benchmark vehicle matches baseline value within ₹ 0.01 tolerance.
        """
        benchmarks = regression_baseline_data["benchmarks"]
        bench = benchmarks[benchmark_idx]

        spec_dict = bench["specification"]
        expected_price = bench["expected_base_price"]
        expected_log = bench["expected_log_prediction"]
        expected_oov = bench["is_out_of_vocabulary"]

        # Run inference
        resp = pricing_service.predict_base_price(spec_dict)

        # Assert zero regression drift
        price_diff = abs(resp.predicted_base_price - expected_price)
        assert price_diff <= 0.01, (
            f"Regression drift detected for {bench['name']} ({bench['id']}): "
            f"Expected ₹ {expected_price:,.2f}, Got ₹ {resp.predicted_base_price:,.2f} "
            f"(Diff: ₹ {price_diff:.4f})"
        )

        log_diff = abs(resp.log_prediction - expected_log)
        assert log_diff <= 1e-5, (
            f"Log prediction drift detected for {bench['name']}: "
            f"Expected {expected_log}, Got {resp.log_prediction}"
        )

        # Governance and metadata assertions
        assert resp.currency == "INR"
        assert resp.is_out_of_vocabulary == expected_oov
        assert resp.confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"
        assert resp.confidence_interval_lower_bound is None
        assert resp.confidence_interval_upper_bound is None
        assert resp.inference_time_ms < 500.0, f"Inference exceeded 500ms: {resp.inference_time_ms}ms"

    def test_batch_regression_matches_all_benchmarks(self, pricing_service: PricingService, regression_baseline_data):
        """Evaluates all 8 benchmark vehicles in a single high-throughput batch."""
        benchmarks = regression_baseline_data["benchmarks"]
        specs = [b["specification"] for b in benchmarks]
        expected_prices = [b["expected_base_price"] for b in benchmarks]

        responses = pricing_service.predict_batch(specs)
        assert len(responses) == 8

        for idx, (resp, expected_price) in enumerate(zip(responses, expected_prices)):
            price_diff = abs(resp.predicted_base_price - expected_price)
            assert price_diff <= 0.01, (
                f"Batch regression drift at index {idx} ({benchmarks[idx]['name']}): "
                f"Expected ₹ {expected_price:,.2f}, Got ₹ {resp.predicted_base_price:,.2f}"
            )
