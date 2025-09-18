# ```markdown

# \# Saniguide Upload Server

# 

# Minimal web server for handling Excel file uploads, providing API endpoints and a simple web UI.

# 

# ---

# 

# \## Requirements

# 

# \- Python 3.9+

# \- Recommended: create a virtual environment (venv)

# 

# \### Windows

# ```bash

# python -m venv venv

# venv\\Scripts\\activate.bat

# ````

# 

# \### Mac / Linux

# 

# ```bash

# python3 -m venv venv

# source venv/bin/activate

# ```

# 

# \### Install dependencies

# 

# ```bash

# pip install -r requirements.txt

# ```

# 

# ---

# 

# \## Start the server

# 

# \### Local

# 

# ```bash

# python -m uvicorn upload\_server:api --reload --port 8000

# ```

# 

# Open: \[http://127.0.0.1:8000](http://127.0.0.1:8000)

# 

# \### LAN

# 

# ```bash

# python -m uvicorn upload\_server:api --host 0.0.0.0 --port 8000

# ```

# 

# Open: `http://<LAN\_IP>:8000`

# 

# ---

# 

# \## Health check

# 

# ```bash

# curl http://127.0.0.1:8000/health

# ```

# 

# Response:

# 

# ```json

# {"status": "ok"}

# ```

# 

# ---

# 

# \## Upload a file

# 

# Devices must include the shared secret (`devicesecret123`).

# 

# ```bash

# curl -X POST "http://<SERVER\_IP>:8000/api/files/upload" \\

# &nbsp; -H "X-Device-Secret: devicesecret123" \\

# &nbsp; -F "room\_id=<ROOM\_ID>" \\

# &nbsp; -F "group\_id=<GROUP\_ID>" \\

# &nbsp; -F "day=<DATE>" \\

# &nbsp; -F "report\_type=<REPORT\_TYPE>" \\

# &nbsp; -F "file=@<path/to/file.xlsx>"

# ```

# 

# \* `<SERVER\_IP>`: `127.0.0.1` or LAN IP

# \* `<ROOM\_ID>`: e.g. `101`

# \* `<GROUP\_ID>`: e.g. `G1`

# \* `<DATE>`: `YYYY-MM-DD`

# \* `<REPORT\_TYPE>`: `daily` or `periodic`

# \* `<path/to/file.xlsx>`: full path to the file

# 

# Response:

# 

# ```json

# {"status":"ok","stored\_filename":"<random\_id>.xlsx"}

# ```

# 

# Files are stored in `uploads/`.

# 

# ---

# 

# \## Web UI

# 

# Open browser:

# 

# \* \[http://127.0.0.1:8000/login](http://127.0.0.1:8000/login)

# \* or `http://<LAN\_IP>:8000/login`

# 

# Default login:

# 

# \* Username: `admin`

# \* Password: `admin123`

# 

# ---

# 

# \## Delete data

# 

# \### API delete

# 

# ```bash

# curl -X DELETE "http://127.0.0.1:8000/api/files/delete/<file\_id>" \\

# &nbsp; -H "X-Device-Secret: devicesecret123"

# ```

# 

# \### Remove all files

# 

# ```bash

# rm -rf uploads/\*

# ```

# 

# \### Clear database

# 

# ```bash

# sqlite3 files "DELETE FROM uploads;"

# ```

# 

# ```

# ```

# 

