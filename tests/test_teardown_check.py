"""Тесты проверки разбора роста: контракт таймлайна, скачки, покрытие, разметка."""

import importlib.util
import json
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = os.path.join(ROOT, "skills", "vector-growth-teardown")
CHECKER = os.path.join(SKILL_DIR, "scripts", "teardown_check.py")

_spec = importlib.util.spec_from_file_location("teardown_check", CHECKER)
assert _spec is not None and _spec.loader is not None
tc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tc)


def brief(**overrides):
    data = {
        "company": {
            "name": "Example",
            "domain": "example.com",
            "geo": "US",
            "category_term": "ai app builder",
        },
        "rivals": [
            {"name": "Rival A", "domain": "rival-a.com"},
            {"name": "Rival B", "domain": "rival-b.com"},
        ],
        "market": "global",
        "window": {"from": "2025-01", "to": "2026-12", "jump_threshold": 30},
        "budget_credits": 100,
    }
    data.update(overrides)
    return data


def row(month, brand, ra, rb, jump="false", source="none", move="нет данных", evidence="seen", url=""):
    return [month, str(brand), str(ra), str(rb), jump, source, move, evidence, url]


def series(months=13, brand=None):
    """Ровный ряд без скачков; brand можно переопределить."""
    values = brand or [30 + index for index in range(months)]
    rows = []
    for index, month in enumerate(f"{2025 + (m // 12)}-{m % 12 + 1:02d}" for m in range(months)):
        rows.append(row(month, values[index], 40 + index % 3, 60 + index % 4))
    return rows


def run(rows, **overrides):
    return tc.check(brief(**overrides), list(tc.COLUMNS), rows)


def errors(findings):
    return [text for kind, _, text in findings if kind == "error"]


def warnings(findings):
    return [text for kind, _, text in findings if kind == "warning"]


class SampleTest(unittest.TestCase):
    def test_sample_passes(self):
        header, rows = tc.load_timeline(os.path.join(SKILL_DIR, "templates", "timeline-sample.csv"))
        loaded = tc.load_brief(os.path.join(SKILL_DIR, "templates", "teardown.json"))
        findings, stats = tc.check(loaded, header, rows)
        self.assertEqual(errors(findings), [])
        self.assertEqual(stats["jumps_declared"], 2)
        self.assertEqual(stats["jumps_with_move"], 1)
        self.assertEqual(stats["jumps_no_data"], 1)
        self.assertEqual(stats["coverage_pct"], 50.0)

    def test_sample_brief_contract(self):
        loaded = tc.load_brief(os.path.join(SKILL_DIR, "templates", "teardown.json"))
        self.assertEqual(len(loaded["rivals"]), 2)
        self.assertIn(loaded["market"], {"global", "ru"})


class BriefTest(unittest.TestCase):
    def test_one_rival_rejected(self):
        with self.assertRaises(tc.InputError) as caught:
            tc.load_brief(self._write({"rivals": [{"name": "A", "domain": "a.com"}]}))
        self.assertIn("конкурентов", str(caught.exception))

    def test_bad_window_rejected(self):
        with self.assertRaises(tc.InputError):
            tc.load_brief(self._write({"window": {"from": "2026-12", "to": "2025-01", "jump_threshold": 30}}))

    def test_bad_market_rejected(self):
        with self.assertRaises(tc.InputError):
            tc.load_brief(self._write({"market": "eu"}))

    def _write(self, overrides):
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(brief(**overrides), handle, ensure_ascii=False)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name


class JumpTest(unittest.TestCase):
    def test_rise_not_declared(self):
        rows = series()
        rows[5][1] = "90"
        findings, stats = run(rows)
        self.assertIn("в цифрах скачок", " ".join(errors(findings)))
        self.assertEqual(stats["jumps_computed"], 1)

    def test_declared_jump_without_rise(self):
        rows = series()
        rows[4][4] = "true"
        findings, _ = run(rows)
        self.assertIn("рост меньше порога", " ".join(errors(findings)))

    def test_jump_with_guess_rejected(self):
        rows = series()
        rows[5][1] = "90"
        rows[5][4] = "true"
        rows[5][6] = "скорее всего запуск"
        findings, _ = run(rows)
        self.assertIn("догадка", " ".join(errors(findings)))

    def test_jump_with_source_but_no_data_rejected(self):
        rows = series()
        rows[5][1] = "90"
        rows[5][4] = "true"
        rows[5][5] = "predictleads"
        rows[5][8] = "https://predictleads.com/x"
        findings, _ = run(rows)
        self.assertIn("противоречие", " ".join(errors(findings)))

    def test_jump_with_move_and_url_ok(self):
        rows = series()
        rows[5][1] = "90"
        rows[5][4] = "true"
        rows[5][5] = "predictleads"
        rows[5][6] = "запуск бесплатного тарифа"
        rows[5][8] = "https://predictleads.com/x"
        findings, stats = run(rows)
        self.assertEqual(errors(findings), [])
        self.assertEqual(stats["jumps_with_move"], 1)


class SourceTest(unittest.TestCase):
    def test_unknown_source(self):
        rows = series()
        rows[2][5] = "similarweb"
        findings, _ = run(rows)
        self.assertIn("нет в реестре", " ".join(errors(findings)))

    def test_source_without_url(self):
        rows = series()
        rows[2][5] = "serpstat"
        rows[2][6] = "трафик вырос вдвое"
        findings, _ = run(rows)
        self.assertIn("url нет", " ".join(errors(findings)))

    def test_ru_market_dark_source_is_warning(self):
        rows = series()
        rows[2][5] = "adyntel"
        rows[2][6] = "объявлений не найдено"
        rows[2][8] = "https://adyntel.com/x"
        findings, _ = run(rows, market="ru")
        self.assertEqual(errors(findings), [])
        self.assertIn("не покрывает российский рынок", " ".join(warnings(findings)))

    def test_ru_partial_source_warns(self):
        rows = series()
        rows[2][5] = "predictleads"
        rows[2][6] = "запуск завода"
        rows[2][8] = "https://predictleads.com/x"
        findings, _ = run(rows, market="ru")
        self.assertIn("разрежен", " ".join(warnings(findings)))


class MarkupTest(unittest.TestCase):
    def test_bad_evidence(self):
        rows = series()
        rows[3][7] = "probably"
        findings, _ = run(rows)
        self.assertIn("evidence", " ".join(errors(findings)))

    def test_inferred_needs_ground(self):
        rows = series()
        rows[5][1] = "90"
        rows[5][4] = "true"
        rows[5][5] = "manual"
        rows[5][6] = "запуск"
        rows[5][7] = "inferred"
        rows[5][8] = "https://example.com/a"
        findings, _ = run(rows)
        self.assertIn("основания", " ".join(warnings(findings)))

    def test_move_without_jump_warns(self):
        rows = series()
        rows[7][5] = "manual"
        rows[7][6] = "смена тарифов"
        rows[7][8] = "https://example.com/pricing"
        findings, _ = run(rows)
        self.assertEqual(errors(findings), [])
        self.assertIn("без скачка", " ".join(warnings(findings)))


class StructureTest(unittest.TestCase):
    def test_header_mismatch(self):
        findings, stats = tc.check(brief(), ["month", "brand"], series())
        self.assertIn("шапка", " ".join(errors(findings)))
        self.assertEqual(stats, {})

    def test_duplicate_month(self):
        rows = series()
        rows[3][0] = rows[2][0]
        findings, _ = run(rows)
        self.assertIn("повторяется", " ".join(errors(findings)))

    def test_month_outside_window(self):
        rows = series()
        rows[0][0] = "2024-12"
        findings, _ = run(rows)
        self.assertIn("вне окна", " ".join(errors(findings)))

    def test_value_out_of_scale(self):
        rows = series()
        rows[1][1] = "140"
        findings, _ = run(rows)
        self.assertIn("вне шкалы", " ".join(errors(findings)))

    def test_not_a_number(self):
        rows = series()
        rows[1][2] = "n/a"
        findings, _ = run(rows)
        self.assertIn("не число", " ".join(errors(findings)))

    def test_short_window(self):
        findings, _ = run(series(months=6))
        self.assertIn("минимум 12", " ".join(errors(findings)))

    def test_flat_rival_rejected(self):
        rows = series()
        for one in rows:
            one[2] = "40"
        findings, _ = run(rows)
        self.assertIn("baseline", " ".join(errors(findings)))

    def test_low_coverage_warns(self):
        findings, stats = run(tc.load_timeline(os.path.join(SKILL_DIR, "templates", "timeline-sample.csv"))[1],
                              market="ru")
        self.assertEqual(errors(findings), [])
        self.assertEqual(stats["coverage_pct"], 50.0)


class CliTest(unittest.TestCase):
    def _files(self, rows, overrides=None):
        directory = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(directory, ignore_errors=True))
        teardown = os.path.join(directory, "teardown.json")
        timeline = os.path.join(directory, "timeline.csv")
        with open(teardown, "w", encoding="utf-8") as handle:
            json.dump(brief(**(overrides or {})), handle, ensure_ascii=False)
        with open(timeline, "w", newline="", encoding="utf-8") as handle:
            writer = __import__("csv").writer(handle)
            writer.writerow(tc.COLUMNS)
            writer.writerows(rows)
        return teardown, timeline

    def test_clean_exit_zero(self):
        teardown, timeline = self._files(series())
        self.assertEqual(tc.main(["--teardown", teardown, "--timeline", timeline, "--quiet"]), 0)

    def test_errors_exit_one(self):
        rows = series()
        rows[5][1] = "90"
        teardown, timeline = self._files(rows)
        self.assertEqual(tc.main(["--teardown", teardown, "--timeline", timeline, "--quiet"]), 1)

    def test_missing_input_exit_two(self):
        import io
        from contextlib import redirect_stderr
        with redirect_stderr(io.StringIO()):
            self.assertEqual(tc.main(["--teardown", "/nonexistent.json", "--timeline", "/nonexistent.csv"]), 2)

    def test_report_renders_with_findings(self):
        """Полный отчёт (не --quiet) тоже должен печататься: шаблон строки ломался."""
        import io
        from contextlib import redirect_stdout
        rows = series()
        rows[5][1] = "90"
        teardown, timeline = self._files(rows)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = tc.main(["--teardown", teardown, "--timeline", timeline])
        text = buffer.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("месяцев: 13", text)
        self.assertIn("ERROR 2025-06", text)
        self.assertIn("1 ошибок", text)

    def test_json_output(self):
        teardown, timeline = self._files(series())
        import io
        from contextlib import redirect_stdout
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            tc.main(["--teardown", teardown, "--timeline", timeline, "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["errors"], 0)
        self.assertEqual(payload["stats"]["months"], 13)


if __name__ == "__main__":
    unittest.main()
