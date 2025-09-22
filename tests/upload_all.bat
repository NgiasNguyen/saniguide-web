@echo off
setlocal enabledelayedexpansion

REM --- Configuration ---
set URL=http://127.0.0.1/api/files/upload
set SECRET=devicesecret123
set ROOM_ID=101
set GROUP_ID=G1

REM --- Loop through all .xlsx files ---
for %%f in (*.xlsx) do (
    set "filename=%%~nf"
    echo Uploading %%f with day=!filename! ...

    curl -s -X POST "%URL%" ^
      -H "X-Device-Secret: %SECRET%" ^
      -F "room_id=%ROOM_ID%" ^
      -F "group_id=%GROUP_ID%" ^
      -F "day=!filename!" ^
      -F "report_type=daily" ^
      -F "file=@%%f"

    echo.
)

echo Done uploading all Excel files.
pause
