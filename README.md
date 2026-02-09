# hk-translator

Низкоуровневый транслятор хоткеев для **Hyprland** + нелатинские раскладки (русская и др.).

Решает проблему: Ctrl+C, Alt+W, Super+L и другие хоткеи не работают, когда активна нелатинская раскладка.

## Как работает

Работает на уровне **evdev/uinput** (ядро Linux). Перехватывает физическую клавиатуру и создаёт два виртуальных устройства:

| Устройство | Раскладка | Что через него идёт |
|---|---|---|
| `hk-translator-main` | us,ru (переключение пользователя) | Обычный ввод |
| `hk-translator-latin` | us (всегда) | Ctrl/Alt/Super + буква/символ |

Когда зажат **Ctrl, Alt или Super** и нажата буква или символ — событие уходит через `latin`-устройство с US раскладкой. Keysym всегда латинский → хоткеи работают при любой раскладке.

Модификаторы идут **только на main**, на latin синхронизируются лениво (в момент нажатия буквы). Переключение раскладки (Alt+Shift и т.д.) работает как обычно.

## Требования

- Arch Linux (или другой дистрибутив с ядром Linux)
- Hyprland
- Python 3 + python-evdev

## Установка

```bash
# Зависимость
sudo pacman -S python-evdev

# Скопировать скрипт
sudo mkdir -p /opt/hk-translator
sudo cp hk-translator.py /opt/hk-translator/

# Установить systemd-сервис
sudo cp hk-translator.service /etc/systemd/system/
```

## Настройка Hyprland

Добавить в `~/.config/hypr/hyprland.conf`:

```bash
# hk-translator: виртуальные клавиатуры
device {
    name = hk-translator-main
    kb_layout = us, ru
    kb_variant =
    kb_options = grp:alt_shift_toggle   # своё переключение раскладки
}

device {
    name = hk-translator-latin
    kb_layout = us
}
```

> Имена устройств могут отличаться — проверь через `hyprctl devices` после первого запуска.

## Запуск

```bash
# Посмотреть доступные клавиатуры
sudo python3 /opt/hk-translator/hk-translator.py --list

# Тест (Ctrl+C в другом терминале для остановки)
sudo python3 /opt/hk-translator/hk-translator.py

# Включить как сервис (автозапуск)
sudo systemctl enable --now hk-translator
```

## Что транслируется

При зажатом **Ctrl, Alt или Super**:

- Буквы: A-Z
- Цифры: 0-9
- Символы: `` - = [ ] ; ' ` \ , . / ``

**Shift** без других модификаторов — обычный ввод (заглавные буквы работают как обычно).

## Флаги

```
-d, --device PATH   Указать устройство вручную (/dev/input/eventX)
-l, --list          Показать список клавиатур
```

## Как остановить

```bash
sudo systemctl stop hk-translator
```
