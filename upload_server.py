# upload_server.py
import os
import sqlite3
import uuid
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Optional
import zipfile
try:
    from zoneinfo import ZoneInfo
except ImportError:
    # Fallback for systems without zoneinfo support
    ZoneInfo = None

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
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import URLSafeSerializer

# ---------- Configuration (change as needed or via env) ----------
DEVICE_SHARED_SECRET = os.getenv("DEVICE_SHARED_SECRET", "devicesecret123")
UI_USERNAME = os.getenv("UI_USERNAME", "admin")
UI_PASSWORD = os.getenv("UI_PASSWORD", "admin@111")
# All users and roles
USERS = {
    UI_USERNAME: {"password": UI_PASSWORD, "role": "admin"},  # admin account
    "kalnes": {"password": "kalnes@123", "role": "download"}, # download-only account
}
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
):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    # Get current time in Oslo timezone
    if ZoneInfo:
        now_oslo = datetime.now(ZoneInfo("Europe/Oslo"))
        uploaded_at = now_oslo.isoformat()
    else:
        # Fallback: use UTC if ZoneInfo not available
        uploaded_at = datetime.utcnow().isoformat() + "Z"
    cur.execute(
        """
    INSERT INTO uploads (stored_filename, original_filename, room_id, group_id, day, report_type, uploaded_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
        (
            stored_filename,
            original_filename,
            room_id,
            group_id,
            day,
            report_type,
            uploaded_at,
        ),
    )
    con.commit()
    con.close()


def query_records(room_id=None, group_id=None, day=None, report_type=None):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    query = "SELECT id, stored_filename, original_filename, room_id, group_id, day, report_type, uploaded_at FROM uploads WHERE 1=1"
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


def guess_mime_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".xlsx":
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if ext == ".xls":
        return "application/vnd.ms-excel"
    if ext == ".csv":
        return "text/csv"
    if ext == ".zip":
        return "application/zip"
    return "application/octet-stream"


def get_record_by_original_filename(original_filename: str):
    """Get record by original filename if it exists"""
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        "SELECT id, stored_filename, original_filename FROM uploads WHERE original_filename = ?",
        (original_filename,),
    )
    row = cur.fetchone()
    con.close()
    return row


def update_record(
    rec_id: int,
    stored_filename: str,
    room_id: Optional[str],
    group_id: Optional[str],
    day: Optional[str],
    report_type: Optional[str],
):
    """Update an existing record with new information"""
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    # Get current time in Oslo timezone
    if ZoneInfo:
        now_oslo = datetime.now(ZoneInfo("Europe/Oslo"))
        uploaded_at = now_oslo.isoformat()
    else:
        # Fallback: use UTC if ZoneInfo not available
        uploaded_at = datetime.utcnow().isoformat() + "Z"
    cur.execute(
        """
    UPDATE uploads 
    SET stored_filename = ?, room_id = ?, group_id = ?, day = ?, report_type = ?, uploaded_at = ?
    WHERE id = ?
    """,
        (
            stored_filename,
            room_id,
            group_id,
            day,
            report_type,
            uploaded_at,
            rec_id,
        ),
    )
    con.commit()
    con.close()


# ---------- Auth helpers ----------
def create_session(username: str) -> str:
    return serializer.dumps({"user": username})


def parse_session(token: str):
    try:
        data = serializer.loads(token)
        return data.get("user")
    except Exception:
        return None


def require_login(request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, detail="login required")
    user = parse_session(token)  
    if not user or user.get("username") not in USERS:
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
    Form fields: room_id, group_id, day, report_type (daily|periodic)
    """
    # Check device secret (header preferred)
    provided = x_device_secret or device_secret or request.headers.get("x-device-secret")
    if provided != DEVICE_SHARED_SECRET:
        raise HTTPException(status_code=401, detail="Invalid device secret")

    # Accept only some report_type values
    if report_type not in ("daily", "periodic"):
        raise HTTPException(status_code=400, detail="report_type must be 'daily' or 'periodic'")

    # Get original filename
    orig_name = file.filename or "upload"
    ext = Path(orig_name).suffix
    
    # Reset file pointer to beginning in case it was read during form parsing
    await file.seek(0)
    
    # Check if a file with the same original_filename already exists
    existing_record = get_record_by_original_filename(orig_name)
    
    # Reset file pointer again before reading
    await file.seek(0)
    
    if existing_record:
        # File with same name exists - replace it
        existing_id, old_stored_name, _ = existing_record
        
        # Delete old physical file if it exists
        old_file_path = UPLOAD_DIR / old_stored_name
        if old_file_path.exists():
            old_file_path.unlink()
        
        # Generate new stored filename
        stored_name = f"{uuid.uuid4().hex}{ext}"
        dest = UPLOAD_DIR / stored_name
        
        # Write new file to disk (stream)
        with dest.open("wb") as out_f:
            while True:
                chunk = await file.read(1024 * 64)
                if not chunk:
                    break
                out_f.write(chunk)
        
        # Update existing record with new information
        update_record(
            rec_id=existing_id,
            stored_filename=stored_name,
            room_id=room_id,
            group_id=group_id,
            day=day,
            report_type=report_type,
        )
        
        return {"status": "ok", "stored_filename": stored_name, "action": "replaced"}
    else:
        # New file - create new record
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
        )

        return {"status": "ok", "stored_filename": stored_name, "action": "created"}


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
def login_post(
    request: Request,            
    response: Response,
    username: str = Form(...),
    password: str = Form(...),
):
    user = USERS.get(username)
    if user and password == user["password"]:
        token = create_session({"username": username, "role": user["role"]})
        resp = RedirectResponse(url="/files", status_code=status.HTTP_303_SEE_OTHER)
        resp.set_cookie(SESSION_COOKIE, token, httponly=True)
        return resp
    else:
        return login_get(request, error="Invalid username or password")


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
    try:
        user = require_login(request)
    except HTTPException:
        return RedirectResponse(url="/login")

    rows = query_records(room_id=room_id, group_id=group_id, day=day, report_type=report_type)

    def esc(s):
        return (s if s else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    # Build table rows
    table_rows = ""
    for r in rows:
        rid, stored_fn, orig_fn, r_room, r_group, r_day, r_type, r_uploaded_at = r
        try:
            if ZoneInfo:
                uploaded_fmt = (
                    datetime.fromisoformat(r_uploaded_at.replace("Z", "+00:00"))
                    .astimezone(ZoneInfo("Europe/Oslo"))
                    .strftime("%Y-%m-%d %H:%M:%S")
                )
            else:
                # Fallback: just use UTC time
                uploaded_fmt = (
                    datetime.fromisoformat(r_uploaded_at.replace("Z", "+00:00"))
                    .strftime("%Y-%m-%d %H:%M:%S UTC")
                )
        except Exception:
            # If timezone conversion fails, just use the raw timestamp
            uploaded_fmt = r_uploaded_at
        delete_link = ""
        if user["role"] == "admin":
            delete_link = f"""<a href="#" onclick="deleteFile({rid}); return false;" style="color:red;">Delete</a>"""
        table_rows += f"""
        <tr>
            <td>{esc(orig_fn)}</td>
            <td>{esc(r_room)}</td>
            <td>{esc(r_group)}</td>
            <td>{esc(r_day)}</td>
            <td>{esc(r_type)}</td>
            <td>{uploaded_fmt}</td>
            <td style="text-align:left; padding-left:0">
                <a href='/download/{rid}'>Download</a> |
                <a href='/download/{rid}?format=zip'>Download ZIP</a> {delete_link}
            </td>
        """

    if not table_rows:
        table_rows = "<tr><td colspan='7'>No results</td></tr>"

    html = f"""
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; background-color:#f7f7f7; margin:20px; }}
            .logo {{ text-align:center; margin-bottom:20px; }}
            .logo img {{ height:80px; }}
            table {{ width:100%; border-collapse:collapse; background:#fff; box-shadow:0 2px 4px rgba(0,0,0,0.1); }}
            th, td {{ padding:10px; border-bottom:1px solid #ddd; text-align:left; }}
            th {{ background:#4CAF50; color:white; }}
            tr:hover {{ background:#f1f1f1; }}
            button, a {{ padding:5px 8px; border-radius:4px; text-decoration:none; }}
            a {{ color:#4CAF50; }}
        </style>
        <script>
            function deleteFile(id){{
                if(confirm('Are you sure you want to delete this file?')) {{
                    fetch('/delete/' + id, {{
                        method: 'POST',
                        credentials: 'same-origin'
                    }}).then(r => r.json()).then(res => {{
                        alert(res.message || 'Deleted');
                        window.location.reload();
                    }}).catch(err => alert('Error deleting file'));
                }}
            }}
        </script>
    </head>
    <body>
        <div class="logo">
            <img src="https://e-gis.no/wp-content/uploads/2025/02/SANIGUIDE2.png" alt="SANIGUIDE Logo">
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:20px;">
            <div>
                Logged in as <strong>{esc(user['username'])}</strong> ({esc(user['role'])}) 
                <a href="/logout">Logout</a>
            </div>
        </div>

        <form method="get" action="/files" style="margin-bottom:20px;">
            <label>Room ID:</label>
            <input name="room_id" value="{room_id or ''}" placeholder="e.g. G1" />
            
            <label>Group ID:</label>
            <input name="group_id" value="{group_id or ''}" placeholder="e.g. 101" />
            
            <label>Day:</label>
            <input name="day" value="{day or ''}" placeholder="YYYY-MM-DD" />
            
            <label>Report Type:</label>
            <select name="report_type">
                <option value="">(any)</option>
                <option value="daily" {"selected" if report_type=="daily" else ""}>daily</option>
                <option value="periodic" {"selected" if report_type=="periodic" else ""}>periodic</option>
            </select>
    
            <button type="submit">Apply Filters</button>
        </form>

        <table>
            <thead>
                <tr>
                    <th>Original filename</th><th>Room</th><th>Group</th>
                    <th>Day</th><th>Type</th>
                    <th>Uploaded at</th><th style="text-align:left;">Action</th>
                </tr>
            </thead>
            <tbody>
                {table_rows}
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

    download_format = request.query_params.get("format")

    if download_format == "zip":
        zip_buffer = BytesIO()
        zip_name = f"{Path(orig_fn).stem}.zip"
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(path, arcname=orig_fn)
        zip_buffer.seek(0)
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename={zip_name}"
            },
        )

    media_type = guess_mime_type(orig_fn)
    return FileResponse(path, media_type=media_type, filename=orig_fn)

@api.post("/delete/{rec_id}")
def delete_file(rec_id: int, request: Request):
    # Check login
    user = require_login(request)
    if user['role'] != 'admin':  # only admin can delete
        raise HTTPException(status_code=403, detail="Only admin can delete files")

    rec = get_record_by_id(rec_id)
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    
    _id, stored_fn, _ = rec
    path = UPLOAD_DIR / stored_fn
    if path.exists():
        path.unlink()  # delete the file from disk
    
    # delete DB record
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("DELETE FROM uploads WHERE id = ?", (rec_id,))
    con.commit()
    con.close()
    
    return {"status": "ok", "message": f"File {stored_fn} deleted"}

# ---------- Simple health endpoint ----------
@api.get("/health")
def health():
    return {"status": "ok"}
