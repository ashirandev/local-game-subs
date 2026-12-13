@echo off
REM Double-click this once. Everything it installs stays inside THIS folder:
REM
REM   .venv\          a private Python with the three packages this needs
REM   models\         the model and its vision projector
REM   llama.cpp\      the program that runs the model
REM
REM Nothing is written to your home folder, your registry, or your system Python. Uninstalling
REM is deleting this folder. Safe to run again -- every step skips or resumes.
REM The one exception is Python itself: when there is none, this offers to install the official one
REM from python.org for this Windows user, and does it only if the person presses Enter.
REM
REM Players read "Press any key" from `pause` as "it wants a key" (two in one day, 13 Dec 2026, both
REM asked the owner for one), so every wait says in Thai and English that it only wants Enter, and
REM `pause` itself is silenced. The Thai lines live in th\*.txt and are printed with `type`, on code
REM page UTF-8: Thai written in this file breaks it, because cmd loses its place in an LF-ended
REM batch file that holds multi-byte characters and runs fragments of lines as commands (measured
REM 13 Dec 2026: the same file with CRLF ran clean, with LF it ran 11 fragments). This repo stores
REM .bat files with LF, so they stay ASCII; tests\test_setup_bat.py holds them to it.
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONPATH=%~dp0src;%PYTHONPATH%
set PYTHONIOENCODING=utf-8
set VENVPY=%~dp0.venv\Scripts\python.exe

REM `call`, because `python` can be a batch file (pyenv-win puts one on PATH). Run without `call`,
REM cmd hands the rest of this file to it and never comes back: the window closes without a word.
set BASEPY=python
call python --version >nul 2>&1
if not errorlevel 1 goto havepython
REM Python's own launcher, `py`, is there even when "Add Python to PATH" was left unticked, and the
REM newer Python install manager has no such box at all (a player on 15 Oct 2026: Python installed,
REM `python` not found). <nul: if it asks a question, it gets an answer instead of a hidden wait. The
REM install manager downloads a Python on its first run, so say something before a silent minute.
REM The message below names the classic installer by its full address: python.org's big download
REM button now gives the install manager, which has no PATH box to tick (a player, 1 Dec 2026).
echo Looking for Python ^(the first run may download it, which can take a minute^)...
call py --version <nul >nul 2>&1
if errorlevel 1 goto knownplaces
set BASEPY=py
goto havepython

REM Installed without the PATH box and without the launcher: look where the installer puts it.
:knownplaces
for %%v in (315 314 313 312 311) do (
  if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe" (
    set BASEPY="%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe"
    goto havepython
  )
  if exist "%ProgramFiles%\Python%%v\python.exe" (
    set BASEPY="%ProgramFiles%\Python%%v\python.exe"
    goto havepython
  )
)

REM No Python. The step players got stuck on was the installer's PATH box (a player, 1 Dec 2026,
REM and the two on 13 Dec), so this runs the installer itself with that box already ticked.
REM The file is checked to be signed by the Python Software Foundation before it is run.
set "PYURL=https://www.python.org/ftp/python/3.15.2/python-3.15.2-amd64.exe"
set "PYEXE=%~dp0python-3.15.2-amd64.exe"
echo.
echo   Python is not on this PC yet, and this program needs it.
type "%~dp0th\no_python.txt"
echo.
echo   Press ENTER and this window downloads Python 3.15.2 from python.org ^(about 38 MB^)
echo   and installs it for you, with "Add python.exe to PATH" already ticked.
type "%~dp0th\offer_python.txt"
echo.
set GO=
type "%~dp0th\ask_python.txt"
set /p GO=  Press ENTER to install it, or type N and press ENTER to stop: 
if /i "%GO%"=="N" goto manualpython

echo.
echo   Downloading Python from python.org...
type "%~dp0th\downloading.txt"
call curl -L --fail --retry 3 --output "%PYEXE%" "%PYURL%"
if errorlevel 1 (
  del "%PYEXE%" >nul 2>&1
  echo.
  echo   The download did not finish. Check the internet connection.
  type "%~dp0th\download_failed.txt"
  goto manualpython
)
set "GS_PYEXE=%PYEXE%"
powershell -NoProfile -Command "$s = Get-AuthenticodeSignature -LiteralPath $env:GS_PYEXE; if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -like 'CN=Python Software Foundation,*') { exit 0 } else { exit 1 }"
if errorlevel 1 (
  del "%PYEXE%" >nul 2>&1
  echo.
  echo   The file that came down could not be confirmed as signed by the Python Software
  echo   Foundation, so it was deleted without being run.
  type "%~dp0th\not_signed.txt"
  goto manualpython
)
echo.
echo   Installing Python for this Windows user. A small Python window shows the progress.
type "%~dp0th\installing.txt"
start "" /wait "%PYEXE%" /passive InstallAllUsers=0 InstallLauncherAllUsers=0 PrependPath=1 Include_test=0
del "%PYEXE%" >nul 2>&1
if exist "%LOCALAPPDATA%\Programs\Python\Python315\python.exe" (
  set BASEPY="%LOCALAPPDATA%\Programs\Python\Python315\python.exe"
  echo   Python is installed. Carrying on.
  type "%~dp0th\installed.txt"
  echo.
  goto havepython
)
echo.
echo   The Python installer finished, but Python is not where it should be.
type "%~dp0th\not_where.txt"

:manualpython
echo.
echo   You can install Python yourself from this link:
type "%~dp0th\by_hand_link.txt"
echo     %PYURL%
echo   On its first screen, tick "Add python.exe to PATH" at the bottom, then click Install Now.
type "%~dp0th\by_hand_tick.txt"
echo   Any Python from 3.11 to 3.15 works. Then close this window and double-click this file again.
type "%~dp0th\by_hand_again.txt"
goto closefail
:havepython

if exist "%VENVPY%" goto haveenv
echo Creating a private Python inside this folder ^(.venv^)...
call %BASEPY% -m venv "%~dp0.venv"
if errorlevel 1 (
  echo Could not create the virtual environment.
  goto closefail
)
:haveenv

echo Installing the five packages this needs, into .venv only...
"%VENVPY%" -m pip install --quiet --disable-pip-version-check --upgrade pip
"%VENVPY%" -m pip install --quiet --disable-pip-version-check mss numpy Pillow uharfbuzz freetype-py
if errorlevel 1 (
  echo Installing the packages failed. Check your internet connection and run this again.
  type "%~dp0th\packages_failed.txt"
  goto closefail
)
echo.

REM play.bat calls this on a first run and then starts immediately, so there is nothing for
REM a check or a "now press play" message to be useful for. NOT passed through to the
REM python side, which has never heard of it -- and `shift` would not help, because it does
REM not change %*.
set SKIPCHECK=
if /i "%~1"=="--no-check" (
  set SKIPCHECK=1
  "%VENVPY%" -u -X utf8 -m gamesubs setup
) else (
  "%VENVPY%" -u -X utf8 -m gamesubs setup %*
)
if errorlevel 1 goto done
if defined SKIPCHECK goto quiet

echo.
echo Now checking that your machine can actually run it...
echo.
"%VENVPY%" -u -X utf8 -m gamesubs check

:done
if defined SKIPCHECK goto quiet
echo.
echo When that says PASS, double-click play.bat, before you start the game.
echo play.bat opens the settings window: pick the model, font and colours, then press Start.
echo This setup window never opens it.
type "%~dp0th\then_play.txt"
echo.
echo   Press ENTER to close this window.
type "%~dp0th\close.txt"
pause >nul

:quiet
exit /b 0

:closefail
echo.
echo   Press ENTER to close this window.
type "%~dp0th\close.txt"
pause >nul
exit /b 1
