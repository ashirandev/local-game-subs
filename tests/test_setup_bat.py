# -*- coding: utf-8 -*-
"""setup.bat gets past "is Python here?" whatever kind of program `python` turns out to be.

WHY. A player on an RTX 5070 laptop double-clicked setup.bat and the window closed at once, with
not one word in it (his video, 14 Oct 2026). Every way out of setup.bat ends at `pause`, so a
silent close means cmd stopped reading the file before the first echo -- and the first thing it
runs is `python --version`.

When `python` is a batch file, which is what pyenv-win puts on PATH, cmd hands the rest of the run
to it and never comes back: running a .bat from a .bat without `call` is a jump, not a call.
Measured here with setup.bat's own bytes and a python.bat shaped like pyenv's: no output, exit 0,
no .venv. With `call` the same run creates .venv and goes on to the packages. `call` changes
nothing when python is a real .exe.

The line endings were measured too, because the repo stores .bat files with LF and cmd is known
to lose labels in LF files: every `goto` in setup.bat, play.bat and tune.bat found its label.

These run cmd.exe, so they need Windows. The fake python never makes a real environment: it puts
where.exe where the private Python would be, which fails the package step in well under a second.
That keeps the file fast enough to run under every mutant.

NO PYTHON AT ALL (13 Dec 2026). Two players in one day wrote to the owner that setup "wanted a
key". It wanted nothing: Windows' own `pause` says "Press any key to continue", and the step before
it, the Python installer's PATH box, is the one they could not do. So setup now offers to install
Python itself with that box ticked, after checking the download is signed by the Python Software
Foundation, and every wait says in Thai and English that it only wants Enter. The fake curl here
never touches the network: it writes junk, or a copy of a file that IS signed by the PSF (this
machine's own python.exe), so the signature check is exercised both ways. LOCALAPPDATA and
ProgramFiles point into the temp folder, so the Python on the machine running the tests is not
found by the look-where-the-installer-puts-it step.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETUP = os.path.join(ROOT, "setup.bat")
SYSTEM = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")

# A python.bat shaped like pyenv-win's shim. For `-m venv <dir>` it makes <dir>\Scripts\python.exe
# out of where.exe, so setup.bat carries on to the package step and fails there, fast.
SHIM = "\r\n".join([
    "@echo off",
    'if /i "%~1"=="-m" if /i "%~2"=="venv" (',
    '  mkdir "%~3\\Scripts" 2>nul',
    '  copy /y "%SystemRoot%\\System32\\where.exe" "%~3\\Scripts\\python.exe" >nul',
    ")",
    "exit /b 0",
    ""])

# curl as setup.bat calls it: -L --fail --retry 3 --output <file> <url>. Records the call, then
# copies FAKE_CURL_FROM to <file>, writes junk there, or fails like a dropped connection.
CURL = "\r\n".join([
    "@echo off",
    'echo %* > "%FAKE_CURL_LOG%"',
    'if "%FAKE_CURL_MODE%"=="fail" exit /b 22',
    'if "%FAKE_CURL_MODE%"=="copy" (',
    '  copy /y "%FAKE_CURL_FROM%" "%~6" >nul',
    "  exit /b 0",
    ")",
    'echo not an installer > "%~6"',
    "exit /b 0",
    ""])
POWERSHELL_DIR = os.path.join(SYSTEM, "WindowsPowerShell", "v1.0")


@unittest.skipUnless(os.name == "nt", "setup.bat runs under cmd.exe")
class SetupBat(unittest.TestCase):

    def run_setup(self, with_shim, shim_name="python.bat", answer=None, curl=None, curl_from=None,
                  installed=None):
        d = tempfile.mkdtemp(prefix="gamesubs_setup_")
        self.addCleanup(shutil.rmtree, d, True)
        game, shim = os.path.join(d, "game"), os.path.join(d, "shim")
        local, progs = os.path.join(d, "local"), os.path.join(d, "progs")
        os.makedirs(game)
        os.makedirs(shim)
        os.makedirs(local)
        os.makedirs(progs)
        # the bytes a player gets: .gitattributes says eol=lf, so the zip GitHub serves has LF endings
        # whatever this checkout has
        with open(SETUP, "rb") as src, open(os.path.join(game, "setup.bat"), "wb") as dst:
            dst.write(src.read().replace(b"\r\n", b"\n"))
        shutil.copytree(os.path.join(ROOT, "th"), os.path.join(game, "th"))
        if with_shim:
            with open(os.path.join(shim, shim_name), "w", newline="") as f:
                f.write(SHIM)
        # always there, so the real curl.exe in System32 is never what answers
        with open(os.path.join(shim, "curl.bat"), "w", newline="") as f:
            f.write(CURL)
        if installed:
            where = os.path.join(local, "Programs", "Python", installed)
            os.makedirs(where)
            shutil.copy(os.path.join(SYSTEM, "where.exe"), os.path.join(where, "python.exe"))
        path = os.pathsep.join([shim, SYSTEM, os.path.dirname(SYSTEM), POWERSHELL_DIR])
        log = os.path.join(d, "curl.log")
        env = dict(os.environ, PATH=path, PIP_NO_INDEX="1", LOCALAPPDATA=local, ProgramFiles=progs,
                   FAKE_CURL_LOG=log, FAKE_CURL_MODE=curl or "junk", FAKE_CURL_FROM=curl_from or "")
        env.pop("PYTHONPATH", None)
        # the full path, as a double-click passes it: a bare name depends on whether cmd may look in
        # the current folder (NoDefaultCurrentDirectoryInExePath), which is not what is under test
        p = subprocess.run(["cmd", "/c", os.path.join(game, "setup.bat")], cwd=game, env=env,
                           input=(answer or "").encode(), capture_output=True, timeout=60)
        out = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
        self.curl_called = os.path.exists(log)
        return out, game

    def test_a_python_that_is_a_batch_file_hands_the_run_back(self):
        out, game = self.run_setup(with_shim=True)
        self.assertTrue(out.strip(), "setup.bat ended without printing anything: the window just closes")
        self.assertIn("Creating a private Python", out)
        self.assertTrue(os.path.isfile(os.path.join(game, ".venv", "Scripts", "python.exe")))
        # the line after `python -m venv`: proves the venv step came back too, not only the check
        self.assertIn("Installing the five packages", out)

    def test_python_installed_without_path_is_found_through_py(self):
        # a player, 15 Oct 2026: Python installed, `python` not found, and the installer he ran had no
        # "Add Python to PATH" box to tick. Python's launcher `py` is on PATH in that case.
        out, game = self.run_setup(with_shim=True, shim_name="py.bat")
        self.assertNotIn("Python is not installed", out)
        self.assertIn("Creating a private Python", out)
        self.assertTrue(os.path.isfile(os.path.join(game, ".venv", "Scripts", "python.exe")))
        self.assertIn("Installing the five packages", out)

    def assert_waits_for_enter_in_both_languages(self, out):
        # Windows' "Press any key" is what players read as "it wants a key"
        self.assertNotIn("Press any key", out)
        self.assertIn("Press ENTER to close this window.", out)
        self.assertIn("กด Enter เพื่อปิดหน้าต่างนี้", out)

    def assert_says_how_to_do_it_by_hand(self, out):
        # python.org's big button gives the install manager, which has no PATH box (a player, 1 Dec
        # 2026): the message names the classic installer and the box by the words on its screen
        self.assertIn("https://www.python.org/ftp/python/3.15.2/python-3.15.2-amd64.exe", out)
        self.assertIn('tick "Add python.exe to PATH"', out)
        self.assertIn("ติ๊กช่อง", out)
        self.assertNotIn("python.org/downloads", out)

    def test_no_python_offers_to_install_it_and_n_leaves_everything_alone(self):
        out, game = self.run_setup(with_shim=False, answer="N\n")
        self.assertIn("Python is not on this PC yet", out)
        self.assertIn("ยังไม่มี Python ในเครื่องนี้", out)
        self.assertFalse(self.curl_called, "typing N still downloaded")
        self.assert_says_how_to_do_it_by_hand(out)
        self.assert_waits_for_enter_in_both_languages(out)
        self.assertFalse(os.path.exists(os.path.join(game, ".venv")))

    def test_a_download_that_fails_says_so_and_leaves_no_file(self):
        out, game = self.run_setup(with_shim=False, answer="\n", curl="fail")
        self.assertTrue(self.curl_called, "pressing Enter did not download")
        self.assertIn("The download did not finish", out)
        self.assert_says_how_to_do_it_by_hand(out)
        self.assert_waits_for_enter_in_both_languages(out)
        self.assertEqual([f for f in os.listdir(game) if f.endswith(".exe")], [])

    def test_a_download_not_signed_by_python_is_deleted_and_never_run(self):
        out, game = self.run_setup(with_shim=False, answer="\n", curl="junk")
        self.assertTrue(self.curl_called)
        self.assertIn("could not be confirmed as signed by the Python Software", out)
        self.assertNotIn("Installing Python for this Windows user", out)
        self.assert_says_how_to_do_it_by_hand(out)
        self.assert_waits_for_enter_in_both_languages(out)
        self.assertEqual([f for f in os.listdir(game) if f.endswith(".exe")], [])

    def test_a_download_signed_by_someone_else_is_refused_too(self):
        # where.exe is validly signed, by Microsoft: a valid signature is not enough, it must be the PSF's
        out, game = self.run_setup(with_shim=False, answer="\n", curl="copy",
                                   curl_from=os.path.join(SYSTEM, "where.exe"))
        self.assertIn("could not be confirmed as signed by the Python Software", out)
        self.assertNotIn("Installing Python for this Windows user", out)
        self.assertEqual([f for f in os.listdir(game) if f.endswith(".exe")], [])

    def test_a_download_signed_by_python_but_changed_since_is_refused(self):
        # the PSF's certificate is still on a file that was changed after signing; only the check of
        # the signature itself (Status Valid) tells the two apart. One letter of the version text is
        # changed, so the copy still runs if a broken check lets it through, instead of crashing.
        signed = self.psf_signed_python()
        d = tempfile.mkdtemp(prefix="gamesubs_tampered_")
        self.addCleanup(shutil.rmtree, d, True)
        tampered = os.path.join(d, "python.exe")
        with open(signed, "rb") as f:
            blob = bytearray(f.read())
        at = blob.find("Python Software Foundation".encode("utf-16-le"))
        self.assertGreater(at, 0, "no version text to change in %s" % signed)
        blob[at] = ord("p")
        with open(tampered, "wb") as f:
            f.write(blob)
        out, game = self.run_setup(with_shim=False, answer="\n", curl="copy", curl_from=tampered)
        self.assertIn("could not be confirmed as signed by the Python Software", out)
        self.assertNotIn("Installing Python for this Windows user", out)
        self.assertEqual([f for f in os.listdir(game) if f.endswith(".exe")], [])

    def psf_signed_python(self):
        signed = os.path.join(os.path.dirname(sys.executable), "python.exe")
        check = subprocess.run(
            [os.path.join(POWERSHELL_DIR, "powershell.exe"), "-NoProfile", "-Command",
             "(Get-AuthenticodeSignature -LiteralPath '%s').SignerCertificate.Subject" % signed],
            capture_output=True, text=True)
        if "Python Software Foundation" not in check.stdout:
            self.skipTest("this machine's python.exe is not a python.org build, so not PSF-signed")
        return signed

    def test_the_installer_is_asked_for_path_ticked_and_no_admin(self):
        # what the installer is told cannot be watched without installing Python, so it is read:
        # PrependPath=1 is the box players missed; the two AllUsers=0 keep it to this Windows user,
        # which needs no administrator prompt; /passive shows progress and asks nothing
        with open(SETUP, encoding="ascii") as f:
            line = [l for l in f if l.startswith('start "" /wait "%PYEXE%"')]
        self.assertEqual(len(line), 1)
        for word in ("/passive", "PrependPath=1", "InstallAllUsers=0", "InstallLauncherAllUsers=0"):
            self.assertIn(word, line[0].split())

    def test_a_download_signed_by_python_is_run_and_then_deleted(self):
        # a copy of this machine's own python.exe is signed by the PSF, so it passes the check and
        # is run; it is not an installer, so nothing appears where Python goes, and setup says so
        # instead of carrying on as if it worked
        signed = self.psf_signed_python()
        out, game = self.run_setup(with_shim=False, answer="\n", curl="copy", curl_from=signed)
        self.assertNotIn("could not be confirmed", out)
        self.assertIn("Installing Python for this Windows user", out)
        self.assertIn("Python is not where it should be", out)
        self.assert_says_how_to_do_it_by_hand(out)
        self.assert_waits_for_enter_in_both_languages(out)
        self.assertEqual([f for f in os.listdir(game) if f.endswith(".exe")], [])

    def test_python_installed_without_path_or_launcher_is_found_where_it_was_put(self):
        out, game = self.run_setup(with_shim=False, installed="Python313")
        self.assertNotIn("Python is not on this PC yet", out)
        self.assertFalse(self.curl_called)
        # it went past "is Python here?" with the one it found; that stand-in cannot make a venv
        self.assertIn("Creating a private Python", out)


class TheLaunchersStayAscii(unittest.TestCase):
    """cmd loses its place in an LF-ended batch file that holds multi-byte characters: setup.bat with
    its Thai written inline ran 11 fragments of lines as commands (13 Dec 2026). Thai goes in th\."""

    def test_every_bat_is_ascii(self):
        for name in sorted(os.listdir(ROOT)):
            if name.lower().endswith(".bat"):
                with open(os.path.join(ROOT, name), "rb") as f:
                    for n, line in enumerate(f.read().split(b"\n"), 1):
                        self.assertTrue(all(b < 128 for b in line),
                                        "%s line %d is not ASCII: %r" % (name, n, line[:60]))

    def test_every_thai_line_a_bat_prints_is_there(self):
        import re
        for name in ("setup.bat", "play.bat", "tune.bat"):
            with open(os.path.join(ROOT, name), encoding="ascii") as f:
                wanted = re.findall(r'type "%~dp0th\\([a-z_]+)\.txt"', f.read())
            self.assertTrue(wanted, name)
            for w in wanted:
                path = os.path.join(ROOT, "th", w + ".txt")
                self.assertTrue(os.path.isfile(path), "%s prints th\\%s.txt, which is not there" % (name, w))
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                self.assertTrue(text.endswith("\n"), "th\\%s.txt must end with a newline" % w)
                self.assertFalse(text.startswith("\ufeff"), "th\\%s.txt must not start with a BOM" % w)


if __name__ == "__main__":
    unittest.main()
