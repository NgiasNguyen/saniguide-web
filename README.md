# Minimal Excel Upload Web Server – Instructions

## 1. Requirements
- Python 3.9+
- Install dependencies:
  ```bash
  pip install fastapi uvicorn sqlite-utils jinja2 python-multipart
  ```

---

## 2. Start the Server
Run the script (must be in the same folder as `upload_server.py`):

```bash
uvicorn upload_server:api --reload --port 8000
```

The server will listen at:
- `http://127.0.0.1:8000` (localhost only)
- `http://<your_LAN_IP>:8000` (accessible from other devices on the same network)

To run on LAN (so other devices in the same WiFi/network can access):

```bash
uvicorn upload_server:api --host 0.0.0.0 --port 8000
```

Then tell other devices to open:

```
http://<your_LAN_IP>:8000
```

*(Replace `<your_LAN_IP>` with your computer’s IP address, e.g. `192.168.1.42`)*

---

## 3. Health Check
Open in browser or run:

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{"status": "ok"}
```

---

## 4. Upload a File (device side)
Devices upload using a **shared secret**.  
You can provide the secret via HTTP header or form field.

### From own device:
```bash
curl -X POST "http://127.0.0.1:8000/api/files/upload" \
  -H "X-Device-Secret: devicesecret123" \
  -F "room_id=<Room_id>" \
  -F "group_id=<Group_id>" \
  -F "day=<date>" \
  -F "report_type=<Report_type>" \
  -F "file=@/path/to/file.xlsx"
```

### From other devices:
```bash
curl -X POST "http://<your_LAN_IP>:8000/api/files/upload" \
  -H "X-Device-Secret: devicesecret123" \
  -F "room_id=<Room_id>" \
  -F "group_id=<Group_id>" \
  -F "day=<date>" \
  -F "report_type=<Report_type>" \
  -F "file=@/path/to/file.xlsx"
```

If successful, response will look like:

```json
{"status":"ok","stored_filename":"<random_id>.xlsx"}
```

📂 Files are stored in the `uploads/` folder.

---

## 5. Web UI (user side)
- Open browser:
  - `http://127.0.0.1:8000/login`
  - or (from LAN) `http://<your_LAN_IP>:8000/login`

- **Login credentials (default):**
  - Username: `admin`
  - Password: `admin123`

*(These are defined inside `upload_server.py` — change them there if needed.)*

- After login, you will see a table of uploaded files.
- Filter by `room_id`, `group_id`, `day`, or `report_type`.
- Click **Download** to get the original Excel file.
