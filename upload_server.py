# upload_server.py
import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import URLSafeSerializer

# ---------- Configuration (change as needed or via env) ----------
DEVICE_SHARED_SECRET = os.getenv("DEVICE_SHARED_SECRET", "devicesecret123")
UI_USERNAME = os.getenv("UI_USERNAME", "admin")
UI_PASSWORD = os.getenv("UI_PASSWORD", "admin123")
SECRET_KEY = os.getenv("SECRET_KEY", "replace-this-with-a-strong-secret")
SESSION_COOKIE = "session_token"
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
DB_PATH = Path(os.getenv("DB_PATH", "files.db"))

# Ensure upload dir exists
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Serializer for session cookie
serializer = URLSafeSerializer(SECRET_KEY, salt="session")

api = FastAPI(title="Minimal Excel Upload Server")

# Serve uploaded files (optional; downloads go through /download/{id} which uses FileResponse)
api.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# ---------- Database setup ----------
def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        """
    CREATE TABLE IF NOT EXISTS uploads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        stored_filename TEXT NOT NULL,
        original_filename TEXT NOT NULL,
        room_id TEXT,
        group_id TEXT,
        day TEXT,
        report_type TEXT,
        time TEXT,
        uploader TEXT,
        uploaded_at TEXT
    )
    """
    )
    con.commit()
    con.close()


init_db()

# ---------- Helpers ----------
def add_record(
    stored_filename: str,
    original_filename: str,
    room_id: Optional[str],
    group_id: Optional[str],
    day: Optional[str],
    report_type: Optional[str],
    time_val: Optional[str],
    uploader: str,
):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        """
    INSERT INTO uploads (stored_filename, original_filename, room_id, group_id, day, report_type, time, uploader, uploaded_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        (
            stored_filename,
            original_filename,
            room_id,
            group_id,
            day,
            report_type,
            time_val,
            uploader,
            datetime.utcnow().isoformat() + "Z",
        ),
    )
    con.commit()
    con.close()


def query_records(room_id=None, group_id=None, day=None, report_type=None):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    query = "SELECT id, stored_filename, original_filename, room_id, group_id, day, report_type, time, uploader, uploaded_at FROM uploads WHERE 1=1"
    params = []
    if room_id:
        query += " AND room_id = ?"
        params.append(room_id)
    if group_id:
        query += " AND group_id = ?"
        params.append(group_id)
    if day:
        query += " AND day = ?"
        params.append(day)
    if report_type:
        query += " AND report_type = ?"
        params.append(report_type)
    query += " ORDER BY uploaded_at DESC"
    cur.execute(query, params)
    rows = cur.fetchall()
    con.close()
    return rows


def get_record_by_id(rec_id: int):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        "SELECT id, stored_filename, original_filename FROM uploads WHERE id = ?",
        (rec_id,),
    )
    row = cur.fetchone()
    con.close()
    return row


# ---------- Auth helpers ----------
def create_session(username: str) -> str:
    return serializer.dumps({"user": username})


def parse_session(token: str):
    try:
        data = serializer.loads(token)
        return data.get("user")
    except Exception:
        return None


def require_login(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, detail="login required")
    user = parse_session(token)
    if not user:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, detail="invalid session")
    return user


# ---------- API endpoint for devices ----------
@api.post("/api/files/upload")
async def upload_api(
    request: Request,
    device_secret: Optional[str] = Form(None),
    x_device_secret: Optional[str] = Form(None),
    file: UploadFile = File(...),
    room_id: str = Form(None),
    group_id: str = Form(None),
    day: str = Form(None),
    report_type: str = Form(...),
    time: str = Form(None),
):
    """
    Devices upload an Excel file (multipart/form-data).
    Provide device secret either as header X-Device-Secret or form field 'device_secret'.
    Form fields: room_id, group_id, day, report_type (daily|periodic), time (optional)
    """
    # Check device secret (header preferred)
    provided = x_device_secret or device_secret or request.headers.get("x-device-secret")
    if provided != DEVICE_SHARED_SECRET:
        raise HTTPException(status_code=401, detail="Invalid device secret")

    # Accept only some report_type values
    if report_type not in ("daily", "periodic"):
        raise HTTPException(status_code=400, detail="report_type must be 'daily' or 'periodic'")

    # Save file: use uuid filename, keep extension if any
    orig_name = file.filename or "upload"
    ext = Path(orig_name).suffix
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / stored_name

    # Write file to disk (stream)
    with dest.open("wb") as out_f:
        while True:
            chunk = await file.read(1024 * 64)
            if not chunk:
                break
            out_f.write(chunk)

    # Save metadata into DB
    add_record(
        stored_filename=stored_name,
        original_filename=orig_name,
        room_id=room_id,
        group_id=group_id,
        day=day,
        report_type=report_type,
        time_val=time,
        uploader="device",
    )

    return {"status": "ok", "stored_filename": stored_name}


# ---------- UI routes ----------
@api.get("/", response_class=HTMLResponse)
@api.get("/", response_class=HTMLResponse)
def index(request: Request):
    # Nếu đã login, chuyển đến danh sách files
    token = request.cookies.get(SESSION_COOKIE)
    user = parse_session(token) if token else None
    if user:
        return RedirectResponse(url="/files")
    # Nếu chưa login, chuyển thẳng tới login
    return RedirectResponse(url="/login")



# ---------- Login Page ----------
@api.get("/login", response_class=HTMLResponse)
def login_get(request: Request, error: str = ""):
    return HTMLResponse(
        f"""
    <html>
      <head>
        <title>Login - Minimal Excel Upload</title>
        <style>
          body {{
            font-family: Arial, sans-serif;
            background-color: #f0f2f5;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
          }}
          .login-card {{
            background-color: #fff;
            padding: 40px 30px;
            border-radius: 12px;
            box-shadow: 0 6px 20px rgba(0,0,0,0.1);
            width: 350px;
            text-align: center;
          }}
          .login-card img {{
            height: 80px;
            margin-bottom: 20px;
          }}
          h2 {{
            margin-bottom: 25px;
            color: #333;
          }}
          label {{
            display: block;
            text-align: left;
            margin-bottom: 5px;
            font-weight: bold;
            color: #555;
          }}
          input {{
            width: 100%;
            padding: 10px;
            margin-bottom: 15px;
            border: 1px solid #ccc;
            border-radius: 6px;
            font-size: 14px;
          }}
          button {{
            width: 100%;
            padding: 12px;
            background-color: #4CAF50;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 16px;
            transition: background-color 0.3s;
          }}
          button:hover {{ background-color: #45a049; }}
          .error {{
            color: #e74c3c;
            margin-bottom: 15px;
            font-weight: bold;
          }}
        </style>
      </head>
      <body>
        <div class="login-card">
          <!-- Logo -->
          <img src="https://e-gis.no/wp-content/uploads/2025/02/SANIGUIDE2.png" alt="SANIGUIDE Logo" />

          <h2>Login</h2>
          {f'<div class="error">{error}</div>' if error else ''}
          <form method="post" action="/login">
            <label>Username:</label>
            <input name="username" type="text" placeholder="Enter username" required />

            <label>Password:</label>
            <input name="password" type="password" placeholder="Enter password" required />

            <button type="submit">Login</button>
          </form>
        </div>
      </body>
    </html>
    """
    )


@api.post("/login", response_class=HTMLResponse)
def login_post(response: Response, username: str = Form(...), password: str = Form(...)):
    if username == UI_USERNAME and password == UI_PASSWORD:
        token = create_session(username)
        resp = RedirectResponse(url="/files", status_code=status.HTTP_303_SEE_OTHER)
        resp.set_cookie(SESSION_COOKIE, token, httponly=True)
        return resp
    
    return login_get(Request({}), error="Invalid username or password")


@api.get("/logout")
def logout():
    resp = RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(SESSION_COOKIE)
    return resp


@api.get("/files", response_class=HTMLResponse)
def files_list(
    request: Request,
    room_id: Optional[str] = None,
    group_id: Optional[str] = None,
    day: Optional[str] = None,
    report_type: Optional[str] = None,
):
    # require login
    try:
        user = require_login(request)
    except HTTPException:
        return RedirectResponse(url="/login")

    rows = query_records(room_id=room_id, group_id=group_id, day=day, report_type=report_type)

    # Build simple HTML table
    rows_html = ""
    for r in rows:
        rid, stored_fn, orig_fn, r_room, r_group, r_day, r_type, r_time, r_uploader, r_uploaded_at = r
        # Escape HTML minimally
        def esc(s):
            return (s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        rows_html += (
            "<tr>"
            f"<td>{rid}</td>"
            f"<td>{esc(orig_fn)}</td>"
            f"<td>{esc(r_room)}</td>"
            f"<td>{esc(r_group)}</td>"
            f"<td>{esc(r_day)}</td>"
            f"<td>{esc(r_type)}</td>"
            f"<td>{esc(r_time)}</td>"
            f"<td>{esc(r_uploader)}</td>"
            f"<td>{esc(r_uploaded_at)}</td>"
            f"<td><a href='/download/{rid}'>Download</a></td>"
            "</tr>"
        )

    html = f"""
    <html>
    <head>
        <style>
        body {{
            font-family: Arial, sans-serif;
            background-color: #f7f7f7;
            margin: 20px;
        }}
        .logo {{
            text-align: center;
            margin-bottom: 20px;
        }}
        .logo img {{
            height: 80px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
            background-color: #fff;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        th, td {{
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background-color: #4CAF50;
            color: white;
        }}
        tr:hover {{background-color: #f1f1f1;}}
        button, select, input[type=text] {{
            padding: 5px 8px;
            margin-right: 5px;
            border-radius: 4px;
            border: 1px solid #ccc;
        }}
        button {{
            background-color: #4CAF50;
            color: white;
            border: none;
            cursor: pointer;
        }}
        button:hover {{ background-color: #45a049; }}
        </style>
    </head>
    <body>
        <div class="logo">
        <img src="https://e-gis.no/wp-content/uploads/2025/02/SANIGUIDE2.png" alt="SANIGUIDE Logo">
        </div>

                <!-- Header with user info -->
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:20px;">
            <div>
                Logged in as <strong>{user}</strong>. 
                <a href="/logout">Logout</a>
            </div>
        </div>

        <!-- Filters inline with title -->
        <div style="display:flex; flex-wrap:wrap; align-items:center; gap:15px; margin-bottom:20px;">
            <h3 style="margin:0;">Filters:</h3>
            <div style="display:flex; flex-wrap:wrap; gap:10px; align-items:flex-end;">
                <div style="display:flex; flex-direction:column;">
                    <label>Room ID:</label>
                    <input name="room_id" value="{room_id or ''}" placeholder="e.g. 101" />
                </div>
                <div style="display:flex; flex-direction:column;">
                    <label>Group ID:</label>
                    <input name="group_id" value="{group_id or ''}" placeholder="e.g. G1" />
                </div>
                <div style="display:flex; flex-direction:column;">
                    <label>Day:</label>
                    <input name="day" value="{day or ''}" placeholder="YYYY-MM-DD" />
                </div>
                <div style="display:flex; flex-direction:column;">
                    <label>Type:</label>
                    <select name="report_type">
                        <option value="">(any)</option>
                        <option value="daily" {"selected" if report_type=="daily" else ""}>daily</option>
                        <option value="periodic" {"selected" if report_type=="periodic" else ""}>periodic</option>
                    </select>
                </div>
                <div>
                    <button type="submit">Apply Filters</button>
                </div>
            </div>
        </div>



        <table>
        <thead>
            <tr>
            <th>ID</th><th>Original filename</th><th>Room</th><th>Group</th><th>Day</th><th>Type</th><th>Time</th><th>Uploader</th><th>Uploaded at</th><th>Action</th>
            </tr>
        </thead>
        <tbody>
            {"".join([
            f"<tr>"
            f"<td>{r[0]}</td>"
            f"<td>{r[2]}</td>"
            f"<td>{r[3] or ''}</td>"
            f"<td>{r[4] or ''}</td>"
            f"<td>{r[5] or ''}</td>"
            f"<td>{r[6] or ''}</td>"
            f"<td>{r[7] or ''}</td>"
            f"<td>{r[8] or ''}</td>"
            f"<td>{datetime.fromisoformat(r[9].replace('Z','')).strftime('%Y-%m-%d %H:%M:%S')}</td>"
            f"<td><a href='/download/{r[0]}'>Download</a></td>"
            f"</tr>"
            for r in rows
            ]) or '<tr><td colspan="10">No results</td></tr>'}
        </tbody>
        </table>
    </body>
    </html>
    """

    return HTMLResponse(content=html)


@api.get("/download/{rec_id}")
def download_file(rec_id: int, request: Request):
    # require login
    try:
        _ = require_login(request)
    except HTTPException:
        return RedirectResponse(url="/login")

    rec = get_record_by_id(rec_id)
    if not rec:
        return PlainTextResponse("Not found", status_code=404)
    _id, stored_fn, orig_fn = rec
    path = UPLOAD_DIR / stored_fn
    if not path.exists():
        return PlainTextResponse("File missing on server", status_code=404)

    # FileResponse with filename parameter to set attachment name (handles unicode)
    return FileResponse(path, media_type="application/octet-stream", filename=orig_fn)


# ---------- Simple health endpoint ----------
@api.get("/health")
def health():
    return {"status": "ok"}
