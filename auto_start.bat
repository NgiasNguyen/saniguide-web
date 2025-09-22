
@echo off
cd C:\Users\sanig\Saniguide\Upload_server
call venv\Scripts\activate
start ⁦http://127.0.0.1:8000⁩

:loop
uvicorn upload_server:api --host 0.0.0.0 --port 8000 --reload
timeout /t 5 >nul
goto loop

