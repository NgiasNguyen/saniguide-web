@echo off
setlocal

REM --- Configuration ---
set URL=http://127.0.0.1/api/files/upload
set SECRET=devicesecret123
set ROOM_ID=101
set GROUP_ID=G1

REM --- Upload files ---
curl -X POST "%URL%" ^
  -H "X-Device-Secret: %SECRET%" ^
  -F "room_id=%ROOM_ID%" ^
  -F "group_id=%GROUP_ID%" ^
  -F "day=2025-09-22" ^
  -F "report_type=daily" ^
  -F "file=@2025-09-22.xlsx"

curl -X POST "%URL%" ^
  -H "X-Device-Secret: %SECRET%" ^
  -F "room_id=%ROOM_ID%" ^
  -F "group_id=%GROUP_ID%" ^
  -F "day=2025-09-21" ^
  -F "report_type=daily" ^
  -F "file=@2025-09-21.xlsx"

curl -X POST "%URL%" ^
  -H "X-Device-Secret: %SECRET%" ^
  -F "room_id=%ROOM_ID%" ^
  -F "group_id=%GROUP_ID%" ^
  -F "day=2025-09-20" ^
  -F "report_type=daily" ^
  -F "file=@2025-09-20.xlsx"

echo Done uploading files.
pause
