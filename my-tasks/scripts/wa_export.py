#!/usr/bin/env python3
"""WhatsApp for Mac -> text files your own Claude can read. READ-ONLY on WhatsApp's files.

Copies WhatsApp's local database to a temp folder, reads the copy, writes text files, deletes the copy.
Never writes to WhatsApp's folder, never sends a message, never uses the network.
Archived chats are included. Voice notes are transcribed on this Mac if whisper.cpp is installed.

  python3 wa_export.py --first-run 30   # once: the last 30 days -> history/YYYY-MM.txt
  python3 wa_export.py                  # after that: only new messages -> new/YYYY-MM-DD_HHMMSS.txt

Settings (environment variables, all optional):
  MYTASKS_OUT         output folder (default: "WhatsApp Export" in Google Drive for desktop, else in ~/Documents)
  MYTASKS_HOME        state, log and transcripts (default: ~/.my-tasks)
  MYTASKS_VOICE_LANG  whisper language code (default: auto)
  MYTASKS_MODEL       whisper.cpp model file (default: ~/.my-tasks/models/ggml-large-v3-turbo.bin)
"""
import argparse, datetime as dt, json, os, re, shutil, sqlite3, subprocess, sys, tempfile
from collections import defaultdict
from pathlib import Path

SRC = Path.home() / "Library/Group Containers/group.net.whatsapp.WhatsApp.shared"
HOME = Path(os.environ.get("MYTASKS_HOME", Path.home() / ".my-tasks")).expanduser()
DRIVE = next(iter(sorted((Path.home() / "Library/CloudStorage").glob("GoogleDrive-*/My Drive"))), None)
OUT = Path(os.environ.get("MYTASKS_OUT") or (DRIVE or Path.home() / "Documents") / "WhatsApp Export").expanduser()
STATE, LOG, TRANS = HOME / "state.json", HOME / "run.log", HOME / "transcripts"
MODEL = Path(os.environ.get("MYTASKS_MODEL", HOME / "models/ggml-large-v3-turbo.bin")).expanduser()
VOICE_LANG = os.environ.get("MYTASKS_VOICE_LANG", "auto")


def tool(name):
    return shutil.which(name) or next((p for p in (f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}") if os.path.exists(p)), None)


WHISPER, FFMPEG = tool("whisper-cli"), tool("ffmpeg")
APPLE_EPOCH = 978307200  # 2001-01-01
CHAT_TYPES = (0, 1, 4)   # 0 direct, 1 group, 4 community announcements; skip status/broadcast/channels
PLACEHOLDER = {1: "[image]", 2: "[video]", 3: "[voice note]", 4: "[contact card]", 5: "[location]",
               8: "[document]", 15: "[sticker]", 14: "[deleted message]", 11: "[gif]"}
LATE_DAYS = 7   # a message can reach this Mac late; older than this is WhatsApp syncing history
RETRY_DAYS = 7  # how long to keep trying a voice note that isn't downloaded or failed to transcribe

SELECT = f"""
SELECT m.Z_PK, m.ZMESSAGEDATE, m.ZISFROMME, m.ZMESSAGETYPE, m.ZTEXT, m.ZPUSHNAME, m.ZFROMJID,
       s.Z_PK, s.ZPARTNERNAME, s.ZSESSIONTYPE, s.ZCONTACTJID,
       gm.ZCONTACTNAME, gm.ZFIRSTNAME, gm.ZMEMBERJID, mi.ZTITLE, mi.ZMEDIALOCALPATH, mi.ZMOVIEDURATION
FROM ZWAMESSAGE m
JOIN ZWACHATSESSION s ON s.Z_PK = m.ZCHATSESSION
LEFT JOIN ZWAGROUPMEMBER gm ON gm.Z_PK = m.ZGROUPMEMBER
LEFT JOIN ZWAMEDIAITEM mi ON mi.Z_PK = m.ZMEDIAITEM
WHERE s.ZSESSIONTYPE IN ({",".join(map(str, CHAT_TYPES))})
"""
ORDER = " ORDER BY s.ZPARTNERNAME, m.ZMESSAGEDATE, m.Z_PK"


def voice_key(pk, mdate):
    """Row ids start again when WhatsApp rebuilds its database, so the id alone can point to another message."""
    return f"{pk}-{int(mdate or 0)}"


def run_whisper(wavs):
    """wavs: [(key, wav)]. Caches the text of each file that whisper finished; returns how many."""
    cmd = [WHISPER, "-m", str(MODEL), "-l", VOICE_LANG, "-nt", "-np", "-otxt"]
    for _, w in wavs:
        cmd += ["-f", str(w)]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    done = 0
    for key, w in wavs:
        out = Path(str(w) + ".txt")
        if out.exists():  # no file = whisper failed, so don't cache it as an empty voice note
            txt = " ".join(out.read_text(encoding="utf-8", errors="replace").replace("\ufffd", "").split())
            (TRANS / f"{key}.txt").write_text(txt, encoding="utf-8")
            done += 1
    return done


def transcribe(notes, batch=16):
    """notes: [(key, rel_path)]. Local whisper.cpp only; audio never leaves the Mac.
    Caches text in transcripts/<key>.txt. A note with no cached text afterwards can be tried again."""
    if not (WHISPER and FFMPEG and MODEL.exists()):
        return 0  # voice notes stay as "[voice note]"
    TRANS.mkdir(parents=True, exist_ok=True)
    todo = [(key, rel) for key, rel in notes if rel and not (TRANS / f"{key}.txt").exists()]
    done = 0
    for i in range(0, len(todo), batch):
        with tempfile.TemporaryDirectory(prefix="wa-vn-") as tmp:
            wavs = []
            for key, rel in todo[i:i + batch]:
                src = SRC / "Message" / rel
                if not src.exists():
                    continue  # not downloaded on this Mac yet
                wav = Path(tmp) / f"{key}.wav"
                r = subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", str(src), "-ar", "16000", "-ac", "1", str(wav)])
                if r.returncode == 0 and wav.exists():
                    wavs.append((key, wav))
            if not wavs:
                continue
            done += run_whisper(wavs)
            left = [w for w in wavs if not (TRANS / f"{w[0]}.txt").exists()]
            if len(wavs) > 1:  # one bad file can stop the batch: give the others their own run
                done += sum(run_whisper([w]) for w in left)
    return done


def voice_text(key):
    f = TRANS / f"{key}.txt"
    return f.read_text(encoding="utf-8", errors="replace").replace("\ufffd", "").strip() if f.exists() else ""


def log(msg):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def snapshot(tmp: Path) -> Path:
    for db in ("ChatStorage", "ContactsV2", "LID"):
        for ext in ("", "-wal", "-shm"):
            name = f"{db}.sqlite{ext}"
            if (SRC / name).exists():
                shutil.copy2(SRC / name, tmp / name)  # read-only copy of WhatsApp's files
    return tmp / "ChatStorage.sqlite"


B64ISH = re.compile(r"^[A-Za-z0-9+/]{4,}={0,2}$")


def clean(name):
    name = (name or "").strip()
    return "" if (not name or (B64ISH.match(name) and "=" in name)) else name


def name_map(tmp: Path, con):
    """JID -> best display name: address-book name, else WhatsApp profile name, else phone."""
    names = {}
    for jid, push in con.execute("SELECT ZJID, ZPUSHNAME FROM ZWAPROFILEPUSHNAME"):
        if jid and clean(push):
            names[jid] = "~" + clean(push)
    lid2phone = {}
    try:
        c = sqlite3.connect(f"file:{tmp / 'LID.sqlite'}?mode=ro", uri=True)
        for lid, ph in c.execute("SELECT ZLID, ZPHONENUMBER FROM ZWAPHONENUMBERLIDPAIR"):
            if lid and ph:
                lid2phone[lid if "@" in lid else lid + "@lid"] = "+" + str(ph).lstrip("+")
        c.close()
    except sqlite3.Error:
        pass
    for lid, ph in lid2phone.items():
        names.setdefault(lid, ph)
    try:
        c = sqlite3.connect(f"file:{tmp / 'ContactsV2.sqlite'}?mode=ro", uri=True)
        for lid, wid, full, given, biz in c.execute(
                "SELECT ZLID, ZWHATSAPPID, ZFULLNAME, ZGIVENNAME, ZBUSINESSNAME FROM ZWAADDRESSBOOKCONTACT"):
            nm = clean(full) or clean(given) or clean(biz)
            if nm:
                for j in (lid, wid):
                    if j:
                        names[j] = nm
        c.close()
    except sqlite3.Error:
        pass
    return names


def num(jid):
    return ("+" + jid.split("@")[0]) if jid and jid.endswith("@s.whatsapp.net") else (jid or "?").split("@")[0]


NAMES = {}


def render(row):
    (pk, mdate, fromme, mtype, text, push, fromjid, sid, chat, stype, cjid,
     gname, gfirst, gjid, caption, mpath, dur) = row
    if mtype == 6:  # group system events (joins, renames)
        return None
    body = text or caption
    ph = PLACEHOLDER.get(mtype)
    if mtype == 3:
        secs = int(dur or 0)
        ph = f"[voice note {secs // 60}:{secs % 60:02d}]" if secs else "[voice note]"
        body = voice_text(voice_key(pk, mdate)) or body
    if not body and not ph:
        return None
    body = f"{ph} {body}" if (ph and body and mtype != 0) else (body or ph)
    if fromme:
        sender = "Me"
    elif stype == 0:
        sender = chat or num(cjid)
    else:
        jid = gjid or fromjid
        sender = (clean(gname) or NAMES.get(jid) or clean(gfirst) or clean(push)
                  or num(jid))
    when = dt.datetime.fromtimestamp((mdate or 0) + APPLE_EPOCH)
    chat_label = f"{chat or num(cjid)} ({'group' if stype in (1, 4) else 'direct'})"
    lines = body.replace("\r", "").split("\n")
    line = f"{when:%Y-%m-%d %H:%M} | {sender}: " + "\n    ".join(lines)
    return pk, when, chat_label, line


def write_grouped(path: Path, title: str, items):
    by_chat = defaultdict(list)
    for _, when, chat, line in items:
        by_chat[chat].append((when, line))
    path.parent.mkdir(parents=True, exist_ok=True)
    # chats with the latest activity first
    order = sorted(by_chat, key=lambda c: max(w for w, _ in by_chat[c]), reverse=True)
    with path.open("w", encoding="utf-8") as f:
        f.write(f"# {title}\n# Times: this Mac's time zone. Text only (media shown as [image]/...; voice notes transcribed locally by Whisper, may contain errors).\n"
                f"# Chats: {len(order)} | Messages: {len(items)}\n\n")
        for chat in order:
            f.write(f"=== {chat} ===\n")
            for _, line in sorted(by_chat[chat], key=lambda x: x[0]):
                f.write(line + "\n")
            f.write("\n")


def new_file(now):
    """A name that isn't taken, so two runs close together never overwrite each other."""
    while True:
        path = OUT / "new" / f"{now:%Y-%m-%d_%H%M%S}.txt"
        if not path.exists():
            return path
        now += dt.timedelta(seconds=1)


def same_database(con, state):
    """False when WhatsApp rebuilt its database: the last message we saw is no longer under its id."""
    row = con.execute("SELECT ZMESSAGEDATE FROM ZWAMESSAGE WHERE Z_PK = ?", (state["last_pk"],)).fetchone()
    # a state file from an older version has no last_pk_date: the message must at least predate that run
    return bool(row) and (row[0] == state["last_pk_date"] if "last_pk_date" in state else (row[0] or 0) <= state["last_date"])


def read_new(con, state):
    """-> (rows, voice notes to try again, number of old messages skipped)"""
    pk, date = state["last_pk"], state["last_date"]
    if not same_database(con, state):
        log("WhatsApp's database was rebuilt: continuing by date")
        return con.execute(SELECT + "AND m.ZMESSAGEDATE > ?" + ORDER, (date,)).fetchall(), [], 0
    oldest = date - LATE_DAYS * 86400
    rows = con.execute(SELECT + "AND m.Z_PK > ? AND m.ZMESSAGEDATE >= ?" + ORDER, (pk, oldest)).fetchall()
    skipped = con.execute("SELECT COUNT(*) FROM ZWAMESSAGE WHERE Z_PK > ? AND ZMESSAGEDATE < ?", (pk, oldest)).fetchone()[0]
    retry = []
    for p, d in state.get("pending_voice", []):
        retry += con.execute(SELECT + "AND m.Z_PK = ? AND m.ZMESSAGEDATE = ?", (p, d)).fetchall()
    return rows, retry, skipped


def main():
    ap = argparse.ArgumentParser(description="Export WhatsApp for Mac chats to text (read-only)")
    ap.add_argument("--first-run", type=int, metavar="DAYS", help="export the last DAYS days once, then remember where it stopped")
    a = ap.parse_args()
    if not (SRC / "ChatStorage.sqlite").exists():
        sys.exit("WhatsApp for Mac data not found. Install WhatsApp from the App Store, link it to your phone, and let it sync.")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if not a.first_run and "last_pk" not in state:
        sys.exit("Run it once with --first-run 30 first.")
    if "last_pk" in state and "last_date" not in state:  # state file from an older version
        state["last_date"] = dt.datetime.fromisoformat(state["last_run"]).timestamp() - APPLE_EPOCH
    clock = dt.datetime.now().timestamp() - APPLE_EPOCH
    HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wa-export-") as tmp:
        con = sqlite3.connect(f"file:{snapshot(Path(tmp))}?mode=ro", uri=True)
        NAMES.update(name_map(Path(tmp), con))
        if a.first_run:
            # last_date starts here, so chats that sync only after this run don't bring years of history
            state = {"last_date": clock - a.first_run * 86400}
            rows, retry, skipped = con.execute(SELECT + "AND m.ZMESSAGEDATE >= ?" + ORDER, (state["last_date"],)).fetchall(), [], 0
        else:
            rows, retry, skipped = read_new(con, state)
        voice = [r for r in rows + retry if r[3] == 3]
        n = transcribe([(voice_key(r[0], r[1]), r[15]) for r in voice])
        last_pk, last_pk_date = con.execute("SELECT Z_PK, ZMESSAGEDATE FROM ZWAMESSAGE ORDER BY Z_PK DESC LIMIT 1").fetchone() or (0, None)
        newest = con.execute("SELECT MAX(ZMESSAGEDATE) FROM ZWAMESSAGE WHERE ZMESSAGEDATE <= ?", (clock,)).fetchone()[0] or 0
        con.close()
    waiting = [r for r in voice if not (TRANS / f"{voice_key(r[0], r[1])}.txt").exists()] if WHISPER and FFMPEG and MODEL.exists() else []
    pending = [[r[0], r[1]] for r in waiting if (r[1] or 0) >= clock - RETRY_DAYS * 86400]
    # a retried voice note was already exported as a placeholder: export it again only once it has text
    rows += [r for r in retry if voice_text(voice_key(r[0], r[1]))]
    items = [r for r in map(render, rows) if r]
    now = dt.datetime.now()
    if a.first_run:
        by_month = defaultdict(list)
        for it in items:
            by_month[f"{it[1]:%Y-%m}"].append(it)
        for ym, its in by_month.items():
            write_grouped(OUT / "history" / f"{ym}.txt", f"WhatsApp history {ym}", its)
    elif items:
        write_grouped(new_file(now), f"WhatsApp new messages up to {now:%Y-%m-%d %H:%M}", items)
    STATE.write_text(json.dumps({"last_pk": last_pk, "last_pk_date": last_pk_date, "last_date": max(newest, state.get("last_date", 0)),
                                "pending_voice": pending, "last_run": now.isoformat()}))
    msg = f"{len(items)} messages exported, {n} voice notes transcribed -> {OUT}"
    if pending:
        msg += f" | {len(pending)} voice notes not transcribed yet, will try again"
    if skipped:
        msg += f" | {skipped} old messages from a history sync skipped"
    log(msg)
    print(msg)


if __name__ == "__main__":
    try:
        main()
    except PermissionError:
        log("ERROR no permission to read WhatsApp's data")
        sys.exit("macOS blocked access to WhatsApp's data. Allow it in System Settings > Privacy & Security > Full Disk Access.")
    except Exception as e:
        log(f"ERROR {type(e).__name__}: {e}")
        raise
