@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist app.py (
  echo Восстановление app.py из исходных частей...
  py -3 restore_app.py
  if errorlevel 1 (
    echo Не удалось восстановить app.py.
    pause
    exit /b 1
  )
)
if not exist .venv\Scripts\python.exe (
  echo Создание виртуального окружения...
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Не удалось создать окружение. Проверьте установку Python 3.10+.
    pause
    exit /b 1
  )
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Не удалось установить библиотеки экспорта. Проверьте подключение к интернету.
  pause
  exit /b 1
)
python app.py
pause
