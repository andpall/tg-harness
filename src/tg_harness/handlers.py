"""Bot commands, messages and inline-button callbacks."""
import json, os, re, sys, threading, time
from . import claude, config, state, telegram, texts, voice

RETRY_AFTER_GRANT = "Permission for {tool} granted. Retry what failed because of permissions and carry on."  # to Claude
ATTACHMENT_RE = re.compile(r"^📎 (.+)$", re.MULTILINE)  # convention from claude.TELEGRAM_HINT


def describe(chat_id, session):
    return texts.get(chat_id, "describe", provider=session["provider"], model=session["model"],
                     mode=session["mode"], workdir=session["workdir"])


def allowed_tools_text(session):
    return ", ".join(session["allow"]) or "—"


# --- commands: each takes (chat_id, arg) ---

def cmd_new(chat_id, arg):
    chat = state.get_chat(chat_id)
    name = state.new_name(chat["sessions"], state.clean_name(arg) or str(len(chat["sessions"]) + 1))
    chat["sessions"][name] = state.new_session()
    chat["current"] = name
    telegram.say(chat_id, texts.get(chat_id, "session_info", name=name, info=describe(chat_id, chat["sessions"][name])))


def show_sessions(chat_id):
    state.current_session(chat_id)  # recreates the default session if the last one was deleted
    chat = state.get_chat(chat_id)
    message_counts = {name: session.get("msgs", 0) for name, session in chat["sessions"].items()}
    telegram.picker(chat_id, "/sessions", list(chat["sessions"]), chat["current"], texts.get(chat_id, "pick_session"),
                    delete_cmd="/delsession", counts=message_counts, rename_cmd="/renamesession",
                    footer=[{"text": texts.get(chat_id, "new_session_button"), "callback_data": "/new"}])


def cmd_sessions(chat_id, arg):
    chat = state.get_chat(chat_id)
    if arg not in chat["sessions"]:
        return show_sessions(chat_id)
    chat["current"] = arg
    telegram.say(chat_id, texts.get(chat_id, "session_info", name=arg, info=describe(chat_id, chat["sessions"][arg])))


def cmd_delete_session(chat_id, arg):
    chat = state.get_chat(chat_id)
    if arg not in chat["sessions"]:
        return
    del chat["sessions"][arg]
    if chat["current"] == arg:
        chat["current"] = next(iter(chat["sessions"]), None)
    show_sessions(chat_id)


def cmd_rename_session(chat_id, arg):
    chat = state.get_chat(chat_id)
    if arg not in chat["sessions"]:
        return
    chat["renaming"] = arg  # the next plain text message becomes the new name
    telegram.say(chat_id, texts.get(chat_id, "rename_prompt", name=arg))


def finish_rename(chat_id, old_name, text):
    chat = state.get_chat(chat_id)
    if old_name not in chat["sessions"]:
        return telegram.say(chat_id, texts.get(chat_id, "session_gone", name=old_name))
    new = state.rename_session(chat, old_name, text)
    telegram.say(chat_id, texts.get(chat_id, "renamed", old=old_name, new=new))


def cmd_provider(chat_id, arg):
    session = state.current_session(chat_id)
    if arg not in config.PROVIDERS:
        return telegram.picker(chat_id, "/provider", list(config.PROVIDERS), session["provider"],
                               texts.get(chat_id, "pick_provider"))
    session.update(provider=arg, model=config.PROVIDERS[arg]["models"][0])
    telegram.say(chat_id, texts.get(chat_id, "provider_set", provider=arg, model=session["model"]))


def cmd_model(chat_id, arg):
    session = state.current_session(chat_id)
    models = config.PROVIDERS[session["provider"]]["models"]
    if arg not in models:
        return telegram.picker(chat_id, "/model", models, session["model"],
                               texts.get(chat_id, "pick_model", provider=session["provider"]))
    session["model"] = arg
    telegram.say(chat_id, texts.get(chat_id, "model_set", model=arg))


def cmd_mode(chat_id, arg):
    session = state.current_session(chat_id)
    if arg not in config.MODES:
        title = texts.get(chat_id, "pick_mode", mode=session["mode"], tools=allowed_tools_text(session))
        return telegram.picker(chat_id, "/mode", config.MODES, session["mode"], title)
    session["mode"] = arg
    telegram.say(chat_id, texts.get(chat_id, "mode_set", mode=arg))


def cmd_workdir(chat_id, arg):
    session = state.current_session(chat_id)
    if arg not in config.WORKDIRS:
        return telegram.picker(chat_id, "/workdir", list(config.WORKDIRS), session["workdir"],
                               texts.get(chat_id, "pick_workdir"))
    if arg == session["workdir"]:
        return telegram.say(chat_id, texts.get(chat_id, "workdir_same", name=arg))
    # claude keeps session history per directory, so --resume would not find it in the new one
    session.update(workdir=arg, session=None, msgs=0)
    telegram.say(chat_id, texts.get(chat_id, "workdir_set", name=arg, path=config.WORKDIRS[arg]))


def cmd_settings(chat_id, arg):
    menu = texts.SETTINGS_MENU[texts.language(chat_id)]
    buttons = [[{"text": label, "callback_data": cmd}] for label, cmd in menu.items()]
    telegram.say(chat_id, texts.get(chat_id, "settings"), json.dumps({"inline_keyboard": buttons}))


def cmd_lang(chat_id, arg):
    if arg not in texts.LANGUAGES:
        return telegram.picker(chat_id, "/lang", list(texts.LANGUAGES), texts.language(chat_id),
                               texts.get(chat_id, "pick_lang"), labels=texts.LANGUAGES)
    state.get_chat(chat_id)["lang"] = arg
    telegram.say(chat_id, texts.get(chat_id, "lang_set"))  # carries the keyboard in the new language


def cmd_clear(chat_id, arg):
    session = state.current_session(chat_id)
    session.update(session=None, msgs=0)
    telegram.say(chat_id, texts.get(chat_id, "cleared"))


def cmd_cancel(chat_id, arg):
    proc = state.running(state.current_session(chat_id))
    if proc is None:
        return telegram.say(chat_id, texts.get(chat_id, "nothing_running"))
    proc.terminate()
    telegram.say(chat_id, texts.get(chat_id, "stopping"))


def cmd_allow(chat_id, arg):
    session = state.current_session(chat_id)
    if arg == "reset":
        session["allow"] = []
    elif arg and arg not in session["allow"]:
        session["allow"].append(arg)
    telegram.say(chat_id, texts.get(chat_id, "allowed_tools", tools=allowed_tools_text(session)))


def cmd_restart(chat_id, arg):
    telegram.say(chat_id, texts.get(chat_id, "restarting"))
    telegram.restart(chat_id)


COMMANDS = {
    "/start": cmd_new,
    "/new": cmd_new,
    "/sessions": cmd_sessions,
    "/delsession": cmd_delete_session,
    "/renamesession": cmd_rename_session,
    "/provider": cmd_provider,
    "/model": cmd_model,
    "/mode": cmd_mode,
    "/workdir": cmd_workdir,
    "/clear": cmd_clear,
    "/cancel": cmd_cancel,
    "/allow": cmd_allow,
    "/restart": cmd_restart,
    "/settings": cmd_settings,
    "/lang": cmd_lang,
}
# inline buttons that just apply a choice; "/allow" buttons are handled separately (grant + retry)
PICKER_COMMANDS = {"/sessions", "/delsession", "/renamesession", "/provider", "/model", "/mode", "/workdir", "/lang"}
# buttons that run with no argument: "/new" starts a session, "/restart" just runs,
# the pickers among them (/mode, /model, /provider) open their own menu instead of applying a choice
MENU_COMMANDS = {"/new", "/mode", "/model", "/provider", "/lang", "/restart"}


def command(chat_id, cmd, arg):
    """Run a bot command. Returns False if it is not ours, so the text goes to Claude."""
    handler = COMMANDS.get(cmd)
    if handler is None:
        return False
    handler(chat_id, arg)
    return True


def set_commands():
    # the "/" menu follows the Telegram app language (Bot API has no per-chat menu text); English is the fallback
    for language, menu in texts.COMMAND_MENU.items():
        commands = json.dumps([{"command": name, "description": text} for name, text in menu.items()])
        extra = {} if language == texts.DEFAULT else {"language_code": language}
        telegram.tg("setMyCommands", commands=commands, **extra)


# --- talking to Claude ---

def permission_keyboard(chat_id, tools):
    # Telegram caps callback_data at 64 bytes; longer tool names get only the typed /allow hint
    buttons = [[{"text": texts.get(chat_id, "allow_button", tool=tool), "callback_data": f"/allow {tool}"}]
               for tool in tools if len(f"/allow {tool}".encode()) <= 64]
    return json.dumps({"inline_keyboard": buttons})


def run(chat_id, prompt):
    session = state.current_session(chat_id)  # taken now: switching sessions later must not redirect this message
    lock = state.session_lock(session)
    if lock.locked():
        telegram.say(chat_id, texts.get(chat_id, "session_busy", name=state.session_name(chat_id, session)))
    with lock, telegram.typing(chat_id):
        answer, denied_tools = claude.ask_claude(session, prompt)
    if answer == claude.CANCELLED:
        answer = texts.get(chat_id, "cancelled")
    images = [path for path in ATTACHMENT_RE.findall(answer)
              if path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and os.path.isfile(path)]
    for path in images:  # only drop the marker line once the file is confirmed; a bad path stays visible for debugging
        answer = answer.replace(f"📎 {path}", "").strip()
    if len(state.get_chat(chat_id)["sessions"]) > 1:  # answers from parallel sessions interleave in one chat
        answer = f"[{state.session_name(chat_id, session)}]\n{answer}"
    parts = telegram.chunks(answer)
    for part in parts[:-1]:
        telegram.say(chat_id, part)
    if not denied_tools:
        telegram.say(chat_id, parts[-1])
    else:
        hint = texts.get(chat_id, "needs_permissions", tools=", ".join(denied_tools))
        telegram.say(chat_id, parts[-1][:3500] + hint, permission_keyboard(chat_id, denied_tools))
    for path in images:
        telegram.send_photo(chat_id, path)


# --- Telegram updates ---

def log_incoming(message):
    kind = "voice" if "voice" in message else "photo" if "photo" in message else "text"
    print(f"[{time.strftime('%H:%M:%S')}] thread={threading.current_thread().name} "
          f"recv chat={message['chat']['id']} kind={kind} content={message.get('text', message.get('caption', f'<{kind}>'))!r}",
          file=sys.stderr, flush=True)


def handle_voice(chat_id, file_id):
    try:
        with telegram.typing(chat_id):
            text = voice.transcribe(file_id)
    except Exception as error:
        return telegram.say(chat_id, texts.get(chat_id, "voice_failed", error=error))
    run(chat_id, f"Voice message: *{text}*")


def handle_photo(chat_id, message):
    file_id = message["photo"][-1]["file_id"]  # last entry is the largest size
    try:
        path = telegram.save_file(file_id, ".jpg")
    except Exception as error:
        return telegram.say(chat_id, texts.get(chat_id, "photo_failed", error=error))
    caption = message.get("caption", "")
    prompt = f"An image was sent, look at it: {path}\n{caption}".strip()  # to Claude
    try:
        run(chat_id, prompt)
    finally:
        os.remove(path)


def handle(message):
    chat_id, user_id = message["chat"]["id"], message["from"]["id"]
    log_incoming(message)
    if user_id not in config.ALLOWED:
        return telegram.say(chat_id, f"Not allowed. Your id: {user_id}", "")
    texts.detect(chat_id, message["from"].get("language_code"))
    if "voice" in message:
        return handle_voice(chat_id, message["voice"]["file_id"])
    if "photo" in message:
        return handle_photo(chat_id, message)

    raw_text = message.get("text", "")
    text = texts.BUTTON_COMMANDS.get(raw_text, raw_text)  # reply-keyboard buttons map to commands
    if not text:
        return
    renaming = state.get_chat(chat_id).pop("renaming", None)  # any command cancels a pending rename
    if renaming and not text.startswith("/"):
        return finish_rename(chat_id, renaming, text)
    if text.startswith("/"):
        cmd, _, arg = text.partition(" ")
        if command(chat_id, cmd.split("@")[0], arg.strip()):
            return
    run(chat_id, text)


def handle_callback(callback):
    telegram.tg("answerCallbackQuery", callback_query_id=callback["id"])
    if callback["from"]["id"] not in config.ALLOWED or "message" not in callback:
        return
    cmd, _, arg = callback.get("data", "").partition(" ")
    chat_id = callback["message"]["chat"]["id"]
    message_id = callback["message"]["message_id"]
    if not arg and cmd in MENU_COMMANDS:  # a bare command tapped from the settings menu or "➕ New session"
        telegram.tg("deleteMessage", chat_id=chat_id, message_id=message_id)
        return command(chat_id, cmd, "")
    if not arg:
        return
    if cmd in PICKER_COMMANDS:  # a picker message is just a menu, gone once a choice is made
        telegram.tg("deleteMessage", chat_id=chat_id, message_id=message_id)
        command(chat_id, cmd, arg)
    elif cmd == "/allow":  # button under a permission denial: grant, then retry; keep the answer, drop the keyboard
        telegram.tg("editMessageReplyMarkup", chat_id=chat_id, message_id=message_id,
                    reply_markup=json.dumps({"inline_keyboard": []}))
        command(chat_id, cmd, arg)
        run(chat_id, RETRY_AFTER_GRANT.format(tool=arg))
