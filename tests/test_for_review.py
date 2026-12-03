"""Тесты набора для внешней проверки: сборка, сверка, мутации.

Набор — утверждение «вот что лежит в репозитории». Поэтому проверяется не только то, что
он собирается, но и то, что `--check` падает на устаревшем, на добавленном и на удалённом
файле: иначе расхождение проходит молча, и проверяющий судит по неверным хешам.
"""

import hashlib
import importlib.util
import os
import pathlib
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "build_for_review.py"

_spec = importlib.util.spec_from_file_location("build_for_review", SCRIPT)
assert _spec is not None and _spec.loader is not None
bfr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bfr)


def quiet(func, *args, **kwargs):
    """Гасит вывод скрипта, чтобы тесты не сыпали строками в лог CI."""
    with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
        return func(*args, **kwargs)


class RenderTest(unittest.TestCase):
    def test_render_is_deterministic(self):
        first, sums_first = bfr.render()
        second, sums_second = bfr.render()
        self.assertEqual(first, second)
        self.assertEqual(sums_first, sums_second)

    def test_excluded_files_absent(self):
        document, sums = bfr.render()
        self.assertNotIn("docs/for-review.md `", document)
        self.assertNotIn("docs/SHA256SUMS", sums)
        self.assertNotIn("assets/vector-logo.png", sums)

    def test_both_skills_listed(self):
        document, _ = bfr.render()
        for name in ("vector-brand-control-agent", "vector-growth-teardown"):
            self.assertIn(f"`{name}`", document)

    def test_numbers_come_from_tree(self):
        files = bfr.collect()
        document, sums = bfr.render()
        self.assertIn(f"Всего файлов: **{len(files)}**", document)
        self.assertEqual(len(sums.strip().splitlines()), len(files))
        self.assertGreaterEqual(len(files), 20)

    def test_sums_match_files(self):
        sums = bfr.render()[1]
        for line in sums.strip().splitlines():
            digest, relative = line.split("  ", 1)
            path = ROOT / relative
            self.assertTrue(path.is_file(), relative)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, relative)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.md = pathlib.Path(self.directory) / "for-review.md"
        self.sums = pathlib.Path(self.directory) / "SHA256SUMS"
        self._md, self._sums = bfr.OUT_MD, bfr.OUT_SUMS
        setattr(bfr, "OUT_MD", self.md)
        setattr(bfr, "OUT_SUMS", self.sums)

        def restore():
            setattr(bfr, "OUT_MD", self._md)
            setattr(bfr, "OUT_SUMS", self._sums)
            for path in (self.md, self.sums):
                if path.exists():
                    path.unlink()
            os.rmdir(self.directory)

        self.addCleanup(restore)

    def test_check_fails_without_files(self):
        self.assertEqual(quiet(bfr.main, ["--check"]), 1)

    def test_build_then_check_passes(self):
        self.assertEqual(quiet(bfr.main, []), 0)
        self.assertTrue(self.md.is_file() and self.sums.is_file())
        self.assertEqual(quiet(bfr.main, ["--check"]), 0)

    def test_stale_document_fails(self):
        quiet(bfr.main, [])
        self.md.write_text(self.md.read_text(encoding="utf-8") + "\nправил руками\n", encoding="utf-8")
        self.assertEqual(quiet(bfr.main, ["--check"]), 1)

    def test_stale_sums_fails(self):
        quiet(bfr.main, [])
        self.sums.write_text(self.sums.read_text(encoding="utf-8") + "0" * 64 + "  лишний.md\n", encoding="utf-8")
        self.assertEqual(quiet(bfr.main, ["--check"]), 1)

    def test_build_overwrites_stale(self):
        quiet(bfr.main, [])
        self.md.write_text("старьё", encoding="utf-8")
        quiet(bfr.main, [])
        self.assertEqual(quiet(bfr.main, ["--check"]), 0)


class RepoBundleTest(unittest.TestCase):
    def test_committed_bundle_is_fresh(self):
        """Гейт: набор в репозитории обязан совпадать с деревом (иначе пересобрать)."""
        self.assertEqual(
            quiet(bfr.main, ["--check"]), 0,
            "docs/for-review.md устарел — пересобери: python3 scripts/build_for_review.py",
        )


if __name__ == "__main__":
    unittest.main()
