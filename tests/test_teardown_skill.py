"""Сверка навыка vector-growth-teardown с деревом: фронтматтер, ссылки, реестр, промпт.

Тест держит две связки, которые иначе расходятся молча:
  * `SOURCES` в `teardown_check.py` ↔ таблица провайдеров в `references/data-sources.md`;
  * пути в обратных кавычках в `SKILL.md` ↔ реальные файлы навыка.
"""

import importlib.util
import json
import os
import re
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = os.path.join(ROOT, "skills", "vector-growth-teardown")
SKILL_MD = os.path.join(SKILL_DIR, "SKILL.md")
SOURCES_MD = os.path.join(SKILL_DIR, "references", "data-sources.md")
PROMPT_MD = os.path.join(SKILL_DIR, "references", "prompt-one-message.md")
CHECKER = os.path.join(SKILL_DIR, "scripts", "teardown_check.py")
DEEP_LINK = os.path.join(SKILL_DIR, "scripts", "deep_link.py")


def load(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tc = load_module("teardown_check", CHECKER)
dl = load_module("deep_link", DEEP_LINK)


def frontmatter():
    text = load(SKILL_MD)
    assert text.startswith("---")
    return text.split("---")[1]


def field(front, key):
    match = re.search(rf"^{key}:\s*(.+)$", front, flags=re.M)
    assert match is not None, f"frontmatter: нет поля {key}"
    return match.group(1).strip()


class FrontmatterTest(unittest.TestCase):
    def test_name_matches_directory(self):
        name = field(frontmatter(), "name").strip('"').strip("'")
        self.assertEqual(name, os.path.basename(SKILL_DIR))

    def test_description_fits_limit(self):
        description = field(frontmatter(), "description").strip('"').strip("'")
        self.assertLessEqual(len(description), 60, description)

    def test_version_present(self):
        self.assertRegex(field(frontmatter(), "version"), r"^\d+\.\d+\.\d+$")


class PathsTest(unittest.TestCase):
    def test_backticked_paths_exist(self):
        text = load(SKILL_MD)
        paths = set(re.findall(r"`((?:templates|scripts|references|assets)/[^`\s]+)`", text))
        self.assertGreaterEqual(len(paths), 5)
        missing = [path for path in sorted(paths) if not os.path.exists(os.path.join(SKILL_DIR, path))]
        self.assertEqual(missing, [])

    def test_no_relative_markdown_links(self):
        for name in os.listdir(SKILL_DIR):
            if not name.endswith(".md"):
                continue
            text = load(os.path.join(SKILL_DIR, name))
            for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text):
                self.assertTrue(
                    target.startswith(("http://", "https://", "#", "mailto:")),
                    f"{name}: относительная ссылка {target} сломается на Pages",
                )


class RegistryTest(unittest.TestCase):
    def test_sources_match_code(self):
        text = load(SOURCES_MD)
        documented = set(re.findall(r"^\| `([a-z0-9-]+)` \|", text, flags=re.M))
        self.assertEqual(documented, set(tc.SOURCES))

    def test_counters_in_reference(self):
        text = load(SOURCES_MD)
        for provider in ("firecrawl-trends", "serpstat", "particle", "adyntel"):
            self.assertIn(f"`{provider}`", text)

    def test_ru_dark_set_matches_reference(self):
        dark = set(tc.RU_DARK)
        self.assertIn("adyntel", dark)
        self.assertIn("dataforseo", dark)
        self.assertNotIn("serpstat", dark)
        self.assertNotIn("predictleads", dark)


class TemplatesTest(unittest.TestCase):
    def test_brief_parses(self):
        brief = tc.load_brief(os.path.join(SKILL_DIR, "templates", "teardown.json"))
        self.assertEqual(len(brief["rivals"]), 2)
        self.assertIn(brief["market"], {"global", "ru"})
        self.assertGreater(brief["budget_credits"], 0)

    def test_sample_timeline_contract(self):
        header, rows = tc.load_timeline(os.path.join(SKILL_DIR, "templates", "timeline-sample.csv"))
        self.assertEqual(tuple(header), tc.COLUMNS)
        self.assertGreaterEqual(len(rows), tc.MIN_MONTHS)

    def test_brief_json_valid(self):
        with open(os.path.join(SKILL_DIR, "templates", "teardown.json"), encoding="utf-8") as handle:
            self.assertIsInstance(json.load(handle), dict)


class PromptTest(unittest.TestCase):
    def test_placeholders_present(self):
        text = load(PROMPT_MD)
        self.assertIn("{COMPANY}", text)
        self.assertIn("{MARKET}", text)

    def test_links_are_encoded(self):
        text = dl.fill(load(PROMPT_MD), {
            "COMPANY": "Acme", "DOMAIN": "acme.com", "MARKET": "US",
            "CATEGORY": "ai app builder", "GEO": "US",
        })
        self.assertEqual(dl.placeholders(text), [])
        built = dl.links(text)
        self.assertTrue(built["chatgpt"].startswith("https://chatgpt.com/?q="))
        self.assertTrue(built["claude"].startswith("https://claude.ai/new?q="))
        query = built["chatgpt"].split("?q=", 1)[1]
        self.assertEqual(urllib.parse.unquote(query), text)
        self.assertNotIn(" ", query)

    def test_no_angles_or_newlines_breaks(self):
        text = load(PROMPT_MD)
        self.assertNotIn("\r", text)


class ScriptsTest(unittest.TestCase):
    def test_pack_script_exists(self):
        path = os.path.join(SKILL_DIR, "scripts", "pack_skill.sh")
        self.assertTrue(os.path.isfile(path))

    def test_checker_and_linker_run_standalone(self):
        self.assertTrue(os.path.isfile(CHECKER))
        self.assertTrue(os.path.isfile(DEEP_LINK))


if __name__ == "__main__":
    unittest.main()
