@echo off
setlocal

if "%~1"=="" (
  echo Usage: vp-relay-python.cmd ^<python-script^> 1>&2
  exit /b 2
)

set "VP_RELAY_CONDA="
if defined CONDA_EXE if exist "%CONDA_EXE%" set "VP_RELAY_CONDA=%CONDA_EXE%"

for %%P in (
  "%LOCALAPPDATA%\miniconda3\condabin\conda.bat"
  "%LOCALAPPDATA%\miniconda3\Scripts\conda.exe"
  "%LOCALAPPDATA%\miniforge3\condabin\conda.bat"
  "%LOCALAPPDATA%\miniforge3\Scripts\conda.exe"
  "%LOCALAPPDATA%\mambaforge\condabin\conda.bat"
  "%LOCALAPPDATA%\mambaforge\Scripts\conda.exe"
  "%USERPROFILE%\miniconda3\condabin\conda.bat"
  "%USERPROFILE%\miniconda3\Scripts\conda.exe"
  "%USERPROFILE%\miniforge3\condabin\conda.bat"
  "%USERPROFILE%\miniforge3\Scripts\conda.exe"
  "%USERPROFILE%\mambaforge\condabin\conda.bat"
  "%USERPROFILE%\mambaforge\Scripts\conda.exe"
  "%LOCALAPPDATA%\anaconda3\condabin\conda.bat"
  "%LOCALAPPDATA%\anaconda3\Scripts\conda.exe"
  "%USERPROFILE%\anaconda3\condabin\conda.bat"
  "%USERPROFILE%\anaconda3\Scripts\conda.exe"
  "%ProgramData%\miniconda3\condabin\conda.bat"
  "%ProgramData%\miniconda3\Scripts\conda.exe"
  "%ProgramData%\anaconda3\condabin\conda.bat"
  "%ProgramData%\anaconda3\Scripts\conda.exe"
) do if not defined VP_RELAY_CONDA if exist "%%~P" set "VP_RELAY_CONDA=%%~P"

if not defined VP_RELAY_CONDA for /f "delims=" %%P in ('where conda.bat 2^>nul') do if not defined VP_RELAY_CONDA set "VP_RELAY_CONDA=%%P"
if not defined VP_RELAY_CONDA for /f "delims=" %%P in ('where conda.exe 2^>nul') do if not defined VP_RELAY_CONDA set "VP_RELAY_CONDA=%%P"

if not defined VP_RELAY_CONDA (
  echo Could not find the Windows Conda installation. Install Conda or add conda.bat/conda.exe to PATH. 1>&2
  exit /b 2
)

call "%VP_RELAY_CONDA%" run --no-capture-output -n vp-ap python "%~1" %~2
exit /b %ERRORLEVEL%
