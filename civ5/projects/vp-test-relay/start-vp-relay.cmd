@echo off
setlocal
call "%~dp0vp-relay-python.cmd" "%~dp0setup_vp_relay.py" --check
if errorlevel 1 (
  echo Relay configuration is missing or incomplete. Running setup. 1>&2
  call "%~dp0vp-relay-python.cmd" "%~dp0setup_vp_relay.py"
  if errorlevel 1 exit /b 1
)

call "%~dp0vp-relay-python.cmd" "%~dp0vp_test_relay.py"
exit /b %ERRORLEVEL%
