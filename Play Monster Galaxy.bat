@echo off
rem Starts the local Monster Galaxy server and opens the game in your browser.
rem Keep this window open while you play; close it to stop the server.
cd /d "%~dp0"
start "" http://127.0.0.1:8000/play.html
py -I server\server.py
pause
