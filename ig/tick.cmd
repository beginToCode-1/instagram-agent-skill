@echo off
rem Run every 5 minutes by Task Scheduler: publishes due posts, runs comment-to-DM automations. Log: ig\tick.log
"C:\Program Files\Python314\python.exe" "%~dp0ig.py" tick >nul
