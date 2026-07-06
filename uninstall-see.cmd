@echo off
setlocal
python "%~dp0scripts\uninstall_see_command.py" "%~dp0see.py" %*
endlocal
