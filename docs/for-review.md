# Что проверить (для внешней проверки)

Файл генерируется `scripts/build_for_review.py` из дерева и описывает ту ревизию, в которой лежит сам. Хеши сверяются тестом и CI: устаревший набор валит сборку.
Ревизию брать так: `git log -1 --format=%H -- docs/for-review.md`.

## Что не входит в набор

| Путь | Почему |
|---|---|
| `assets/` | бинарь: изображение, хеш нечего сверять построчно |
| `docs/for-review.md` | этот документ: он и есть набор |
| `docs/SHA256SUMS` | генерируется вместе с документом |

## Файлы

Всего файлов: **32**.

| Файл | Байт | sha256 |
|---|---|---|
| `.github/workflows/validate.yml` | 743 | `f85eb1427c883076…` |
| `.gitignore` | 73 | `04f1d9d01d5b2128…` |
| `CONTRIBUTING.md` | 5373 | `487c2456279eecfa…` |
| `LICENSE` | 1063 | `344a642357caf6ef…` |
| `NOTICE.md` | 3668 | `88b821189d418295…` |
| `README.md` | 21215 | `8311787d9f502334…` |
| `_config.yml` | 295 | `5d59cb99b40e21ef…` |
| `agent-description.md` | 4019 | `242b517df6dcf307…` |
| `scripts/build_for_review.py` | 8815 | `8206ff6b4359bcfc…` |
| `scripts/validate.py` | 17619 | `480cb0ed385c7e76…` |
| `skills/vector-brand-control-agent/SKILL.md` | 70682 | `a472878ef2e17a5e…` |
| `skills/vector-brand-control-agent/references/browser-measurement.md` | 12983 | `bbb456aa2c64e52d…` |
| `skills/vector-brand-control-agent/references/services-sweep.md` | 7381 | `c7e2e8d5d9fa09f4…` |
| `skills/vector-brand-control-agent/scripts/geo_score.py` | 19595 | `9c1ad90ce727b7dc…` |
| `skills/vector-brand-control-agent/templates/agent-task.md` | 21029 | `fb23b8dcdb42fdba…` |
| `skills/vector-brand-control-agent/templates/brand.json` | 860 | `628958234d356b2b…` |
| `skills/vector-brand-control-agent/templates/measurements-sample.csv` | 3601 | `20536c00a5df920c…` |
| `skills/vector-brand-control-agent/templates/prompts-quick.csv` | 831 | `78f4b1431b2e821c…` |
| `skills/vector-brand-control-agent/templates/prompts-ru-meat.csv` | 3082 | `90c60ec0325c48c7…` |
| `skills/vector-brand-control-agent/templates/prompts.csv` | 2733 | `5218303468e00923…` |
| `skills/vector-growth-teardown/SKILL.md` | 22225 | `21d0e90274b447c1…` |
| `skills/vector-growth-teardown/references/data-sources.md` | 6369 | `0c8f5056970d941e…` |
| `skills/vector-growth-teardown/references/prompt-one-message.md` | 4044 | `e25657807b228211…` |
| `skills/vector-growth-teardown/scripts/deep_link.py` | 3308 | `8ad88aecf4cc1b42…` |
| `skills/vector-growth-teardown/scripts/pack_skill.sh` | 1031 | `f4db1d1e27728d29…` |
| `skills/vector-growth-teardown/scripts/teardown_check.py` | 13477 | `9abf4ae4a755fafa…` |
| `skills/vector-growth-teardown/templates/teardown.json` | 1076 | `952be2c7efcab92c…` |
| `skills/vector-growth-teardown/templates/timeline-sample.csv` | 1440 | `f5a3a480bd00f525…` |
| `tests/test_for_review.py` | 4865 | `ce1797fc98e65d76…` |
| `tests/test_geo_score.py` | 17248 | `362286d85490f12e…` |
| `tests/test_teardown_check.py` | 11817 | `0df8c760f8947497…` |
| `tests/test_teardown_skill.py` | 5985 | `49bbf83cf9f3e094…` |

## Ключевые числа

- навыков **2** (`skills/*/SKILL.md`)
- файлов в навыках **18**
- промптов в наборе **30** (`prompts.csv`)
- метрик скоринга **6** (`geo_score.py`)
- источников в реестре разбора **11** (`references/data-sources.md`)
- тестов **88** (`tests/test_*.py`)

## Навыки

| Навык | Файлов | SKILL.md, байт |
|---|---|---|
| `vector-brand-control-agent` | 10 | 70682 |
| `vector-growth-teardown` | 8 | 22225 |

## Гейты, которые проверяющий может прогнать сам

```bash
python3 scripts/validate.py
python3 -m unittest discover -s tests -q
python3 scripts/build_for_review.py --check
python3 skills/vector-growth-teardown/scripts/teardown_check.py \
  --teardown skills/vector-growth-teardown/templates/teardown.json \
  --timeline skills/vector-growth-teardown/templates/timeline-sample.csv
```

Полные хеши — `docs/SHA256SUMS`, формат `sha256sum`, проверка: `sha256sum -c docs/SHA256SUMS`.
