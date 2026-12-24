#!/usr/bin/env python3
"""WhatsApp for Mac -> text files your own Claude can read. READ-ONLY on WhatsApp's files.

Copies WhatsApp's local database to a temp folder, reads the copy, writes text files, deletes the copy.
Never writes to WhatsApp's folder, never sends a message, never uses the network.
Archived chats are included. Voice notes are transcribed on this Mac if whisper.cpp is installed.

  python3 wa_export.py --first-run 30   # once: the last 30 days -> history/YYYY-MM.txt
  python3 wa_export.py                  # after that: only new messages -> new/YYYY-MM-DD_HHMM.txt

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

SQL = f"""
SELECT m.Z_PK, m.ZMESSAGEDATE, m.ZISFROMME, m.ZMESSAGETYPE, m.ZTEXT, m.ZPUSHNAME, m.ZFROMJID,
       s.Z_PK, s.ZPARTNERNAME, s.ZSESSIONTYPE, s.ZCONTACTJID,
       gm.ZCONTACTNAME, gm.ZFIRSTNAME, gm.ZMEMBERJID, mi.ZTITLE, mi.ZMEDIALOCALPATH, mi.ZMOVIEDURATION
FROM ZWAMESSAGE m
JOIN ZWACHATSESSION s ON s.Z_PK = m.ZCHATSESSION
LEFT JOIN ZWAGROUPMEMBER gm ON gm.Z_PK = m.ZGROUPMEMBER
LEFT JOIN ZWAMEDIAITEM mi ON mi.Z_PK = m.ZMEDIAITEM
WHERE m.Z_PK > ? AND m.ZMESSAGEDATE >= ? AND s.ZSESSIONTYPE IN ({",".join(map(str, CHAT_TYPES))})
ORDER BY s.ZPARTNERNAME, m.ZMESSAGEDATE, m.Z_PK
"""


def transcribe(notes, batch=16):
    """notes: [(pk, rel_path)]. Local whisper.cpp only; audio never leaves the Mac.
    Caches text in transcripts/<pk>.txt ('' when audio missing/empty)."""
    if not (WHISPER and FFMPEG and MODEL.exists()):
        return 0  # voice notes stay as "[voice note]"
    TRANS.mkdir(parents=True, exist_ok=True)
    todo = [(pk, rel) for pk, rel in notes if rel and not (TRANS / f"{pk}.txt").exists()]
    done = 0
    for i in range(0, len(todo), batch):
        with tempfile.TemporaryDirectory(prefix="wa-vn-") as tmp:
            wavs = []
            for pk, rel in todo[i:i + batch]:
                src = SRC / "Message" / rel
                if not src.exists():
                    continue  # not downloaded on this Mac: stays "[voice note]"
                wav = Path(tmp) / f"{pk}.wav"
                r = subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", str(src), "-ar", "16000", "-ac", "1", str(wav)])
                if r.returncode == 0 and wav.exists():
                    wavs.append((pk, wav))
                else:
                    (TRANS / f"{pk}.txt").write_text("")
            if not wavs:
                continue
            cmd = [WHISPER, "-m", str(MODEL), "-l", VOICE_LANG, "-nt", "-np", "-otxt"]
            for _, w in wavs:
                cmd += ["-f", str(w)]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for pk, w in wavs:
                out = Path(str(w) + ".txt")
                txt = " ".join(out.read_text(encoding="utf-8", errors="replace").replace("\ufffd", "").split()) if out.exists() else ""
                (TRANS / f"{pk}.txt").write_text(txt, encoding="utf-8")
                done += 1
    return done


def voice_text(pk):
    f = TRANS / f"{pk}.txt"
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
        body = voice_text(pk) or body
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


def main():
    ap = argparse.ArgumentParser(description="Export WhatsApp for Mac chats to text (read-only)")
    ap.add_argument("--first-run", type=int, metavar="DAYS", help="export the last DAYS days once, then remember where it stopped")
    a = ap.parse_args()
    if not (SRC / "ChatStorage.sqlite").exists():
        sys.exit("WhatsApp for Mac data not found. Install WhatsApp from the App Store, link it to your phone, and let it sync.")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if not a.first_run and "last_pk" not in state:
        sys.exit("Run it once with --first-run 30 first.")
    last = 0 if a.first_run else state["last_pk"]
    since = (dt.datetime.now() - dt.timedelta(days=a.first_run)).timestamp() - APPLE_EPOCH if a.first_run else 0
    HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wa-export-") as tmp:
        con = sqlite3.connect(f"file:{snapshot(Path(tmp))}?mode=ro", uri=True)
        NAMES.update(name_map(Path(tmp), con))
        rows = con.execute(SQL, (last, since)).fetchall()
        n = transcribe([(r[0], r[15]) for r in rows if r[3] == 3])
        max_pk = con.execute("SELECT COALESCE(MAX(Z_PK),0) FROM ZWAMESSAGE").fetchone()[0]
        con.close()
    items = [r for r in map(render, rows) if r]
    now = dt.datetime.now()
    if a.first_run:
        by_month = defaultdict(list)
        for it in items:
            by_month[f"{it[1]:%Y-%m}"].append(it)
        for ym, its in by_month.items():
            write_grouped(OUT / "history" / f"{ym}.txt", f"WhatsApp history {ym}", its)
    elif items:
        write_grouped(OUT / "new" / f"{now:%Y-%m-%d_%H%M}.txt", f"WhatsApp new messages up to {now:%Y-%m-%d %H:%M}", items)
    STATE.write_text(json.dumps({"last_pk": max(max_pk, last), "last_run": now.isoformat()}))
    msg = f"{len(items)} messages exported, {n} voice notes transcribed -> {OUT}"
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
