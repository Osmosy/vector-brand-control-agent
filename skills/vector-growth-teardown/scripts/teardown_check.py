#!/usr/bin/env python3
"""Проверка разбора роста: бриф, таймлайн, покрытие скачков ходами.

Скрипт держит контракт таймлайна (колонки, источники, разметку) и не даёт отчёту
разъехаться с данными: скачок, которого нет в цифрах; скачок без хода, закрашенный
догадкой; источник, который не покрывает рынок; `inferred` без основания.

`SOURCES` — единственный список источников в коде; таблица провайдеров в
`references/data-sources.md` сверяется с ним тестом `tests/test_teardown_skill.py`,
поэтому источник, которого нет в реестре, здесь появиться не может.

Коды выхода: 0 — чисто (предупреждения допустимы), 1 — есть ошибки, 2 — плохой вход.

Только стандартная библиотека, без сети.
"""

import argparse
import csv
import json
import re
import sys

COLUMNS = ("month", "brand", "rival_a", "rival_b", "jump", "move_source", "move", "evidence", "url")
SOURCES = (
    "firecrawl-trends",
    "serpstat",
    "dataforseo",
    "predictleads",
    "fireround",
    "particle",
    "adyntel",
    "microsoft-ad-library",
    "searchapi",
    "manual",
    "none",
)
EVIDENCE = ("seen", "inferred")
NO_DATA = "нет данных"
MIN_MONTHS = 12
MONTH_RE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")

# Слои каталога, которые не покрывают российский рынок (проверено 03.12.2026).
RU_WORKS = {"firecrawl-trends", "serpstat", "manual", "none"}
RU_PARTIAL = {"predictleads"}
RU_DARK = set(SOURCES) - RU_WORKS - RU_PARTIAL


class InputError(Exception):
    """Бриф или таймлайн не читаются: это код 2, а не находка."""


def load_brief(path):
    try:
        with open(path, encoding="utf-8") as handle:
            brief = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        raise InputError(f"бриф не читается: {error}") from error
    problems = []
    company = brief.get("company") or {}
    for key in ("name", "domain", "geo", "category_term"):
        if not (company.get(key) or "").strip():
            problems.append(f"company.{key} пуст")
    rivals = brief.get("rivals") or []
    if len(rivals) < 2:
        problems.append(f"конкурентов {len(rivals)}, нужно два: без baseline рыночный рост не отличить")
    for index, rival in enumerate(rivals, start=1):
        if not (rival.get("name") or "").strip() or not (rival.get("domain") or "").strip():
            problems.append(f"rivals[{index}] без имени или домена")
    market = brief.get("market")
    if market not in {"global", "ru"}:
        problems.append(f"market '{market}' — нужно global или ru")
    window = brief.get("window") or {}
    for key in ("from", "to"):
        if not MONTH_RE.match(str(window.get(key, ""))):
            problems.append(f"window.{key} не в формате YYYY-MM")
    if MONTH_RE.match(str(window.get("from", ""))) and MONTH_RE.match(str(window.get("to", ""))):
        if window["from"] >= window["to"]:
            problems.append("window.from не раньше window.to")
    threshold = window.get("jump_threshold")
    if not isinstance(threshold, (int, float)) or not 5 <= threshold <= 200:
        problems.append(f"window.jump_threshold '{threshold}' — число процентов от 5 до 200")
    budget = brief.get("budget_credits")
    if not isinstance(budget, int) or budget <= 0:
        problems.append(f"budget_credits '{budget}' — целое больше нуля")
    if problems:
        raise InputError("; ".join(problems))
    return brief


def load_timeline(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            header = next(reader, [])
            rows = [row for row in reader if any(field.strip() for field in row)]
    except OSError as error:
        raise InputError(f"таймлайн не читается: {error}") from error
    if not rows:
        raise InputError("таймлайн пуст")
    return header, rows


def compute_jumps(values, threshold):
    """Скачки по цифрам: рост не меньше порога к предыдущему месяцу."""
    jumps = set()
    for index in range(1, len(values)):
        previous, current = values[index - 1], values[index]
        if previous is not None and previous > 0 and current is not None:
            if current >= previous * (1 + threshold / 100.0):
                jumps.add(index)
    return jumps


def check(brief, header, rows):
    findings = []
    stats = {}

    def error(month, text):
        findings.append(("error", month, text))

    def warn(month, text):
        findings.append(("warning", month, text))

    if tuple(header) != COLUMNS:
        error("-", "шапка не совпадает с контрактом: " + ",".join(COLUMNS))
        return findings, stats

    market = brief["market"]
    threshold = brief["window"]["jump_threshold"]
    start, end = brief["window"]["from"], brief["window"]["to"]

    records = []
    for number, row in enumerate(rows, start=2):
        if len(row) != len(COLUMNS):
            error(f"строка {number}", f"{len(row)} полей вместо {len(COLUMNS)} (запятая в тексте без кавычек?)")
            continue
        fields = [field.strip() for field in row]
        record: dict = {key: value for key, value in zip(COLUMNS, fields)}
        record["line"] = number
        records.append(record)

    months = [record["month"] for record in records]
    seen_months = set()
    for record in records:
        month = record["month"]
        if not MONTH_RE.match(month):
            error(month or f"строка {record['line']}", "месяц не в формате YYYY-MM")
        elif not start <= month <= end:
            error(month, f"месяц вне окна брифа {start}..{end}")
        if month in seen_months:
            error(month, "месяц повторяется")
        seen_months.add(month)
    if months != sorted(months):
        error("-", "месяцы идут не по возрастанию")

    values = {"brand": [], "rival_a": [], "rival_b": []}
    for record in records:
        for key in values:
            raw = record[key]
            try:
                value = int(raw)
            except ValueError:
                error(record["month"], f"{key} '{raw}' не число")
                values[key].append(None)
                continue
            if not 0 <= value <= 100:
                error(record["month"], f"{key} {value} вне шкалы 0..100")
            values[key].append(value)

    declared = set()
    for index, record in enumerate(records):
        month = record["month"]
        flag = record["jump"]
        if flag not in {"true", "false"}:
            error(month, f"jump '{flag}' — только true или false")
            continue
        is_jump = flag == "true"
        if is_jump:
            declared.add(index)

        source = record["move_source"]
        if source not in SOURCES:
            error(month, f"move_source '{source}' нет в реестре источников")
        if market == "ru" and source in RU_DARK:
            warn(month, f"источник '{source}' не покрывает российский рынок: писать «{NO_DATA}», а не вывод")
        elif market == "ru" and source in RU_PARTIAL:
            warn(month, f"источник '{source}' по РФ разрежен: событие — сигнал, а не факт")

        evidence = record["evidence"]
        if evidence not in EVIDENCE:
            error(month, f"evidence '{evidence}' — только seen или inferred")

        move = record["move"]
        url = record["url"]
        if source != "none":
            if not move or len(move) < 5:
                error(month, "ход без описания")
            if not re.match(r"^https?://", url):
                error(month, f"источник '{source}' заявлен, а url нет: утверждение без ссылки")
        if is_jump:
            if source == "none" and move != NO_DATA:
                error(month, f"скачок без источника, но ход не «{NO_DATA}»: догадка выдаётся за данные")
            if source != "none" and move == NO_DATA:
                error(month, "«нет данных» вместе с указанным источником: противоречие")
            if source != "none" and evidence == "inferred" and len(move) < 15:
                warn(month, "вывод без основания: у inferred должно быть на чём он построен")
        elif move and move != NO_DATA:
            warn(month, "ход указан в месяце без скачка: проверь, к какому месяцу он относится")

    computed = compute_jumps(values["brand"], threshold)
    for index in sorted(computed - declared):
        error(records[index]["month"], f"в цифрах скачок (порог {threshold}%), а в jump стоит false")
    for index in sorted(declared - computed):
        error(records[index]["month"], f"jump=true, но рост меньше порога {threshold}% или уровень нулевой")

    for key in ("rival_a", "rival_b"):
        distinct = {value for value in values[key] if value is not None}
        if len(distinct) < 3:
            error("-", f"{key} почти не меняется: baseline из двух конкурентов не собран")

    if len(records) < MIN_MONTHS:
        error("-", f"месяцев {len(records)}, нужно минимум {MIN_MONTHS}: короче год — не тренд")

    with_move = sum(1 for index in declared if records[index]["move_source"] != "none")
    stats = {
        "months": len(records),
        "jumps_declared": len(declared),
        "jumps_computed": len(computed),
        "jumps_with_move": with_move,
        "jumps_no_data": len(declared) - with_move,
        "coverage_pct": round(100.0 * with_move / len(declared), 1) if declared else 0.0,
        "seen": sum(1 for record in records if record["evidence"] == "seen"),
        "inferred": sum(1 for record in records if record["evidence"] == "inferred"),
        "sources": sorted({record["move_source"] for record in records if record["move_source"] != "none"}),
    }
    if declared and stats["coverage_pct"] < 50:
        warn("-", f"ходами покрыто {stats['coverage_pct']}% скачков: причины назвать в отчёте")
    return findings, stats


def report(findings, stats, out=None):
    out = out or sys.stdout
    if stats:
        line = (
            "месяцев: {months}, скачков: {jumps_declared} (в цифрах {jumps_computed}), "
            "с ходом: {jumps_with_move}, «{no_data}»: {jumps_no_data}, покрытие {coverage_pct}% "
            "| seen {seen}, inferred {inferred} | источники: {sources}"
        )
        data = dict(stats)
        data["no_data"] = NO_DATA
        data["sources"] = ", ".join(stats["sources"]) or "нет"
        print(line.format(**data), file=out)
    for kind, month, text in findings:
        prefix = "ERROR" if kind == "error" else "WARN "
        print(f"{prefix} {month}: {text}", file=out)
    errors = sum(1 for kind, _, _ in findings if kind == "error")
    warnings = len(findings) - errors
    print(f"\n{errors} ошибок, {warnings} предупреждений", file=out)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Проверка разбора роста: бриф и таймлайн")
    parser.add_argument("--teardown", required=True, help="бриф teardown.json")
    parser.add_argument("--timeline", required=True, help="таймлайн timeline.csv")
    parser.add_argument("--json", action="store_true", help="вывести находки и статистику в JSON")
    parser.add_argument("--quiet", action="store_true", help="печатать только счётчики ошибок")
    args = parser.parse_args(argv)

    try:
        brief = load_brief(args.teardown)
        header, rows = load_timeline(args.timeline)
    except InputError as error:
        print(f"FAIL вход: {error}", file=sys.stderr)
        return 2

    findings, stats = check(brief, header, rows)
    errors = sum(1 for kind, _, _ in findings if kind == "error")

    if args.json:
        print(json.dumps(
            {"errors": errors, "findings": findings, "stats": stats},
            ensure_ascii=False, indent=2,
        ))
    elif args.quiet:
        print(f"{errors} ошибок, {len(findings) - errors} предупреждений")
    else:
        report(findings, stats)
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
