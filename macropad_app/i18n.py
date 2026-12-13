# -*- coding: utf-8 -*-
"""Мова інтерфейсу. Тексти в коді — українською; tr() перекладає їх на
англійську, коли вибрано English. Рядки з підставленими значеннями
перекладаються шаблонами (PATTERNS), підставлені частини — рекурсивно."""

import re

from PySide6.QtCore import QLocale

LANGS = [("uk", "Українська"), ("en", "English")]
LANG = "uk"


def system_lang():
    return "uk" if QLocale.system().language() == QLocale.Ukrainian else "en"


def set_lang(lang):
    global LANG
    LANG = lang if lang in dict(LANGS) else "uk"


EN = {
    # --- загальне / верхня панель
    "МакроПад": "MacroPad",
    "МакроПад — конфігуратор": "MacroPad — configurator",
    "Прошивка": "Firmware",
    "Фоновий режим": "Background mode",
    "Автопрошивка": "Auto-flash",
    "Налаштування": "Settings",
    "3 кнопки + енкодер": "3 keys + knob",
    "Підключено · Legacy": "Connected · Legacy",
    "Не підключено": "Not connected",
    "Під’єднайте пад — пошук кожні 2,5 с":
        "Connect the pad — searching every 2.5 s",
    "Показати вікно": "Show window",
    "Вийти": "Quit",
    "МакроПад працює у фоні": "MacroPad is running in the background",
    "Подвійний клік по значку — відкрити, правий клік — вийти.":
        "Double-click the icon to open, right-click to quit.",
    "Закрити": "Close",
    # --- прошивка
    "Режим прошивки": "Firmware mode",
    "Активний — пад працює з власної пам’яті, програма не потрібна":
        "Active — the pad works from its own memory, no app needed",
    "«Фоновий режим»": "«Background mode»",
    "«Автопрошивка»": "«Auto-flash»",
    "ПРОФІЛЬ ПРОШИВКИ": "FIRMWARE PROFILE",
    "Без назви": "Untitled",
    "Профілі й набори": "Profiles and sets",
    "Клацніть кнопку або зону енкодера, щоб задати дію.":
        "Click a key or a knob zone to set its action.",
    "Підсвітка": "Lighting",
    "Застосувати": "Apply",
    "Очистити всі на пристрої": "Clear all on the device",
    "Записати все в пад": "Write all to the pad",
    "Вимкнено": "Off",
    "Режим 2": "Mode 2",
    "Режим 3": "Mode 3",
    "Щоб вимкнути, увімкніть фоновий режим або автопрошивку":
        "To turn it off, turn on background mode or auto-flash",
    "фоновий режим": "background mode",
    "автопрошивку": "auto-flash",
    "Очистити всі": "Clear all",
    "Записати порожні дії для всіх кнопок і енкодера? Після цього вони "
    "нічого не робитимуть.":
        "Write empty actions to all keys and the knob? They will do "
        "nothing afterwards.",
    "Усі кнопки й енкодер очищено": "All keys and the knob are cleared",
    "Немає налаштованих дій": "No actions configured",
    "Дія порожня — додайте хоч один крок":
        "The action is empty — add at least one step",
    "Спершу виберіть режим підсвітки": "Choose a lighting mode first",
    "Підсвітку записано": "Lighting written",
    "Немає з’єднання": "No connection",
    "Пад не знайдено. Під’єднайте його й спробуйте ще раз.":
        "Pad not found. Connect it and try again.",
    "Помилка запису": "Write error",
    "Не вдалося записати. Перевірте з’єднання.":
        "Could not write. Check the connection.",
    "Пад не знайдено — під’єднайте його": "Pad not found — connect it",
    "Помилка": "Error",
    # --- фоновий режим
    "Прошити вільні коди": "Flash free codes",
    "Вимкнено — пад надсилає F13–F24 без дій":
        "Off — the pad sends F13–F24 with no actions",
    "Пад не підключено — призупинено до його появи":
        "Pad not connected — paused until it appears",
    "Пад не підключено — призупинено": "Pad not connected — paused",
    "Не вдалося встановити глобальний хук":
        "Could not install the global hook",
    "Бібліотеку keyboard не встановлено (pip install keyboard)":
        "The keyboard library is not installed (pip install keyboard)",
    "ПРОФІЛЬ": "PROFILE",
    "без прив’язки": "no app",
    "вимкнено": "off",
    "увімкнено": "on",
    "Керувати профілями…": "Manage profiles…",
    "натиск енкодера": "knob press",
    "профіль увімкнено": "profile enabled",
    "Вільні коди записано в пад": "Free codes written to the pad",
    "повернення до базового профілю": "back to the base profile",
    "Автопрошивку вимкнено — режими взаємовиключні":
        "Auto-flash turned off — the modes are mutually exclusive",
    "Фоновий режим вимкнено — режими взаємовиключні":
        "Background mode turned off — the modes are mutually exclusive",
    "Пад підключено ✔": "Pad connected ✔",
    "Пад відключено ✖": "Pad disconnected ✖",
    "фоновий режим призупинено": "background mode paused",
    # --- автопрошивка
    "Автопрошивка за активною програмою": "Auto-flash by the active app",
    "Сповіщення": "Notifications",
    "Коли стає активним вікно з правила, у пад записується його профіль "
    "прошивки. Клавіші працюють апаратно — навіть в іграх. Вмикання вимикає "
    "фоновий режим.":
        "When a window from a rule becomes active, its firmware profile is "
        "written to the pad. Keys work in hardware — even in games. Turning "
        "this on turns off background mode.",
    "ЗАГАЛЬНИЙ ПРОФІЛЬ — КОЛИ ЖОДНЕ ПРАВИЛО НЕ ПІДХОДИТЬ":
        "DEFAULT PROFILE — WHEN NO RULE MATCHES",
    "Немає збережених профілів прошивки — збережіть набір у режимі "
    "«Прошивка» (Профілі й набори → Зберегти поточний як…).":
        "No saved firmware profiles — save a set in «Firmware» mode "
        "(Profiles and sets → Save current as…).",
    "ПРАВИЛА: ПРОГРАМА → ПРОФІЛЬ": "RULES: APP → PROFILE",
    "Задіяти правило": "Enable rule",
    "напр. photoshop.exe": "e.g. photoshop.exe",
    "З запущених…": "From running…",
    "— профіль —": "— profile —",
    "Видалити правило": "Delete rule",
    "＋ Додати правило": "＋ Add rule",
    "загальний профіль": "default profile",
    "Автозапуск": "Autostart",
    # --- редактор дії
    "ТИП ДІЇ": "ACTION TYPE",
    "ДІЯ": "ACTION",
    "ДІЯ — МАКРОС": "ACTION — MACRO",
    "Клавіші": "Keys",
    "Медіа": "Media",
    "Миша": "Mouse",
    "Нічого": "Nothing",
    "Комбінація": "Shortcut",
    "Текст": "Text",
    "Відкрити": "Open",
    "Прошивка · запис у пам’ять пада": "Firmware · written to pad memory",
    "Клацніть тут і натисніть комбінацію, напр. Ctrl+Shift+S":
        "Click here and press a shortcut, e.g. Ctrl+Shift+S",
    "Клацніть і натисніть комбінацію (Backspace — стерти)":
        "Click and press a shortcut (Backspace — clear)",
    "Кроків ще немає — натисніть комбінацію в полі вище":
        "No steps yet — press a shortcut in the field above",
    "Видалити крок": "Delete step",
    "Готові дії": "Ready actions",
    "Клавіші, які не захоплюються": "Keys that can’t be captured",
    "З модифікаторами:": "With modifiers:",
    "Утримувати:": "Hold:",
    "Очистити на пристрої": "Clear on the device",
    "Записати цю дію": "Write this action",
    "Очистити дію": "Clear action",
    "Готово": "Done",
    "Кнопка нічого не робитиме в цьому профілі.":
        "The key will do nothing in this profile.",
    "Ввести вручну": "Type manually",
    "Захоплювати": "Capture",
    "напр. ctrl+shift+s або volume up": "e.g. ctrl+shift+s or volume up",
    "Текст, який буде надруковано": "Text to type",
    "Програма, файл, URL або команда": "App, file, URL or command",
    "Огляд…": "Browse…",
    "Виберіть програму або файл": "Choose an app or file",
    "Програми (*.exe *.bat *.cmd *.lnk);;Усі файли (*.*)":
        "Programs (*.exe *.bat *.cmd *.lnk);;All files (*.*)",
    "ПОДВІЙНЕ НАТИСКАННЯ": "DOUBLE PRESS",
    "Окрема дія на подвійне натискання": "Separate action on double press",
    "Подвійне натискання цієї кнопки перемикає профілі. Змінити перемикач — "
    "у «Керувати профілями».":
        "Double-pressing this key switches profiles. Change the switch key "
        "in «Manage profiles».",
    "Подвійні натискання кнопок вимкнено в Налаштуваннях — ця дія не "
    "спрацює.":
        "Key double presses are off in Settings — this action won’t fire.",
    "Увімкнути": "Turn on",
    "Подвійні натискання кнопок увімкнено": "Key double presses turned on",
    "Код змінено — перепрошийте вільні коди":
        "Code changed — flash the free codes again",
    "Не задано": "Not set",
    "Порожньо": "Empty",
    "НАТИСК": "PRESS",
    "Ця клавіша не підтримується": "This key is not supported",
    # --- кнопки пада, медіа, миша
    "Кнопка 1": "Key 1", "Кнопка 2": "Key 2", "Кнопка 3": "Key 3",
    "Енкодер · поворот вліво": "Knob · turn left",
    "Енкодер · натиск": "Knob · press",
    "Енкодер · поворот вправо": "Knob · turn right",
    "Натиск енкодера": "Knob press",
    "Відтворити / Пауза": "Play / Pause",
    "Попередній трек": "Previous track",
    "Наступний трек": "Next track",
    "Без звуку": "Mute",
    "Гучність −": "Volume −",
    "Гучність +": "Volume +",
    "Ліва кнопка": "Left button",
    "Середня кнопка": "Middle button",
    "Права кнопка": "Right button",
    "Прокрутка вгору": "Scroll up",
    "Прокрутка вниз": "Scroll down",
    # --- готові дії та набори
    "Виділити все": "Select all", "Копіювати": "Copy", "Вставити": "Paste",
    "Вирізати": "Cut", "Скасувати": "Cancel", "Повторити": "Redo",
    "Зберегти": "Save", "Закрити вікно": "Close window",
    "Закрити вкладку": "Close tab", "Згорнути все": "Show desktop",
    "Заблокувати ПК": "Lock PC", "Скріншот фрагмента": "Snip screenshot",
    "Скріншот": "Screenshot", "Провідник": "Explorer",
    "Перейменувати": "Rename", "Видалити": "Delete",
    "Видалити назавжди": "Delete permanently",
    "Диспетчер задач": "Task Manager", "Перемкнути вікно": "Switch window",
    "Назад": "Back", "Вперед": "Forward", "Пауза": "Pause",
    "Відмінити": "Undo", "Сон": "Sleep", "Вимкнути ПК": "Shut down PC",
    "Перезавантажити ПК": "Restart PC", "Калькулятор": "Calculator",
    "Блокнот": "Notepad", "Панель керування": "Control Panel",
    "Мультимедіа": "Multimedia", "Плеєр і гучність": "Player and volume",
    "Робота з текстом": "Text editing",
    "Копіювати, вставити, вирізати, скасування": "Copy, paste, cut, undo",
    "Браузер": "Browser", "Навігація та вкладки": "Navigation and tabs",
    "Провідник і файли": "Explorer and files",
    "Перейменування, видалення, навігація": "Rename, delete, navigate",
    "Робочий стіл, скріншот, провідник": "Desktop, screenshot, Explorer",
    # --- профілі
    "Профілі прошивки": "Firmware profiles",
    "ЗБЕРЕЖЕНІ ПРОФІЛІ": "SAVED PROFILES",
    "Ще немає збережених профілів.": "No saved profiles yet.",
    "поточний": "current",
    "Завантажити": "Load",
    "Назва профілю": "Profile name",
    "Назва профілю:": "Profile name:",
    "Зберегти поточний як…": "Save current as…",
    "З файлу…": "From file…",
    "Відкрити папку профілів": "Open profiles folder",
    "ГОТОВІ НАБОРИ — ЗАПОВНЮЮТЬ УСІ КНОПКИ Й ЕНКОДЕР":
        "READY SETS — FILL ALL KEYS AND THE KNOB",
    "Видалити профіль": "Delete profile",
    "Відкрити профіль": "Open profile",
    "Профілі (*.json)": "Profiles (*.json)",
    "Готовий набір": "Ready set",
    "Профілі фонового режиму": "Background profiles",
    "Задіяти профіль (вимкнені пропускаються)":
        "Enable profile (disabled ones are skipped)",
    "активний": "active",
    "＋ Новий": "＋ New",
    "Новий профіль": "New profile",
    "Вмикати для програми": "Enable for app",
    "Прибрати прив’язку": "Remove app link",
    "Зробити активним зараз": "Make active now",
    "ПЕРЕМИКАННЯ (ДЛЯ ВСІХ ПРОФІЛІВ)": "SWITCHING (FOR ALL PROFILES)",
    "Подвійне натискання перемикає профіль по колу:":
        "A double press cycles through profiles:",
    "Автоперемикання за активним вікном": "Auto-switch by the active window",
    "Без прив’язки повертається профіль, вибраний вручну":
        "Apps with no link return the manually chosen profile",
    "Останній профіль видалити не можна": "The last profile can’t be deleted",
    "Кнопки й енкодер один раз прошиваються «вільними» клавішами F13–F24. "
    "Далі всі дії виконує програма — профілі перемикаються без "
    "перепрошивки.":
        "The keys and the knob are flashed once with «free» keys F13–F24. "
        "After that the app performs all actions — profiles switch without "
        "reflashing.",
    "Підсвітка разом із кодами:": "Lighting with the codes:",
    "Прошити": "Flash",
    # --- налаштування
    "Загальні": "General",
    "Пад": "Pad",
    "Про програму": "About",
    "Тема інтерфейсу": "Theme",
    "Авто": "Auto", "Темна": "Dark", "Світла": "Light",
    "Мова": "Language",
    "Мову змінено": "Language changed",
    "Перезапустити програму зараз, щоб застосувати мову?":
        "Restart the app now to apply the language?",
    "Запускати разом із Windows": "Start with Windows",
    "Стартує згорнутою у трей з увімкненим фоновим режимом":
        "Starts minimized to the tray with background mode on",
    "Згортати у трей при закритті": "Minimize to tray on close",
    "Замість виходу з програми": "Instead of quitting",
    "Подвійні натискання кнопок": "Key double presses",
    "Окрема дія на подвійне натискання будь-якої кнопки у фоновому режимі; "
    "одиночна спрацьовує із затримкою на час нижче":
        "A separate action on a double press of any key in background mode; "
        "a single press fires after the delay below",
    "Час подвійного натискання": "Double-press time",
    "Максимальна пауза між двома натисканнями (і для перемикання профілів). "
    "Менше — швидша одиночна дія, більше — легше встигнути":
        "Maximum pause between two presses (also for profile switching). "
        "Shorter — faster single action, longer — easier to hit",
    " мс": " ms", " с": " s",
    "Дебаг-лог": "Debug log",
    "Писати всі події та помилки у macropad.log":
        "Write all events and errors to macropad.log",
    "Відкрити лог": "Open log",
    "Лог порожній — увімкніть «Дебаг-лог» і повторіть дію":
        "The log is empty — turn on «Debug log» and repeat the action",
    "Показувати сповіщення про зміну профілю":
        "Show a notification on profile change",
    "Розташування": "Position",
    "Верхній лівий кут": "Top left", "Вгорі по центру": "Top center",
    "Верхній правий кут": "Top right", "По центру екрана": "Screen center",
    "Нижній лівий кут": "Bottom left", "Внизу по центру": "Bottom center",
    "Нижній правий кут": "Bottom right",
    "Розмір": "Size", "Малий": "Small", "Середній": "Medium",
    "Великий": "Large", "Тривалість": "Duration",
    "Непрозорість": "Opacity", "Кути, px": "Corners, px",
    "Рамка, px": "Border, px", "Кольори": "Colors", "Фон": "Background",
    "Рамка": "Border", "Скинути стиль": "Reset style",
    "Перевірити сповіщення": "Test notification",
    "перевірка сповіщення": "notification test",
    "Виберіть колір": "Choose a color",
    "Не підключено — під’єднайте пад": "Not connected — connect the pad",
    "1 шар · до 5 кроків у макросі · 3 режими підсвітки":
        "1 layer · up to 5 macro steps · 3 lighting modes",
    "Фоновий режим лише при підключеному паді":
        "Background mode only while the pad is connected",
    "Без нього — призупиняється до появи": "Without it — paused until it appears",
    "Сповіщення про підключення / відключення":
        "Notify on connect / disconnect",
    "З моделлю, VID/PID і протоколом": "With model, VID/PID and protocol",
    "Перепідключити": "Reconnect",
    "<b>Прошивка</b> — дії записуються в пам’ять пада й працюють без "
    "програми.<br><b>Фоновий режим</b> — пад надсилає вільні коди F13–F24, "
    "дії виконує програма; профілі перемикаються миттєво.<br>"
    "<b>Автопрошивка</b> — пад перепрошивається профілем активної програми.":
        "<b>Firmware</b> — actions are written to the pad memory and work "
        "without the app.<br><b>Background mode</b> — the pad sends free "
        "codes F13–F24 and the app performs the actions; profiles switch "
        "instantly.<br><b>Auto-flash</b> — the pad is reflashed with the "
        "active app’s profile.",
    "Перевірити оновлення": "Check for updates",
    "Перевіряю…": "Checking…",
    "Доступне оновлення": "Update available",
    "GitHub — сторінка проєкту": "GitHub — project page",
    "Релізи": "Releases",
    "Джерело протоколу": "Protocol source",
    "Протокол обміну портовано з rOzzy1987/MacroPad (GPL-3.0).":
        "The protocol is ported from rOzzy1987/MacroPad (GPL-3.0).",
    "Релізів ще немає — у вас найновіша версія":
        "No releases yet — you have the latest version",
    "Запущені програми": "Running apps",
    "Вікон не знайдено": "No windows found",
    "Англійська": "English", "Українська": "Ukrainian",
    "Російська": "Russian", "Польська": "Polish", "Німецька": "German",
}

PATTERNS = [(re.compile(rx, re.S), tpl) for rx, tpl in (
    (r"активна програма: (.+)", "active app: {0}"),
    (r"активна (.+)", "active {0}"),
    (r"кнопка (\d)", "key {0}"),
    (r"Кнопка (\d)", "Key {0}"),
    (r"Подвійне натискання «(.+)» — наступний профіль  ·  автоперемикання "
     r"за вікном: (.+)",
     "Double press «{0}» — next profile  ·  auto-switch by window: {1}"),
    (r"Записано дій у пад: (\d+)", "Actions written to the pad: {0}"),
    (r"Записано: (.+)", "Written: {0}"),
    (r"Очищено: (.+)", "Cleared: {0}"),
    (r"Профіль «(.+)» збережено", "Profile «{0}» saved"),
    (r"Профіль «(.+)» завантажено — натисніть «Записати все»",
     "Profile «{0}» loaded — press «Write all to the pad»"),
    (r"Неактивний — зараз працює (.+)\. Увімкніть, щоб повернутись до "
     r"прошивки", "Inactive — {0} is running now. Turn on to return to "
     "firmware mode"),
    (r"Активно · прошито: (.+)", "Active · flashed: {0}"),
    (r"Активно · профіль «(.+)»", "Active · profile «{0}»"),
    (r"Вимкнено (.+)\. Зараз у паді записано інше \(вільні коди або профіль "
     r"іншої програми\)\.\nЗаписати поточний профіль «(.+)» у пад\?",
     "Turned off {0}. The pad now holds something else (free codes or "
     "another app’s profile).\nWrite the current profile «{1}» to the pad?"),
    (r"Помилка дії: (.+)", "Action error: {0}"),
    (r"Пад знайдено: (.+)", "Pad found: {0}"),
    (r"3 кнопки \+ енкодер · VID (\w+) · PID (\w+)",
     "3 keys + knob · VID {0} · PID {1}"),
    (r"Не вдалося зберегти:\n(.+)", "Could not save:\n{0}"),
    (r"Не вдалося прочитати профіль:\n(.+)", "Could not read the profile:\n{0}"),
    (r"Не вдалося:\n(.+)", "Failed:\n{0}"),
    (r"прошито в пад · (.+)", "flashed to the pad · {0}"),
    (r"Автозапуск (.+)", "Autostart {0}"),
    (r"VID (\w+) · PID (\w+) · протокол Legacy · версія (\d+)",
     "VID {0} · PID {1} · Legacy protocol · version {2}"),
    (r"Видалити профіль «(.+)»\?", "Delete profile «{0}»?"),
    (r"Видалити профіль (.+)", "Delete profile {0}"),
    (r"Набір «(.+)» застосовано\. Записати його в пад зараз\?",
     "Set «{0}» applied. Write it to the pad now?"),
    (r"Профілі: (.+)\nЛог: (.+)", "Profiles: {0}\nLog: {1}"),
    (r"Фоновий режим · профіль «(.+)»", "Background mode · profile «{0}»"),
    (r"Максимум (\d+) кроків для цього пада", "Maximum {0} steps for this pad"),
    (r"Вільний код, який надсилає кнопка:  (.+)",
     "Free code this key sends:  {0}"),
    (r"Два натискання протягом (\d+) мс", "Two presses within {0} ms"),
    (r"Версія (.+)", "Version {0}"),
    (r"(.+) \(у вас (.+)\)\. Відкрити сторінку релізів\?",
     "{0} (you have {1}). Open the releases page?"),
    (r"Зайнято: (.+) — коди обміняються", "Taken: {0} — codes will be swapped"),
    (r"Активна розкладка: (.+)\. Буквені комбінації.*",
     "Active keyboard layout: {0}. Letter shortcuts (ctrl+c etc.) may behave "
     "differently in some apps — check them or switch input to English."),
    (r"Макрос · (\d+) кроки", "Macro · {0} steps"),
    (r"(.+) · ×2", "{0} · ×2"),
    (r"У вас найновіша версія \((.+)\)", "You have the latest version ({0})"),
    (r"Доступна версія (.+)", "Version {0} is available"),
    (r"Не вдалося перевірити: (.+)", "Could not check: {0}"),
    (r"код (.+)", "code {0}"),
)]


def tr(text):
    """Переклад рядка інтерфейсу на вибрану мову."""
    if LANG == "uk" or not text or not isinstance(text, str):
        return text
    if text in EN:
        return EN[text]
    for rx, tpl in PATTERNS:
        m = rx.fullmatch(text)
        if m:
            return tpl.format(*(tr(g) for g in m.groups()))
    return text
