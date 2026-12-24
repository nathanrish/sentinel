import pytest
from tests.kev_data import RECORDED

from sentinel.worker.backtest_report import backtest_report


@pytest.mark.case("S2-03.2")
def test_recorded_catalogue_reproduces_the_published_backtest() -> None:
    # These numbers are published in docs/research/kev-weekly-baseline.md. Change both together.
    assert backtest_report(RECORDED).splitlines() == [
        "Catalogue 2026.12.23, dataset a2c3cfd9150e",
        "103 weeks tested, 2024-12-30 to 2026-12-20",
        "",
        "model                    log score  mean error  80% coverage",
        "kev-weekly-negbin13/1        2.688        2.99         86.4%",
        "poisson13 (reference)        3.007        2.99         66.0%",
        "",
        "Log score difference -0.3186, 95% interval -0.6369 to -0.0003. Below zero favours the baseline.",
    ]
