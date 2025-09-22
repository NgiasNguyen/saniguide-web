
@echo off
cd C:\Users\sanig\Saniguide\Upload_server
call venv\Scripts\activate

:loop
uvicorn upload_server:api --host 0.0.0.0 --port 80 --reload
timeout /t 5 >nul
goto loop

