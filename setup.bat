@echo off
REM Double-click this once. Everything it installs stays inside THIS folder:
REM
REM   .venv\          a private Python with the three packages this needs
REM   models\         the model and its vision projector
REM   llama.cpp\      the program that runs the model
REM
REM Nothing is written to your home folder, your registry, or your system Python. Uninstalling
REM is deleting this folder. Safe to run again -- every step skips or resumes.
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
if errorlevel 1 (
  echo Python is not installed, or it was installed without "Add python.exe to PATH".
  echo.
  echo Get the classic installer, which still has that box:
  echo   https://www.python.org/ftp/python/3.15.2/python-3.15.2-amd64.exe
  echo On its first screen, tick "Add python.exe to PATH" at the bottom, then click Install Now.
  echo Any Python from 3.11 to 3.15 works. Then double-click this file again.
  echo.
  pause
  exit /b 1
)
set BASEPY=py
:havepython

if exist "%VENVPY%" goto haveenv
echo Creating a private Python inside this folder ^(.venv^)...
call %BASEPY% -m venv "%~dp0.venv"
if errorlevel 1 (
  echo Could not create the virtual environment.
  echo.
  pause
  exit /b 1
)
:haveenv

echo Installing the five packages this needs, into .venv only...
"%VENVPY%" -m pip install --quiet --disable-pip-version-check --upgrade pip
"%VENVPY%" -m pip install --quiet --disable-pip-version-check mss numpy Pillow uharfbuzz freetype-py
if errorlevel 1 (
  echo Installing the packages failed. Check your internet connection and run this again.
  echo.
  pause
  exit /b 1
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
echo.
pause

:quiet
