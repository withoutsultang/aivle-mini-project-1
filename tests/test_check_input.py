import csv
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

CLI = Path(__file__).resolve().parents[1] / "scripts" / "verify_har_eda.py"
HEADER = ["subject", "sensor_x", "sensor_y", "Activity"]


class CheckInputTests(unittest.TestCase):
    def check(self, rows, expected_code, expected_text):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "data01_train.csv"
            with source.open("w", newline="", encoding="utf-8-sig") as output:
                csv.writer(output).writerows(rows)
            result_file = root / "existing.json"
            result_file.write_bytes(b"unchanged")
            original = source.read_bytes()
            result = subprocess.run([sys.executable, "-S", str(CLI), "--data-dir", folder,
                                     "--check-input", "--output", str(result_file)],
                                    cwd=folder, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected_code, result.stderr)
            self.assertIn(expected_text, result.stdout + result.stderr)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(result_file.read_bytes(), b"unchanged")
            self.assertEqual(set(root.iterdir()), {source, result_file})

    def test_public_smoke_fixture(self):
        rows = [HEADER]
        for index, label in enumerate(("LAYING", "SITTING", "STANDING", "WALKING",
                                       "WALKING_DOWNSTAIRS", "WALKING_UPSTAIRS")):
            for sample in range(30):
                rows.append([sample % 10, index * 10 + sample / 100, sample % 7, label])
        self.check(rows, 0, "180행, 센서 특성 2개")

    def test_empty_and_schema(self):
        for rows, message in [([], "필수 열"), ([HEADER], "데이터 행"), ([["subject", "Activity"]], "센서 특성"),
                              ([HEADER + ["sensor_x"]], "중복"), ([HEADER + [""]], "빈 열")]:
            with self.subTest(rows=rows):
                self.check(rows, 1, message)

    def test_numeric_missing_and_width(self):
        for value in ("oops", "NaN", "-Inf", "1e999"):
            self.check([HEADER, [0, value, 0, "LAYING"]], 1, "2행 sensor_x")
        for i in range(4):
            row = [0, 0, 0, "LAYING"]
            row[i] = " "
            self.check([HEADER, row], 1, f"2행 {HEADER[i]}: 결측")
        self.check([HEADER, [0, 1, 2]], 1, "열 개수")
