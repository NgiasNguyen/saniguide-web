# Saniguide Upload Server

Minimal web server for handling Excel file uploads, providing API endpoints and a simple web UI.

---

## Requirements

* Python **3.9+**
* Recommended: create a virtual environment (`venv`)

---

## Installation

```bash
# Clone the repository
git clone https://bitbucket.org/havino/saniguide-web.git
cd Upload_server

# Create & activate virtual environment
python -m venv venv
source venv/bin/activate    # On macOS/Linux
venv\Scripts\activate       # On Windows

# Install dependencies
pip install -r requirements.txt
```

---

## Usage

```bash
# Run the server
uvicorn main:app --reload
```

Then open your browser at:
👉 [http://localhost:8000](http://localhost:8000)

---

## Project Structure

```
Upload_server/
│── main.py              # Entry point of the server
│── requirements.txt     # Dependencies
│── README.md            # Project documentation
└── ...
```

---

## Deployment

For production, consider using:

* **Gunicorn** + **Uvicorn workers**
* **Nginx** as reverse proxy
* System service (`systemd`) or Docker for auto-start

---

## Contribution

1. Fork this repository
2. Create a new branch (`git checkout -b feature-xyz`)
3. Commit your changes (`git commit -m "Add feature xyz"`)
4. Push to your branch (`git push origin feature-xyz`)
5. Create a Pull Request
s
---

## License

This project is private. Do not distribute without permission.

---

Bạn chỉ cần copy đoạn trên vào `README.md` mới → rồi chạy:

```bash
git add README.md
git commit -m "Rewrite README.md with clean documentation"
git push origin main
```s
