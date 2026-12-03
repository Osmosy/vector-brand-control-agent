#!/usr/bin/env python3
"""Ссылки «одно сообщение» для ChatGPT и Claude из файла промпта.

Читает `references/prompt-one-message.md`, подставляет значения `--var КЛЮЧ=значение`
и печатает url-encoded deep links. Незаполненные `{плейсхолдеры}` — ошибка: ссылка с
ними откроет чат с мусором в поле ввода.

Оговорка: `chatgpt.com/?q=` не документирован OpenAI, `claude.ai/new?q=` документирован
для Claude Desktop. Оба могут потребовать подтверждения префилла.

Коды выхода: 0 — ссылки напечатаны, 1 — остались плейсхолдеры, 2 — нет файла промпта.
"""

import argparse
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROMPT = os.path.join(os.path.dirname(HERE), "references", "prompt-one-message.md")
BASE = {
    "chatgpt": "https://chatgpt.com/?q={query}",
    "claude": "https://claude.ai/new?q={query}",
}
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def read_prompt(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read().strip()


def fill(text, variables):
    for key, value in variables.items():
        text = text.replace("{" + key + "}", value)
    return text


def placeholders(text):
    return sorted(set(PLACEHOLDER.findall(text)))


def links(text):
    query = urllib.parse.quote(text, safe="")
    return {name: template.format(query=query) for name, template in BASE.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Deep links с промптом для ChatGPT и Claude")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT, help="файл промпта")
    parser.add_argument("--var", action="append", default=[], metavar="КЛЮЧ=ЗНАЧЕНИЕ")
    parser.add_argument("--dump", action="store_true", help="напечатать подставленный текст промпта")
    args = parser.parse_args(argv)

    if not os.path.isfile(args.prompt):
        print(f"FAIL нет файла промпта: {args.prompt}", file=sys.stderr)
        return 2
    try:
        text = read_prompt(args.prompt)
    except OSError as error:
        print(f"FAIL промпт не читается: {error}", file=sys.stderr)
        return 2

    variables = {}
    for item in args.var:
        if "=" not in item:
            print(f"FAIL --var '{item}': нужен вид КЛЮЧ=ЗНАЧЕНИЕ", file=sys.stderr)
            return 2
        key, value = item.split("=", 1)
        variables[key.strip()] = value.strip()

    text = fill(text, variables)
    left = placeholders(text)
    if left:
        print("FAIL незаполненные плейсхолдеры: " + ", ".join("{" + name + "}" for name in left), file=sys.stderr)
        return 1

    if args.dump:
        print(text)
        print()

    for name, url in links(text).items():
        print(f"{name}: {url}")
    print(f"\nпромпт: {len(text)} знаков", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
