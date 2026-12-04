# antigravity-read-guard-lite

**Русский** | [English](./README.en.md)

[![Google Antigravity](https://img.shields.io/badge/Google%20Antigravity-Skill%20%26%20Hook-4285F4?style=flat-square)](https://github.com/Tamat21/antigravity-read-guard-lite)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)](./LICENSE)
[![CI](https://github.com/Tamat21/antigravity-read-guard-lite/actions/workflows/ci.yml/badge.svg)](https://github.com/Tamat21/antigravity-read-guard-lite/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Tamat21/antigravity-read-guard-lite?style=flat-square)](https://github.com/Tamat21/antigravity-read-guard-lite/releases/latest)
[![Python 3 Stdlib](https://img.shields.io/badge/Python-3%20Stdlib%20Only-3776AB?style=flat-square)](./hooks/read_guard.py)
[![Экономия токенов](https://img.shields.io/badge/%D0%AD%D0%BA%D0%BE%D0%BD%D0%BE%D0%BC%D0%B8%D1%8F--5--8%25%20%D0%B0%D0%B2%D1%82%D0%BE%20%7C%20%D0%B4%D0%BE%20--15%25%20%D1%81%20%2Fcompact-1A7F37?style=flat-square)](#реальные-показатели-экономии)

Кроссплатформенный плагин с хуком `PreToolUse`, правилом работы с контекстом и скиллом `read-guard-lite` для экономии токенов и времени в Google Antigravity.

Когда агент вызывает `read_file` для большого текстового файла без диапазона или с простынёй шире `350` строк (например `1..800`), хук автоматически подставляет окно в `250` строк через контракт `overwrite`. Временные spill-файлы инструментов (`agy-codemode/out-*.txt` и `.system_generated/steps/*/output.txt`) дополнительно режутся по лимиту `12 КиБ`, даже если строк в них меньше `310`. Файл не блокируется: агент получает компактный фрагмент вместо десятков килобайт в контексте, а нужный участок добирает прицельно.

## Как работает хук

По умолчанию ограничение срабатывает в двух случаях:

- Обычный большой текстовый файл (`>12 КиБ` и `>310` строк): `read_file` вызван без `ByteOffset` — либо без границ (ставит `1..250`), либо с явным диапазоном шире `350` строк / открытым `StartLine` при `>350` оставшихся строках (сжимает `EndLine` до `StartLine + 249`). Узкие диапазоны (`<=350` строк) и короткие дочитывания хвоста файла проходят без изменений.
- Временный spill-файл (`agy-codemode/out-*.txt`, `.system_generated/steps/*/output.txt`): если запрошенный участок превышает `12 КиБ`, хук подбирает `EndLine` так, чтобы чтение уложилось в байтовый лимит.
- Исключения: хук всегда пропускает `SKILL.md`, `GEMINI.md`, `AGENTS.md`, `AGENTS.local.md`, `CLAUDE.md`, изображения, видео, аудио, архивы, бинарники, офисные документы и файлы с нулевым байтом `\x00` в первых 4 КиБ.

При любой ошибке чтения или разбора JSON скрипт завершается с `{"decision":"allow"}` (fail-open), чтобы не останавливать работу агента.

Помимо самого хука, плагин подключает правило `rules/AGENTS.md` и навык `skills/read-guard-lite/SKILL.md`: удерживать контекст в пределах `~150K–180K` токенов, оставлять 4-строчный якорь состояния перед `/compact`, читать смежные участки одним диапазоном и выводить из длинных JSON-логов схему, счётчики, пару примеров и ошибки вместо полных дампов.

## Реальные показатели экономии

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/savings-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/savings-light.svg">
  <img alt="График экономии токенов и времени antigravity-read-guard-lite для Google Antigravity (token-saving skill & hook)" src="./assets/savings-dark.svg" width="100%">
</picture>

Расчёт выполнен за 14 дней по логам работы на `gemini-4-neon-xhigh` (`2 657` шагов модели, `471.5M` входных токенов, `6.39M` выходных, `14.4 ч` чистого ожидания генерации, эквивалент `~$263` по API-прайсу).

| Компонент | Входные токены | Выходные токены | Квота (API-экв.) | Время |
| :--- | :--- | :--- | :--- | :--- |
| Хук `read_guard.py` (`read_file` >310 строк и >12 КиБ → `1..250`) | `−20–35M` | `~0` | `−2–3% (~$4–7)` | `~15–25 мин` |
| Правила диапазонного чтения и прямых правок (`rules/AGENTS.md`) | `−25–40M` | `−0.3–0.5M` | `−3–4% (~$8–12)` | `~35–55 мин` |
| Дистилляция больших JSON и логов (`rules/AGENTS.md`) | `−10–20M` | `~0` | `−1–1.5% (~$3–4)` | `~10–15 мин` |
| **Итого автоматически (без ручного `/compact`)** | **`−55–95M`** | **`−0.3–0.5M`** | **`−5–8% (~$15–22)`** | **`~1–1.5 часа (−7–10%)`** |
| *Дополнительно при ручном `/compact` около `150K–200K`* | *ещё `−110–150M`* | *`~0`* | *ещё `−5–7% (~$15–23)`* | *ещё `~1.5–2 часа`* |

Итоговый эффект зависит от доли крупных файлов в репозитории и длины сессий.

## Структура репозитория

```text
antigravity-read-guard-lite/
├── plugin.json                     # Манифест плагина Antigravity
├── hooks.json                      # Регистрация PreToolUse-хука на read_file
├── LICENSE                         # Лицензия MIT
├── README.md                       # Документация и инструкция по установке (RU)
├── README.en.md                    # Документация на английском (EN)
├── CHANGELOG.md                    # История версий
├── assets/
│   ├── savings-dark.svg            # График экономии для тёмной темы GitHub
│   └── savings-light.svg           # График экономии для светлой темы GitHub
├── hooks/
│   └── read_guard.py               # Скрипт перехватчика на стандартной библиотеке Python
├── rules/
│   └── AGENTS.md                   # Правила экономии контекста и умного чтения
├── skills/
│   └── read-guard-lite/
│       └── SKILL.md                # Навык по работе с урезанными чтениями и /compact
└── test/
    └── test_read_guard.py          # Набор автотестов на unittest
```

## Требования и установка

Для работы нужен Google Antigravity и Python 3 без сторонних пакетов (хватает стандартной библиотеки).

### Глобальный плагин (рекомендуется)

Windows (PowerShell):

```powershell
$pluginsDir = Join-Path $HOME ".gemini\config\plugins"
New-Item -ItemType Directory -Force -Path $pluginsDir | Out-Null
git clone https://github.com/Tamat21/antigravity-read-guard-lite.git (Join-Path $pluginsDir "read-guard-lite")
Set-Location (Join-Path $pluginsDir "read-guard-lite")
python -m unittest discover -s test -v
```

macOS и Linux:

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/Tamat21/antigravity-read-guard-lite.git ~/.gemini/config/plugins/read-guard-lite
cd ~/.gemini/config/plugins/read-guard-lite
python3 -m unittest discover -s test -v
```

### Локальный плагин в проекте

Чтобы подключить плагин только для одного репозитория:

```bash
mkdir -p .agents/plugins
git clone https://github.com/Tamat21/antigravity-read-guard-lite.git .agents/plugins/read-guard-lite
cd .agents/plugins/read-guard-lite
python3 -m unittest discover -s test -v
```

### Проверка, обновление и удаление

Откройте новую сессию в Antigravity и зайдите на страницу `Customizations`: в списке должен отображаться плагин `read-guard-lite`. Проверить работу перехватчика можно на любом файле больше 310 строк и 12 КиБ при чтении без диапазона — в ответе инструмента появится пометка об изменении аргументов `StartLine` и `EndLine`.

Для обновления перейдите в папку плагина и выполните `git pull` с повторным запуском тестов. Чтобы отключить плагин без удаления, переключите тумблер `read-guard-lite` на странице `Customizations` или удалите каталог плагина целиком.

## Настройка через переменные окружения

Поведение `hooks/read_guard.py` меняется без правки кода через переменные среды:

| Переменная | По умолчанию | Назначение |
| :--- | :--- | :--- |
| `READ_GUARD_CAP_LINES` | `250` | Размер окна строк при срабатывании (минимум `50`) |
| `READ_GUARD_TRIGGER_LINES` | `310` | Порог числа строк для обычных файлов |
| `READ_GUARD_MIN_BYTES` | `12288` | Минимальный размер файла в байтах для проверки строк (минимум `1024`) |
| `READ_GUARD_MAX_SPAN` | `350` | Максимальный явный диапазон строк, который проходит без обрезки |
| `READ_GUARD_SPILL_BYTES` | `12288` | Байтовый лимит на чтение временных spill-файлов (минимум `2048`) |
| `READ_GUARD_DISABLED` | не задано | Значение `1`, `true`, `yes` или `on` отключает обрезку |

## Серия скиллов экономии токенов для Google Antigravity

| Репозиторий | Задача | Подтверждённый эффект |
| :--- | :--- | :--- |
| [antigravity-codemode](https://github.com/Tamat21/antigravity-codemode) | QuickJS WASM REPL и ленивый MCP-шлюз | `−24.9%` ходов, `−12.6%` квоты, `~2.7–4.1 ч` за 10 дней |
| [antigravity-lean-coding](https://github.com/Tamat21/antigravity-lean-coding) | Минимальные полные правки без лишних чтений | `−18.6%` стоимости, `−20.5%` времени, `−32.7%` кода и тестов |
| [antigravity-read-guard-lite](https://github.com/Tamat21/antigravity-read-guard-lite) | Тихий `PreToolUse`-хук на `read_file` и правила контекста | `−5–8%` квоты и `~1–1.5 ч` авто (`−10–15%` с `/compact`) |
| [antigravity-ast-grep](https://github.com/Tamat21/antigravity-ast-grep) | Tree-sitter `outline`, AST-поиск и пакетные codemod без MCP | `−35–60` ходов, `~8–15M` кэша и `~16–30 мин` за 7 дней |
| [antigravity-lean-review](https://github.com/Tamat21/antigravity-lean-review) | On-demand ревью diff, аудит репо (поломки вне diff) и учёт `shortcut:` | `100%` багов вне diff (vs `78%`), `~5–15 мин/нед`, 0 правил в `AGENTS.md` |
| [antigravity-cache-shield](https://github.com/Tamat21/antigravity-cache-shield) | Защита Prompt Cache: Plan Mode `>=80K`, картинки `>=150K`, баннер TTL | `−5.4–7.6%` квоты авто (до `−10.1%` с TTL-подсказками) |
| [antigravity-token-audit](https://github.com/Tamat21/antigravity-token-audit) | On-demand профайлер сессий, MCP-диета и замер «до / после» | Read-only аудит за 2 с, `0` правил в `AGENTS.md`, `0` хуков |

Для заметного эффекта лучше поставить серию целиком: `antigravity-codemode` убирает лишние ходы в многошаговых задачах, `antigravity-lean-coding` режет лишнюю генерацию и переделки, `antigravity-read-guard-lite` не даёт большим файлам забивать контекст, `antigravity-ast-grep` заменяет слепое чтение папок и массовые диффы локальным Tree-sitter CLI, а `antigravity-lean-review` подключается по запросу для жёсткого ревью и аудита.

## Решение проблем

Если в Windows команда `python` открывает заглушку Microsoft Store или Python 3 не добавлен в `PATH`, установите Python с добавлением в `PATH` либо укажите прямой путь к интерпретатору в вашей локальной копии `hooks.json`.

Быстрая ручная проверка хука через `stdin` (выведет `overwrite` для большого файла или `{"decision":"allow"}` для маленького):

```bash
echo '{"toolCall":{"name":"read_file","args":{"Path":"README.md"}}}' | python3 -S hooks/read_guard.py
```

## Частые вопросы (FAQ)

**Может ли хук заблокировать чтение файла или сломать загрузку `SKILL.md` и `AGENTS.md`?**
Нет. Скрипт всегда отвечает `allow`, при любой ошибке пропускает вызов без правки, а файлы `SKILL.md`, `GEMINI.md`, `AGENTS.md`, `AGENTS.local.md`, `CLAUDE.md` и бинарные расширения вынесены в исключения.

**Что делать, если агенту действительно нужны строки после 250-й?**
Любой вызов `read_file` с явно заданными `StartLine`, `EndLine` или `ByteOffset` проходит без изменений.

**Работает ли плагин на macOS и Linux?**
Да. В `hooks.json` прописан перебор `python -S hooks/read_guard.py || python3 -S hooks/read_guard.py`, а скрипт сразу уступает `python3`, если `python` указывает на вторую ветку.

## Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
