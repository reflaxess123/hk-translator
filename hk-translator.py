#!/usr/bin/env python3
"""
hk-translator — транслятор хоткеев для Hyprland + нелатинские раскладки

Перехватывает клавиатуру на уровне evdev (ядро Linux) и создаёт
два виртуальных устройства через uinput:

  hk-translator-main  — обычный ввод, раскладка пользователя (us,ru)
  hk-translator-latin — хоткеи с модификаторами, всегда US

Модификаторы идут ТОЛЬКО на main (чтобы переключение раскладки работало).
На latin модификаторы синхронизируются лениво — только когда реально
нужно отправить хоткей (Ctrl+буква и т.д.).
"""

import argparse
import signal
import sys

import evdev
from evdev import UInput, ecodes

# ── Классификация клавиш ──────────────────────────────────────────

# Модификаторы-триггеры: при их удержании буквы уходят через Latin
TRIGGER_MODS = {
    ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL,
    ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT,
    ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA,
}

# Все модификаторы
ALL_MODS = TRIGGER_MODS | {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT}

# Клавиши, зависимые от раскладки — именно их перенаправляем
LAYOUT_KEYS = set()

for _n in [
    'Q','W','E','R','T','Y','U','I','O','P',
    'A','S','D','F','G','H','J','K','L',
    'Z','X','C','V','B','N','M',
    '1','2','3','4','5','6','7','8','9','0',
    'MINUS','EQUAL','LEFTBRACE','RIGHTBRACE',
    'SEMICOLON','APOSTROPHE','GRAVE','BACKSLASH',
    'COMMA','DOT','SLASH',
]:
    LAYOUT_KEYS.add(getattr(ecodes, f'KEY_{_n}'))


# ── Поиск клавиатуры ──────────────────────────────────────────────

def find_keyboards():
    result = []
    for path in evdev.list_devices():
        dev = evdev.InputDevice(path)
        caps = dev.capabilities()
        if ecodes.EV_KEY not in caps:
            continue
        keys = set(caps[ecodes.EV_KEY])
        if (ecodes.KEY_A in keys
                and ecodes.KEY_Z in keys
                and ecodes.KEY_LEFTCTRL in keys
                and 'hk-translator' not in dev.name.lower()):
            result.append(dev)
    result.sort(
        key=lambda d: len(d.capabilities().get(ecodes.EV_KEY, [])),
        reverse=True,
    )
    return result


# ── Основной цикл ─────────────────────────────────────────────────

def run(device_path=None):
    if device_path:
        kbd = evdev.InputDevice(device_path)
    else:
        kbds = find_keyboards()
        if not kbds:
            print("Клавиатура не найдена! Запусти с --list", file=sys.stderr)
            sys.exit(1)
        kbd = kbds[0]

    print(f"Клавиатура: {kbd.name} ({kbd.path})")

    caps = kbd.capabilities()
    caps.pop(ecodes.EV_SYN, None)

    ui_main = UInput(caps, name='hk-translator-main')
    ui_latin = UInput(caps, name='hk-translator-latin')
    print("Виртуальные устройства созданы")

    kbd.grab()
    print("Перехват запущен")

    trigger_held = set()   # зажатые триггер-модификаторы
    mods_held = set()      # все зажатые модификаторы (физическое состояние)
    mods_on_latin = set()  # модификаторы, синхронизированные на latin
    key_route = {}         # keycode → 'main' | 'latin'

    def cleanup(*_):
        try:
            kbd.ungrab()
        except Exception:
            pass
        ui_main.close()
        ui_latin.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    try:
        for ev in kbd.read_loop():
            if ev.type == ecodes.EV_SYN:
                continue

            if ev.type != ecodes.EV_KEY:
                ui_main.write_event(ev)
                ui_main.syn()
                continue

            code, val = ev.code, ev.value

            # ── Модификаторы ──
            if code in ALL_MODS:
                # Обновляем физическое состояние
                if val == 1:
                    mods_held.add(code)
                elif val == 0:
                    mods_held.discard(code)

                # Обновляем trigger-состояние
                if code in TRIGGER_MODS:
                    if val in (1, 2):
                        trigger_held.add(code)
                    elif val == 0:
                        trigger_held.discard(code)

                # Отпускание: если был на latin — отпустить там ПЕРВЫМ
                if val == 0 and code in mods_on_latin:
                    ui_latin.write_event(ev)
                    ui_latin.syn()
                    mods_on_latin.discard(code)

                # Всегда отправляем на main ПОСЛЕДНИМ (main = активная клавиатура)
                ui_main.write_event(ev)
                ui_main.syn()
                continue

            # ── Обычные клавиши: маршрутизация ──
            if val == 1:  # нажатие
                if trigger_held and code in LAYOUT_KEYS:
                    route = 'latin'
                    # Ленивая синхронизация модификаторов на latin
                    for mod in mods_held:
                        if mod not in mods_on_latin:
                            ui_latin.write(ecodes.EV_KEY, mod, 1)
                            ui_latin.syn()
                            mods_on_latin.add(mod)
                else:
                    route = 'main'
                key_route[code] = route
            elif val == 0:  # отпускание → туда же куда было нажатие
                route = key_route.pop(code, 'main')
            else:  # val == 2, повтор
                route = key_route.get(code, 'main')

            target = ui_latin if route == 'latin' else ui_main
            target.write_event(ev)
            target.syn()

    except OSError as e:
        print(f"Устройство отключено: {e}", file=sys.stderr)
    finally:
        cleanup()


def main():
    p = argparse.ArgumentParser(description='Транслятор хоткеев для Hyprland')
    p.add_argument('-d', '--device', help='Путь к устройству (/dev/input/eventX)')
    p.add_argument('-l', '--list', action='store_true', help='Список клавиатур')
    args = p.parse_args()

    if args.list:
        print("Клавиатуры:")
        for dev in find_keyboards():
            print(f"  {dev.path}\t{dev.name}")
    else:
        run(args.device)


if __name__ == '__main__':
    main()
