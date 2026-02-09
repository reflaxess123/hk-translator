# CLAUDE.md

## Проект

hk-translator — низкоуровневый транслятор хоткеев для Hyprland на Linux. Перехватывает клавиатуру через evdev, создаёт два виртуальных устройства через uinput, маршрутизирует модификатор+буква через устройство с US раскладкой.

## Стек

- Python 3, python-evdev (evdev + uinput)
- Hyprland (Wayland compositor) с per-device layout config
- systemd для автозапуска

## Архитектура

Один файл `hk-translator.py`, один systemd unit `hk-translator.service`.

Два виртуальных устройства:
- `hk-translator-main` — обычный ввод, раскладка пользователя (us,ru с переключением)
- `hk-translator-latin` — всегда US, через него идут только modifier+letter/symbol комбо

Ключевой принцип — **ленивая синхронизация модификаторов**: модификаторы идут только на main, на latin пробрасываются синтетически только в момент нажатия буквы. Это нужно чтобы:
1. Переключение раскладки (Alt+Shift) работало только на main
2. main оставалась "активной клавиатурой" в Hyprland (клиент получает её раскладку)

При отпускании модификатора — сначала отпускается на latin (если был синхронизирован), потом на main. Порядок важен: последнее событие с main делает её активной.

## Запуск

```bash
sudo python3 hk-translator.py --list    # список клавиатур
sudo python3 hk-translator.py           # запуск (автовыбор клавиатуры)
sudo python3 hk-translator.py -d /dev/input/eventX  # конкретное устройство
```

## Важные детали

- Скрипт работает от root (нужен доступ к /dev/input/ и /dev/uinput)
- При падении/отключении устройства — graceful shutdown через signal handler и finally
- Фильтрация своих виртуальных устройств по имени ('hk-translator' in name) чтобы не перехватить себя
- `LAYOUT_KEYS` — буквы, цифры, символы которые отличаются между раскладками
- `TRIGGER_MODS` — Ctrl, Alt, Super (не Shift — иначе заглавные буквы сломаются)
