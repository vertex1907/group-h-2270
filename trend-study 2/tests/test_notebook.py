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
            [2.61, 4.82, 6.70, 0.49, 11.93],
            [2.78, 5.13, 12.49, 0.29, 44.97],
            [4.35, 7.38, 9.45, 0.62, 30.39],
        ]
        scaled = test.summary * [1, 100, 100, 1, 100]
        np.testing.assert_array_equal(scaled.round(2), expected)

    def test_cost_scenarios(self):
        gross = backtest(self.data)
        for bps, expected in [(10, [2.52, 4.64, 0.46, 11.99]),
                              (50, [2.18, 3.91, 0.34, 12.90])]:
            with self.subTest(bps=bps):
                net = backtest(self.data, bps)
                row = net.summary.loc["Our strategy", [
                    "Growth of $1", "Annualised log return", "Sharpe ratio", "Maximum drawdown"]]
                np.testing.assert_array_equal((row * [1, 100, 1, 100]).round(2), expected)
                np.testing.assert_array_equal(net.returns.iloc[:, 1:], gross.returns.iloc[:, 1:])
                np.testing.assert_allclose(gross.returns.iloc[:, 0] - net.returns.iloc[:, 0],
                                           gross.turnover * bps / 10_000, atol=1e-15)


    def test_common_window_against_table_a4(self):
        rows = {6: [4.82, 6.35, 0.52, 9.50], 8: [4.91, 6.83, 0.49, 11.91],
                10: [4.79, 6.72, 0.48, 11.93], 12: [4.99, 6.41, 0.54, 10.84]}
        for window, expected in rows.items():
            with self.subTest(window=window):
                result = backtest(self.data, window=window, common_sample=True)
                self.assertEqual(result.returns.index[0], pd.Timestamp("2007-02-01"))
                metrics = result.summary.loc["Our strategy"].iloc[1:]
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
