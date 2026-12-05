@echo off
setlocal
call "%~dp0vp-relay-python.cmd" "%~dp0setup_vp_relay.py"
exit /b %ERRORLEVEL%
