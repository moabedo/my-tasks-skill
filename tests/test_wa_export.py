"""Runs the exporter on a made-up WhatsApp database in a temp home folder. No real data is read.

  python3 -m unittest discover tests
"""
import json, os, sqlite3, subprocess, sys, tempfile, time, unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "my-tasks/scripts/wa_export.py"
SCHEMA = """
CREATE TABLE ZWAMESSAGE(Z_PK INTEGER PRIMARY KEY, ZMESSAGEDATE, ZISFROMME, ZMESSAGETYPE, ZTEXT, ZPUSHNAME, ZFROMJID, ZCHATSESSION, ZGROUPMEMBER, ZMEDIAITEM);
CREATE TABLE ZWACHATSESSION(Z_PK INTEGER PRIMARY KEY, ZPARTNERNAME, ZSESSIONTYPE, ZCONTACTJID);
CREATE TABLE ZWAGROUPMEMBER(Z_PK INTEGER PRIMARY KEY, ZCONTACTNAME, ZFIRSTNAME, ZMEMBERJID);
CREATE TABLE ZWAMEDIAITEM(Z_PK INTEGER PRIMARY KEY, ZTITLE, ZMEDIALOCALPATH, ZMOVIEDURATION);
CREATE TABLE ZWAPROFILEPUSHNAME(ZJID, ZPUSHNAME);
INSERT INTO ZWACHATSESSION VALUES(1, 'Sam', 0, '1@s.whatsapp.net');
"""
# fails on any file that contains BAD, like a whisper crash that stops the whole batch
WHISPER = """#!/bin/sh
while [ $# -gt 0 ]; do
  if [ "$1" = -f ]; then shift; grep -q BAD "$1" && exit 1; cp "$1" "$1.txt"; fi
  shift
done
"""
FFMPEG = """#!/bin/sh
while [ $# -gt 1 ]; do [ "$1" = -i ] && in="$2"; shift; done
cp "$in" "$1"
"""


class Exporter(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.src = self.home / "Library/Group Containers/group.net.whatsapp.WhatsApp.shared"
        (self.src / "Message").mkdir(parents=True)
        self.out, self.state = self.home / "out", self.home / ".my-tasks/state.json"
        self.new_db()

    def new_db(self):
        db = self.src / "ChatStorage.sqlite"
        if db.exists():
            self.con.close()
            db.unlink()
        self.con = sqlite3.connect(db)
        self.con.executescript(SCHEMA)

    def msg(self, pk, text, days_ago=0.0, audio=None):
        if audio:
            self.con.execute("INSERT INTO ZWAMEDIAITEM VALUES(?, NULL, ?, 42)", (pk, audio))
        self.con.execute("INSERT INTO ZWAMESSAGE VALUES(?, ?, 0, ?, ?, NULL, NULL, 1, NULL, ?)",
                         (pk, time.time() - 978307200 - days_ago * 86400, 3 if audio else 0, text, pk if audio else None))
        self.con.commit()

    def install_whisper(self):
        for path, body in (("bin/whisper-cli", WHISPER), ("bin/ffmpeg", FFMPEG), (".my-tasks/models/ggml-large-v3-turbo.bin", "")):
            f = self.home / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(body)
            f.chmod(0o755)

    def run_it(self, *args):
        env = {"HOME": str(self.home), "MYTASKS_OUT": str(self.out), "PATH": f"{self.home / 'bin'}:/usr/bin:/bin"}
        r = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def text(self, folder="new"):
        return "\n".join(f.read_text(encoding="utf-8") for f in sorted((self.out / folder).glob("*.txt")))

    def test_rebuilt_database_with_lower_ids(self):
        self.msg(1000, "before", 1)
        self.run_it("--first-run", "30")
        self.new_db()
        self.msg(1, "before", 1.01)
        self.msg(2, "after reinstall")
        self.run_it()
        self.assertEqual(self.text().count("after reinstall"), 1)
        self.assertNotIn("before", self.text())
        self.msg(3, "next one")
        self.run_it()
        self.assertEqual(self.text().count("after reinstall"), 1)
        self.assertIn("next one", self.text())

    def test_rebuilt_database_that_grew_past_the_last_id(self):
        self.msg(5, "before", 1)
        self.run_it("--first-run", "30")
        self.new_db()
        self.msg(2, "after reinstall")
        for pk in range(3, 9):
            self.msg(pk, "old", 100 + pk)
        self.run_it()
        self.assertIn("after reinstall", self.text())
        self.assertNotIn("old", self.text())

    def test_first_run_before_whatsapp_synced(self):
        self.run_it("--first-run", "30")
        self.msg(1, "ancient", 900)
        self.msg(2, "last week", 7)
        self.run_it()
        self.assertIn("last week", self.text())
        self.assertNotIn("ancient", self.text())

    def test_state_file_from_the_first_version(self):
        self.msg(1000, "seen", 1)
        self.state.parent.mkdir(parents=True)
        self.state.write_text(json.dumps({"last_pk": 1000, "last_run": time.strftime("%Y-%m-%dT%H:%M:%S")}))
        self.msg(1001, "fresh")
        self.run_it()
        self.assertIn("fresh", self.text())
        self.assertNotIn("seen", self.text())

    def test_history_sync_is_skipped_and_reported(self):
        self.msg(1, "first", 1)
        self.run_it("--first-run", "30")
        self.msg(2, "ancient", 900)
        self.msg(3, "arrived late", 3)
        out = self.run_it()
        self.assertNotIn("ancient", self.text())
        self.assertIn("arrived late", self.text())
        self.assertIn("1 old messages", out)

    def test_two_runs_at_once_keep_both_files(self):
        self.msg(1, "first", 1)
        self.run_it("--first-run", "30")
        for pk in (2, 3, 4):
            self.msg(pk, f"message {pk}")
            self.run_it()
        for pk in (2, 3, 4):
            self.assertIn(f"message {pk}", self.text())

    def test_failed_voice_note_is_retried_and_does_not_block_others(self):
        self.install_whisper()
        (self.src / "Message/bad.opus").write_text("BAD")
        (self.src / "Message/good.opus").write_text("send the contract")
        self.msg(1, None, audio="bad.opus")
        self.msg(2, None, audio="good.opus")
        out = self.run_it("--first-run", "30")
        self.assertIn("1 voice notes transcribed", out)
        self.assertIn("1 voice notes not transcribed yet", out)
        self.assertIn("[voice note 0:42] send the contract", self.text("history"))
        (self.src / "Message/bad.opus").write_text("call the bank")
        self.assertNotIn("not transcribed yet", self.run_it())
        self.assertIn("[voice note 0:42] call the bank", self.text())
        self.run_it()
        self.assertEqual(self.text().count("call the bank"), 1)

    def test_voice_note_downloaded_later(self):
        self.install_whisper()
        self.msg(1, None, audio="late.opus")
        self.run_it("--first-run", "30")
        self.assertFalse((self.out / "new").exists())
        (self.src / "Message/late.opus").write_text("book the room")
        self.run_it()
        self.assertIn("book the room", self.text())

    def test_reused_id_does_not_get_the_old_transcript(self):
        self.install_whisper()
        (self.src / "Message/a.opus").write_text("old words")
        self.msg(1, None, 1, audio="a.opus")
        self.run_it("--first-run", "30")
        self.new_db()
        (self.src / "Message/a.opus").write_text("new words")
        self.msg(1, None, audio="a.opus")
        self.run_it()
        self.assertIn("new words", self.text())
        self.assertNotIn("old words", self.text())


if __name__ == "__main__":
    unittest.main()
