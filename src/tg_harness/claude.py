"""One `claude -p` turn per call."""
import json, os, subprocess
from . import config, state

# instructions for Claude, not UI text: kept in English, Claude replies in the user's language anyway
TELEGRAM_HINT = ("Messages come through a Telegram bot, keep that in mind when answering. "
                  "Reply in the language the user writes in.\n"
                  "To send an image (PNG/JPEG), save it to a temp file and put its path on the last line "
                  "of the answer as: 📎 /abs/path.png\n\n")
CANCELLED = "<cancelled>"  # handlers swap it for the chat's own "stopped" text


def ask_claude(session, prompt):
    """Returns (answer text, names of tools that were denied)."""
    provider_env = config.PROVIDERS[session["provider"]].get("env", {})
    env = {**os.environ, **{name: os.path.expandvars(value) for name, value in provider_env.items()}}
    for key in ("TG_TOKEN", "TG_ALLOWED", "TG_WORKDIR", "TG_EXTRA_WORKDIRS"):
        env.pop(key, None)  # the agent has no business with bot config; also stops it poisoning a nested `run.sh restart`

    if not session["session"]:
        prompt = TELEGRAM_HINT + prompt
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", session["model"],
           "--permission-mode", session["mode"], *config.CFG.get("claude_args", [])]
    if session["allow"]:
        cmd += ["--allowedTools", *session["allow"]]
    if session["session"]:
        cmd += ["--resume", session["session"]]

    proc = subprocess.Popen(cmd, cwd=config.WORKDIRS[session["workdir"]], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    state.set_running(session, proc)
    try:
        stdout, stderr = proc.communicate()
    finally:
        state.set_running(session, None)
    if proc.returncode < 0:  # killed by /cancel
        return CANCELLED, []
    try:
        result = json.loads(stdout)
    except json.JSONDecodeError:
        return f"claude failed (exit {proc.returncode}):\n{stderr or stdout}", []

    session["session"] = result.get("session_id") or session["session"]
    session["msgs"] = session.get("msgs", 0) + 1
    denied_names = (denial.get("tool_name") for denial in result.get("permission_denials") or [])
    denied_tools = list(dict.fromkeys(name for name in denied_names if name))  # unique, keep order
    answer = result.get("result") or json.dumps(result, ensure_ascii=False)[:3000]
    return answer, denied_tools
