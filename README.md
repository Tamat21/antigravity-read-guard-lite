# antigravity-read-guard-lite

Кроссплатформенный плагин с хуком `PreToolUse`, правилом работы с контекстом и навыком `read-guard-lite` для Google Antigravity.

Когда агент вызывает `read_file` для большого текстового файла без указания диапазона строк, хук автоматически подставляет `StartLine: 1` и `EndLine: 250` через контракт `overwrite`. Файл не блокируется: агент получает первые 250 строк вместо нескольких мегабайт текста в контексте, а дальше добирает нужные диапазоны по поиску.

## Как работает хук

По умолчанию ограничение срабатывает только при совпадении всех условий:

- инструмент `read_file` вызван без `StartLine`, `EndLine` и `ByteOffset`;
- размер файла превышает `12 КиБ`, а число строк больше `310`;
- имя файла не входит в список исключений (`SKILL.md`, `GEMINI.md`, `AGENTS.md`, `AGENTS.local.md`, `CLAUDE.md`);
- расширение не относится к изображениям, видео, аудио, архивам, бинарникам и офисным документам, а в первых 4 КиБ нет нулевого байта `\x00`.

При любой ошибке чтения или разбора JSON скрипт завершается с `{"decision":"allow"}` (fail-open), чтобы не останавливать работу агента.

Помимо самого хука, плагин подключает правило `rules/AGENTS.md` и навык `skills/read-guard-lite/SKILL.md`: удерживать контекст в пределах `~150K–180K` токенов, оставлять 4-строчный якорь состояния перед `/compact`, читать смежные участки одним диапазоном и выводить из длинных JSON-логов схему, счётчики, пару примеров и ошибки вместо полных дампов.

## Структура репозитория

```text
antigravity-read-guard-lite/
├── plugin.json                     # Манифест плагина Antigravity
├── hooks.json                      # Регистрация PreToolUse-хука на read_file
├── LICENSE                         # Лицензия MIT
├── README.md                       # Документация и инструкция по установке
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
| `READ_GUARD_CAP_LINES` | `250` | Сколько строк отдавать при срабатывании (минимум `50`) |
| `READ_GUARD_TRIGGER_LINES` | `310` | Порог числа строк, с которого включается обрезка |
| `READ_GUARD_MIN_BYTES` | `12288` | Минимальный размер файла в байтах для проверки строк (минимум `1024`) |
| `READ_GUARD_DISABLED` | не задано | Значение `1`, `true`, `yes` или `on` отключает обрезку |

## Совместимость

Плагин полностью автономен и не требует сторонних библиотек. Если нужно, его удобно использовать в паре с [antigravity-codemode](https://github.com/Tamat21/antigravity-codemode) для пакетной обработки файлов в QuickJS-песочнице и с [antigravity-lean-coding](https://github.com/Tamat21/antigravity-lean-coding) для строгих правил правки кода.

## Решение проблем

Если в Windows команда `python` открывает заглушку Microsoft Store или Python 3 не добавлен в `PATH`, установите Python с добавлением в `PATH` либо укажите прямой путь к интерпретатору в вашей локальной копии `hooks.json`.

Быстрая ручная проверка хука через `stdin` (выведет `overwrite` для большого файла или `{"decision":"allow"}` для маленького):

```bash
echo '{"toolCall":{"name":"read_file","args":{"Path":"README.md"}}}' | python3 -S hooks/read_guard.py
```

## Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
