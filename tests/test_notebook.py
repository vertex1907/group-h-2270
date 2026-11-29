"""Reference values printed by Tables 1a and 2 of the submitted notebook."""
import unittest

import numpy as np
import pandas as pd

from model import backtest, load_inputs


class NotebookParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_inputs()

    def test_table_1a(self):
        test = backtest(self.data)
        self.assertEqual(len(test.returns), 239)
        self.assertEqual(str(test.wealth.index[0].date()), "2006-11-01")
        np.testing.assert_array_equal(test.wealth.iloc[0], [1, 1, 1])
        self.assertEqual(str(test.returns.index[-1].date()), "2026-10-01")
        expected = [
            [2.86, 5.28, 6.62, 0.56, 11.16],
            [3.18, 5.82, 12.37, 0.34, 43.49],
            [4.67, 7.73, 9.41, 0.66, 29.46],
        ]
        scaled = test.summary.iloc[:, :5] * [1, 100, 100, 1, 100]
        np.testing.assert_array_equal(scaled.round(2), expected)

        for metric, expected in [("Compound annual growth rate", [5.42, 5.99, 8.04]),
                                 ("Real compound annual growth rate", [2.73, 3.28, 5.28])]:
            np.testing.assert_array_equal((100 * test.summary[metric]).round(2), expected)

    def test_cost_scenarios(self):
        gross = backtest(self.data)
        for bps, expected in [(10, [2.76, 5.10, 0.53, 11.39]),
                              (50, [2.38, 4.36, 0.42, 12.31])]:
            with self.subTest(bps=bps):
                net = backtest(self.data, bps)
                row = net.summary.loc["Our strategy", [
                    "Growth of $1", "Annualised log return", "Sharpe ratio", "Maximum drawdown"]]
                np.testing.assert_array_equal((row * [1, 100, 1, 100]).round(2), expected)
                np.testing.assert_array_equal(net.returns.iloc[:, 1:], gross.returns.iloc[:, 1:])
                np.testing.assert_allclose(gross.returns.iloc[:, 0] - net.returns.iloc[:, 0],
                                           gross.turnover * bps / 10_000, atol=1e-15)


    def test_common_window_against_table_a4(self):
        # Yahoo rounding at the October 2012 DBC crossover changes the 8-month
        # snapshot return and volatility by 0.02 and 0.01 percentage points.
        rows = {6: [5.18, 6.32, 0.58, 9.21], 8: [5.35, 6.75, 0.56, 10.49],
                10: [5.24, 6.64, 0.56, 11.16], 12: [5.38, 6.38, 0.60, 10.42]}
        for window, expected in rows.items():
            with self.subTest(window=window):
                result = backtest(self.data, window=window, common_sample=True)
                self.assertEqual(result.returns.index[0], pd.Timestamp("2007-02-01"))
                metrics = result.summary.loc["Our strategy"].iloc[1:5]
                np.testing.assert_array_equal((metrics * [100, 100, 1, 100]).round(2), expected)

    def test_guard_observes_month_end_and_charges_actual_switches(self):
        # Only SPY has an allocation. After a 20% fall the following rebound
        # re-enables the raw signal, but the reference portfolio is still underwater.
        months = pd.date_range("2020-01-01", periods=8, freq="MS")
        data = pd.DataFrame(100.0, columns=self.data.columns, index=months)
        data["SPY"] = [98, 99, 100, 80, 100, 130, 143, 150]
        data["TB3MS"] = 0.0
        result = backtest(data, 10, window=3, weights=[1, 0, 0, 0, 0], drawdown_trigger=.1)
        np.testing.assert_array_equal(result.guard_months, [False, True, True, False, False])
        np.testing.assert_array_equal(result.turnover, [1, 0, 1, 0, 0])
        np.testing.assert_allclose(result.returns["Our strategy"],
                                   [np.log(.8)-.001, 0, -.001, np.log(143/130), np.log(150/143)])
        original = backtest(data, window=3)
        pd.testing.assert_frame_equal(result.returns.iloc[:, 1:], original.returns.iloc[:, 1:])
        self.assertGreater(result.summary.at["Our strategy", "Maximum drawdown"], .1)

    def test_invalid_weights(self):
        for weights in ([0]*5, [-1, 2, 0, 0, 0], [1, 0], [np.nan]*5):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                backtest(self.data, weights=weights)


if __name__ == "__main__":
    unittest.main()
