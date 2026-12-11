@echo off
cd /d "%~dp0"
echo Open http://127.0.0.1:8766 in your browser.
echo Close this window or press Ctrl+C to stop the preview.
node scripts\serve.cjs
pause
