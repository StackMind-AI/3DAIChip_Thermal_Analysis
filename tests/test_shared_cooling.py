import unittest
from unittest.mock import patch

from chiplet_thermal import (
    ChipletConfig, ChipletThermal, PackageThermal, ProcessNode,
    ThermalPowerAnalyzer, analyze_scaling,
)


class SharedCoolingTest(unittest.TestCase):
    def analyze(self, n, chip_r=0.0, *, package=None, hierarchical=True):
        config = ChipletConfig(
            num_chiplets=n, target_total_fp16=989.5, process=ProcessNode("test", 0),
            ambient_temp=45.0, use_hierarchical=hierarchical,
            chip_thermal=ChipletThermal(theta_jc=chip_r),
            package_thermal=package or PackageThermal(
                theta_ca=0.1, thermal_coupling_factor=1.0
            ),
        )
        with patch("chiplet_thermal.analyzer.power.compute_package_power", return_value=100.0):
            return ThermalPowerAnalyzer(config).analyze()

    def test_shared_rise_is_independent_of_chiplet_count(self):
        for n in (1, 2, 4):
            with self.subTest(n=n):
                self.assertAlmostEqual(self.analyze(n).junction_temp, 55.0)

    def test_only_local_branch_is_divided_by_chiplet_count(self):
        for n in (1, 2, 4):
            with self.subTest(n=n):
                self.assertAlmostEqual(self.analyze(n, 0.2).junction_temp, 55.0 + 20.0 / n)

    def test_physical_package_uses_total_area_once(self):
        pkg = PackageThermal(use_physical=True, thermal_coupling_factor=1.15)
        with patch.object(pkg, "compute_theta_ca", return_value=0.1) as physical:
            result = self.analyze(4, chip_r=0.2, package=pkg)
        physical.assert_called_once_with(result.chiplet_area_mm2 * 4 * 1e-6)
        self.assertAlmostEqual(result.junction_temp, 62.25)

    def test_simple_mode_unchanged(self):
        self.assertAlmostEqual(self.analyze(4, hierarchical=False).junction_temp, 47.5)

    def test_matched_total_bandwidth_regression(self):
        for n, expected in ((2, "75.28"), (4, "75.50"), (8, "75.93")):
            with self.subTest(n=n):
                result = analyze_scaling(
                    [n], use_hierarchical=True, target_total_fp16=989.5,
                    bw_per_chiplet_tb_s=4.8 / n,
                )
                self.assertEqual(result.iloc[0]["结温(°C)"], expected)


if __name__ == "__main__":
    unittest.main()
