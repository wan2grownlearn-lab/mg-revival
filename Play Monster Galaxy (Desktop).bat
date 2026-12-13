@echo off
rem Starts the local Monster Galaxy server and opens the game in the Ruffle desktop player
rem (smoother than the browser, 4x anti-aliasing). Keep this window open while you play.
rem For an even sharper picture, change "--quality", "high" in tools\play_desktop.py to "best" or "high8x8".
cd /d "%~dp0"
start "" /b py -I tools\play_desktop.py
py -I server\server.py
pause
