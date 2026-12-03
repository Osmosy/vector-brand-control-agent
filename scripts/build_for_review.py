#!/usr/bin/env python3
"""Собрать docs/for-review.md и docs/SHA256SUMS — набор для внешней проверки.

Запуск: python3 scripts/build_for_review.py [--check]

Зачем генератор. Документ «вот что лежит в репозитории» не может быть рукописным: он
расходится с деревом молча, и внешний проверяющий сверяет свой архив с неверными хешами.
Здесь хеши и числа берутся из дерева, а `--check` падает при любом расхождении — его
гоняет тест, поэтому устаревший набор валит сборку, а не проходит незамеченным.

Коммит в файл не записывается: он меняет HEAD и делает набор устаревшим по собственной
строке. Ревизию проверяющий берёт так: `git log -1 --format=%H -- docs/for-review.md`.

Стандартная библиотека, без зависимостей.
"""

import argparse
import hashlib
import importlib.util
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_MD = ROOT / "docs" / "for-review.md"
OUT_SUMS = ROOT / "docs" / "SHA256SUMS"

TEXT_SUFFIXES = {".md", ".py", ".csv", ".json", ".yml", ".yaml", ".sh", ".txt", ".html"}
TEXT_NAMES = {"LICENSE", ".gitignore", "_config.yml"}

# Что не входит в набор и почему — перечисляется в самом документе.
EXCLUDED = (
    ("assets/", "бинарь: изображение, хеш нечего сверять построчно"),
    ("docs/for-review.md", "этот документ: он и есть набор"),
    ("docs/SHA256SUMS", "генерируется вместе с документом"),
)
SKIP_DIRS = {".git", "__pycache__"}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect():
    files = []
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
        for name in sorted(names):
            path = pathlib.Path(base) / name
            relative = path.relative_to(ROOT).as_posix()
            if any(relative == item or relative.startswith(item) for item, _ in EXCLUDED):
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES and name not in TEXT_NAMES:
                continue
            files.append((relative, path.stat().st_size, sha256(path)))
    return sorted(files)


def count_tests():
    total = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        total += len(re.findall(r"^\s*def test_", path.read_text(encoding="utf-8"), flags=re.M))
    return total


def count_prompts():
    path = ROOT / "skills" / "vector-brand-control-agent" / "templates" / "prompts.csv"
    with open(path, encoding="utf-8-sig") as handle:
        return sum(1 for line in handle if line.strip()) - 1


def count_sources():
    path = ROOT / "skills" / "vector-growth-teardown" / "references" / "data-sources.md"
    return len(re.findall(r"^\| `[a-z0-9-]+` \|", path.read_text(encoding="utf-8"), flags=re.M))


def count_metrics():
    path = ROOT / "skills" / "vector-brand-control-agent" / "scripts" / "geo_score.py"
    spec = importlib.util.spec_from_file_location("geo_score", path)
    if spec is None or spec.loader is None:
        raise SystemExit("не читается geo_score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return len(module.METRIC_KEYS)


def skill_files():
    result = []
    for skill_dir in sorted((ROOT / "skills").iterdir()):
        if not (skill_dir / "SKILL.md").is_file():
            continue
        files = sorted(
            path.relative_to(ROOT).as_posix()
            for path in skill_dir.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        )
        result.append((skill_dir.name, files))
    return result


def render():
    files = collect()
    skills = skill_files()
    lines = [
        "# Что проверить (для внешней проверки)",
        "",
        "Файл генерируется `scripts/build_for_review.py` из дерева и описывает ту ревизию, "
        "в которой лежит сам. Хеши сверяются тестом и CI: устаревший набор валит сборку.",
        "Ревизию брать так: `git log -1 --format=%H -- docs/for-review.md`.",
        "",
        "## Что не входит в набор",
        "",
        "| Путь | Почему |",
        "|---|---|",
    ]
    for path, reason in EXCLUDED:
        lines.append(f"| `{path}` | {reason} |")

    lines += [
        "",
        "## Файлы",
        "",
        f"Всего файлов: **{len(files)}**.",
        "",
        "| Файл | Байт | sha256 |",
        "|---|---|---|",
    ]
    for relative, size, digest in files:
        lines.append(f"| `{relative}` | {size} | `{digest[:16]}…` |")

    lines += [
        "",
        "## Ключевые числа",
        "",
        f"- навыков **{len(skills)}** (`skills/*/SKILL.md`)",
        f"- файлов в навыках **{sum(len(names) for _, names in skills)}**",
        f"- промптов в наборе **{count_prompts()}** (`prompts.csv`)",
        f"- метрик скоринга **{count_metrics()}** (`geo_score.py`)",
        f"- источников в реестре разбора **{count_sources()}** (`references/data-sources.md`)",
        f"- тестов **{count_tests()}** (`tests/test_*.py`)",
        "",
        "## Навыки",
        "",
        "| Навык | Файлов | SKILL.md, байт |",
        "|---|---|---|",
    ]
    for name, names in skills:
        skill_md = ROOT / "skills" / name / "SKILL.md"
        lines.append(f"| `{name}` | {len(names)} | {skill_md.stat().st_size} |")

    lines += [
        "",
        "## Гейты, которые проверяющий может прогнать сам",
        "",
        "```bash",
        "python3 scripts/validate.py",
        "python3 -m unittest discover -s tests -q",
        "python3 scripts/build_for_review.py --check",
        "python3 skills/vector-growth-teardown/scripts/teardown_check.py \\",
        "  --teardown skills/vector-growth-teardown/templates/teardown.json \\",
        "  --timeline skills/vector-growth-teardown/templates/timeline-sample.csv",
        "```",
        "",
        "Полные хеши — `docs/SHA256SUMS`, формат `sha256sum`, проверка: "
        "`sha256sum -c docs/SHA256SUMS`.",
        "",
    ]
    sums = "".join(f"{digest}  {relative}\n" for relative, _, digest in files)
    return "\n".join(lines), sums


def label(path):
    """Путь для сообщений: относительный внутри репозитория, иначе как есть."""
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Набор для внешней проверки")
    parser.add_argument("--check", action="store_true", help="не писать, а сверить с деревом")
    args = parser.parse_args(argv)

    document, sums = render()

    if args.check:
        problems = []
        for path, expected in ((OUT_MD, document), (OUT_SUMS, sums)):
            if not path.is_file():
                problems.append(f"{label(path)} отсутствует")
            elif path.read_text(encoding="utf-8") != expected:
                problems.append(f"{label(path)} устарел")
        if problems:
            for problem in problems:
                print(f"FAIL {problem}", file=sys.stderr)
            print("пересобрать: python3 scripts/build_for_review.py", file=sys.stderr)
            return 1
        print(f"OK набор совпадает с деревом: {len(document.encode('utf-8'))} байт")
        return 0

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(document, encoding="utf-8")
    OUT_SUMS.write_text(sums, encoding="utf-8")
    print(f"собрано: {label(OUT_MD)} ({len(document.encode('utf-8'))} байт), "
          f"{label(OUT_SUMS)} ({len(sums.encode('utf-8'))} байт)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
