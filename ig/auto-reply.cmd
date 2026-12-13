@echo off
rem Optional: AI replies to new comments with no one at the keyboard (uses your Claude Code login).
cd /d "%~dp0.."
claude -p "/ig-reply auto" --allowedTools "Bash(python ig/ig.py *)" "Read" >> ig\auto-reply.log 2>&1
