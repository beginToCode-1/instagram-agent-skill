@echo off
rem Opens the RevGrit Instagram dashboard. Keep this window open: the scheduler and automations run while it is.
start "" http://127.0.0.1:8787
"C:\Program Files\Python314\python.exe" "%~dp0ig\server.py"
