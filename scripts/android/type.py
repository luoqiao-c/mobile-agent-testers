"""Replaces the focused field's content. adb cannot type accents: they are
stripped. Usage: python3 scripts/android/type.py "text"
         python3 scripts/android/type.py --env TEST_PASSWORD
--env only accepts TEST_ACCOUNT or TEST_PASSWORD so the agent can type a
secret without printenv (not in the allowlist) and without the value appearing
in the prompt or the action log."""
import os, shlex, subprocess, sys, unicodedata

ENV_KEYS = ("TEST_ACCOUNT", "TEST_PASSWORD")


def prepare_lines(text):
    """Strip accents and control characters, splitting newlines into separate lines."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    normalized = ascii_text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    cleaned = "".join(ch for ch in normalized if ch == "\n" or 32 <= ord(ch) < 127)
    return cleaned.split("\n")


def quote_adb_text(line):
    """Encode spaces for `adb shell input text` and quote for the device's /bin/sh."""
    return shlex.quote(line.replace(" ", "%s"))


def type_text(text, env=None, log_label=None):
    lines = prepare_lines(text)
    log = os.environ.get("ECR_ACTION_LOG")
    if log:  # one note for the whole typing, instead of one per key (see scripts/android/shim/adb)
        try:
            with open(log, "a", encoding="utf-8") as f:
                note = log_label if log_label is not None else " ".join(lines)
                f.write("0\ttype\t" + note + "\n")
        except OSError:
            pass
    run_env = dict(os.environ if env is None else env, ECR_SHIM_QUIET="1")
    subprocess.run(["adb", "shell", "input", "keyevent", "KEYCODE_MOVE_END"], env=run_env)
    subprocess.run(["adb", "shell", "input", "keyevent", *(["67"] * 40)], env=run_env)  # 40 backspaces
    for idx, line in enumerate(lines):
        if idx > 0:
            subprocess.run(["adb", "shell", "input", "keyevent", "KEYCODE_ENTER"], env=run_env)
        if line:
            subprocess.run(["adb", "shell", "input", "text", quote_adb_text(line)], env=run_env)


def text_from_argv(argv):
    if len(argv) >= 3 and argv[1] == "--env":
        name = argv[2]
        if name not in ENV_KEYS:
            sys.exit("type.py --env only accepts TEST_ACCOUNT or TEST_PASSWORD")
        return os.environ.get(name, ""), "[%s]" % name
    if len(argv) < 2:
        sys.exit('Usage: python3 scripts/android/type.py "text" | --env TEST_PASSWORD')
    return argv[1], None


if __name__ == "__main__":
    text, log_label = text_from_argv(sys.argv)
    type_text(text, log_label=log_label)
    print("typed: check it on the next screenshot")
