"""User-facing strings in every language; each chat picks its own (stored with its sessions)."""
import json
from . import state

LANGUAGES = {"en": "🇬🇧 English", "ru": "🇷🇺 Русский"}
DEFAULT = "en"

TEXTS = {
    "en": {
        "describe": "{provider} / {model}, permissions: {mode}, folder: {workdir}",
        "session_info": "Session “{name}”. {info}",
        "pick_session": "Switch to session:",
        "new_session_button": "➕ New session",
        "rename_prompt": "Send a new name for session “{name}”.",
        "session_gone": "Session “{name}” no longer exists.",
        "renamed": "Session “{old}” is now “{new}”.",
        "pick_provider": "Choose a provider:",
        "provider_set": "Provider: {provider}, model: {model}",
        "pick_model": "Model ({provider}):",
        "model_set": "Model: {model}",
        "pick_mode": "Permission mode (now {mode}).\nAlways allowed: {tools}\n/allow <Tool> to add, /allow reset to clear",
        "mode_set": "Permissions: {mode}. Applies from the next message, context is kept.",
        "pick_workdir": "Working folder:",
        "workdir_same": "Already in {name}.",
        "workdir_set": "Folder: {name} ({path}). Session context started over.",
        "settings": "Settings:",
        "cleared": "Session context cleared.",
        "nothing_running": "Nothing is running right now.",
        "stopping": "Stopping...",
        "cancelled": "Stopped.",
        "allowed_tools": "Always allowed: {tools}",
        "restarting": "Restarting...",
        "restarted": "Restarted ✅",
        "allow_button": "✅ Allow {tool}",
        "needs_permissions": "\n\n🔒 Permission needed: {tools}\nTap a button to allow and retry. Or /allow <Tool>, /mode.",
        "session_busy": "⏳ Session “{name}” is busy, message queued.",
        "voice_failed": "Couldn't transcribe the voice message: {error}",
        "photo_failed": "Couldn't download the image: {error}",
        "pick_lang": "Language:",
        "lang_set": "Language: English.",
    },
    "ru": {
        "describe": "{provider} / {model}, права: {mode}, папка: {workdir}",
        "session_info": "Сессия «{name}». {info}",
        "pick_session": "Переключиться на сессию:",
        "new_session_button": "➕ Новая сессия",
        "rename_prompt": "Пришли новое имя для сессии «{name}».",
        "session_gone": "Сессии «{name}» уже нет.",
        "renamed": "Сессия «{old}» теперь «{new}».",
        "pick_provider": "Выбери провайдера:",
        "provider_set": "Провайдер: {provider}, модель: {model}",
        "pick_model": "Модель ({provider}):",
        "model_set": "Модель: {model}",
        "pick_mode": "Режим прав (сейчас {mode}).\nРазрешено всегда: {tools}\n/allow <Tool> — добавить, /allow reset — очистить",
        "mode_set": "Права: {mode}. Действует со следующего сообщения, контекст сохраняется.",
        "pick_workdir": "Рабочая папка:",
        "workdir_same": "Папка уже {name}.",
        "workdir_set": "Папка: {name} ({path}). Контекст сессии начат заново.",
        "settings": "Настройки:",
        "cleared": "Контекст сессии очищен.",
        "nothing_running": "Сейчас ничего не выполняется.",
        "stopping": "Останавливаю...",
        "cancelled": "Остановлено.",
        "allowed_tools": "Разрешено всегда: {tools}",
        "restarting": "Перезапускаюсь...",
        "restarted": "Перезапущен ✅",
        "allow_button": "✅ Разрешить {tool}",
        "needs_permissions": "\n\n🔒 Нужны права: {tools}\nНажми кнопку — разрешу и повторю. Или /allow <Tool>, /mode.",
        "session_busy": "⏳ Сессия «{name}» занята, сообщение в очереди.",
        "voice_failed": "Не разобрал голосовое: {error}",
        "photo_failed": "Не скачал картинку: {error}",
        "pick_lang": "Язык:",
        "lang_set": "Язык: русский.",
    },
}

# reply-keyboard buttons: label -> command
BUTTONS = {
    "en": {"📂 Sessions": "/sessions", "📁 Folder": "/workdir", "⚙️ Settings": "/settings"},
    "ru": {"📂 Сессии": "/sessions", "📁 Папка": "/workdir", "⚙️ Настройки": "/settings"},
}
# rarely-pressed commands, tucked under the settings button instead of their own keyboard button
SETTINGS_MENU = {
    "en": {"🔐 Permissions": "/mode", "🤖 Model": "/model", "🔌 Provider": "/provider",
           "🌐 Language": "/lang", "♻️ Restart bot": "/restart"},
    "ru": {"🔐 Права": "/mode", "🤖 Модель": "/model", "🔌 Провайдер": "/provider",
           "🌐 Язык": "/lang", "♻️ Рестарт бота": "/restart"},
}
# a keyboard sent before a language switch keeps its old labels, so every language's labels must still work
BUTTON_COMMANDS = {label: cmd for buttons in BUTTONS.values() for label, cmd in buttons.items()}

COMMAND_MENU = {  # setMyCommands descriptions
    "en": {"new": "New session", "sessions": "Switch session", "model": "Choose model",
           "provider": "Choose provider", "mode": "Permission mode", "workdir": "Session working folder",
           "clear": "Clear session context", "cancel": "Stop the current answer",
           "allow": "Allow a tool: /allow WebFetch", "lang": "Language", "restart": "Restart the bot",
           "settings": "Permissions, model, provider, language, restart"},
    "ru": {"new": "Новая сессия", "sessions": "Переключить сессию", "model": "Выбрать модель",
           "provider": "Выбрать провайдера", "mode": "Режим прав", "workdir": "Рабочая папка сессии",
           "clear": "Очистить контекст сессии", "cancel": "Прервать текущий ответ",
           "allow": "Разрешить инструмент: /allow WebFetch", "lang": "Язык", "restart": "Перезапустить бота",
           "settings": "Права, модель, провайдер, язык, рестарт"},
}


def language(chat_id):
    return state.get_chat(chat_id).get("lang", DEFAULT)


def detect(chat_id, telegram_language_code):
    """First contact: follow the user's Telegram app language until they pick one."""
    code = (telegram_language_code or "")[:2]
    state.get_chat(chat_id).setdefault("lang", code if code in LANGUAGES else DEFAULT)


def get(chat_id, key, **values):
    return TEXTS[language(chat_id)][key].format(**values)


def keyboard(chat_id):
    buttons = [{"text": label} for label in BUTTONS[language(chat_id)]]
    return json.dumps({"keyboard": [buttons], "resize_keyboard": True, "is_persistent": True})
