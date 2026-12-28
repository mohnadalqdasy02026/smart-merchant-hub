# -*- coding: utf-8 -*-
"""Smart Merchant Hub —Backend + Admin + Public API for customer landing page."""
import io
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime
from functools import wraps

import qrcode
from flask import (
    Flask, Response, jsonify, redirect, render_template, request,
    send_file, session, url_for,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "data.db"))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "alarp@123#")
SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
NETLIFY_CUSTOMER_URL = os.environ.get(
    "NETLIFY_CUSTOMER_URL", "https://courageous-salamander-a4f02e.netlify.app"
).rstrip("/")

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["JSON_AS_ASCII"] = False

WALLET_PRESETS = [
    {"name": "محفظة جيب", "package_name": "com.ahd.jaib", "color": "#0876ed", "mark": "J"},
    {"name": "محفظة جوالي", "package_name": "com.ama.wecashmobileapp", "color": "#18b957", "mark": "↗"},
    {"name": "محفظة الكريمي", "package_name": "com.KuraimiBank", "color": "#f5c400", "mark": "K"},
    {"name": "موبايل موني", "package_name": "", "color": "#2b5fb3", "mark": "M"},
    {"name": "محفظة فلوسك", "package_name": "", "color": "#078b91", "mark": "◈"},
    {"name": "محفظتي", "package_name": "", "color": "#6c4ab6", "mark": "م"},
    {"name": "محفظة ون كاش", "package_name": "", "color": "#e33b35", "mark": "1"},
    {"name": "بنكي", "package_name": "", "color": "#1b6b4a", "mark": "ب"},
]

SEED_WALLETS = [
    ("محفظة جيب", "547609", "com.ahd.jaib", "#0876ed", "J", "سريعة وآمنة"),
    ("محفظة جوالي", "138168", "com.ama.wecashmobileapp", "#18b957", "↗", "دفع وتحويل بسهولة"),
    ("محفظة الكريمي", "15318", "com.KuraimiBank", "#f5c400", "K", "خدمات مالية إلكترونية"),
    ("موبايل موني", "985278", "", "#2b5fb3", "M", "تحويلات إلكترونية"),
    ("محفظة فلوسك", "778387", "", "#078b91", "◈", "محفظتك الرقمية"),
    ("محفظتي", "886689", "", "#6c4ab6", "م", "محفظة إلكترونية"),
    ("محفظة ون كاش", "154161", "", "#e33b35", "1", "تحويلات إلكترونية"),
    ("بنكي", "640299", "", "#1b6b4a", "ب", "دفع عبر بنكي"),
]


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def load_seed():
    path = os.environ.get("SEED_FILE", os.path.join(BASE_DIR, "seed.json"))
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def init_db():
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS merchants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            latin TEXT DEFAULT '',
            whatsapp TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            location_url TEXT DEFAULT '',
            rating_url TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS wallets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            merchant_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            account_number TEXT NOT NULL,
            package_name TEXT DEFAULT '',
            deep_link TEXT DEFAULT '',
            ios_scheme TEXT DEFAULT '',
            color TEXT DEFAULT '#174078',
            mark TEXT DEFAULT '',
            logo_url TEXT DEFAULT '',
            hint TEXT DEFAULT '',
            is_active INTEGER DEFAULT 1,
            sort_order INTEGER DEFAULT 0,
            FOREIGN KEY(merchant_id) REFERENCES merchants(id) ON DELETE CASCADE
        );
        """)
        count = conn.execute("SELECT COUNT(*) FROM merchants").fetchone()[0]
        if count == 0:
            seed = load_seed()
            m = (seed or {}).get("merchant", {})
            slug = m.get("slug") or "shatt-al-arab"
            cur = conn.execute(
                """INSERT INTO merchants (slug, name, latin, whatsapp, phone, location_url, rating_url)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (slug, m.get("name") or "كافتيريا شط العرب", m.get("latin") or "",
                 m.get("whatsapp") or "", m.get("phone") or "",
                 m.get("location_url") or "", m.get("rating_url") or ""),
            )
            mid = cur.lastrowid
            wallets = (seed or {}).get("wallets")
            if wallets:
                for i, w in enumerate(wallets):
                    conn.execute(
                        """INSERT INTO wallets (merchant_id, name, account_number, package_name,
                           deep_link, ios_scheme, color, mark, logo_url, hint, is_active, sort_order)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                        (mid, w.get("name", ""), str(w.get("account_number", "")),
                         w.get("package_name", ""), w.get("deep_link", ""), w.get("ios_scheme", ""),
                         w.get("color", "#a3742b"), w.get("mark", ""), w.get("logo_url", ""),
                         w.get("hint", ""), i),
                    )
            else:
                for i, (name, num, pkg, color, mark, hint) in enumerate(SEED_WALLETS):
                    conn.execute(
                        """INSERT INTO wallets (merchant_id, name, account_number, package_name,
                           color, mark, hint, is_active, sort_order)
                           VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                        (mid, name, num, pkg, color, mark, hint, i),
                    )


init_db()


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Accept"
    return resp


def slugify(value):
    s = re.sub(r"[^a-zA-Z0-9-]+", "-", (value or "").strip().lower()).strip("-")
    return s or ("m-" + secrets.token_hex(3))


def get_merchant_payload(slug):
    with db() as conn:
        if slug in ("default", "", None):
            row = conn.execute("SELECT * FROM merchants ORDER BY id LIMIT 1").fetchone()
        else:
            row = conn.execute("SELECT * FROM merchants WHERE slug = ?", (slug,)).fetchone()
        if not row:
            return None
        wallets = conn.execute(
            "SELECT * FROM wallets WHERE merchant_id = ? AND is_active = 1 ORDER BY sort_order, id",
            (row["id"],),
        ).fetchall()
    m = dict(row)
    return {
        "merchant": {k: m.get(k, "") for k in
                     ("slug", "name", "latin", "whatsapp", "phone", "location_url", "rating_url")},
        "wallets": [
            {k: ("" if w.get(k) is None else w.get(k)) for k in
             ("id", "name", "account_number", "package_name", "deep_link", "ios_scheme",
              "color", "mark", "logo_url", "hint", "sort_order")}
            for w in [dict(x) for x in wallets]
        ],
    }


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("auth"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------------
# Public API (تستهلكه صفحة العميل على Netlify)
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return jsonify({
        "service": "نُقطة | Nuqta Merchant API",
        "status": "ok",
        "admin": "/admin",
        "public_api": "/api/public/merchants/<slug>",
        "health": "/health",
    })


@app.route("/test-intent")
def test_intent():
    return """<!doctype html><html lang="ar"><head><meta charset="utf-8"><title>?????? ??? ???</title>
<style>body{font-family:Tahoma,Arial;text-align:center;padding:30px}button{font-size:18px;padding:16px;margin:10px;display:block;width:100%}</style>
</head><body><h2>?????? ??? ??? ???</h2>
<button onclick="window.location.href='intent://#Intent;scheme=android-app;package=com.ahd.jaib;end'">1) scheme=android-app</button>
<button onclick="window.location.href='intent://#Intent;scheme=android-app;package=com.ahd.jaib;S.browser_fallback_url=https%3A%2F%2Fexample.com%23no;end'">2) ?? fallback</button>
<button onclick="window.location.href='intent://open#Intent;scheme=jaib;package=com.ahd.jaib;end'">3) scheme=jaib</button>
</body></html>"""


@app.route("/health")
def health():
    return jsonify({"status": "ok", "time": datetime.utcnow().isoformat() + "Z"})


@app.route("/api/public/merchants", methods=["GET", "OPTIONS"])
def public_list():
    with db() as conn:
        rows = conn.execute("SELECT slug, name FROM merchants ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/public/merchants/<slug>", methods=["GET", "OPTIONS"])
def public_merchant(slug):
    data = get_merchant_payload(slug)
    if not data:
        return jsonify({"error": "merchant not found", "slug": slug}), 404
    resp = jsonify(data)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/api/public/merchants/<slug>/qr", methods=["GET"])
def public_merchant_qr(slug):
    data = get_merchant_payload(slug)
    if not data:
        return jsonify({"error": "merchant not found"}), 404
    url = f"{NETLIFY_CUSTOMER_URL}/?m={data['merchant']['slug']}"
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=12, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png",
                     download_name=f"qr-{data['merchant']['slug']}.png")


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    error = ""
    if request.method == "POST":
        if request.form.get("password", "") == ADMIN_PASSWORD:
            session["auth"] = True
            return redirect(url_for("admin_dashboard"))
        error = "كلمة المرور غير صحيحة"
    return render_template("admin.html", mode="login", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.pop("auth", None)
    return redirect(url_for("admin_login"))


@app.route("/admin/dashboard", methods=["GET", "POST"])
@login_required
def admin_dashboard():
    msg = ""
    if request.method == "POST":
        action = request.form.get("action", "")
        if action == "save_merchant":
            mid = request.form.get("id") or None
            slug = slugify(request.form.get("slug") or request.form.get("name"))
            fields = ("slug", "name", "latin", "whatsapp", "phone", "location_url", "rating_url")
            values = [slugify(request.form.get("slug"))] + [request.form.get(f, "").strip() for f in fields[1:]]
            with db() as conn:
                try:
                    if mid:
                        conn.execute(
                            """UPDATE merchants SET slug=?, name=?, latin=?, whatsapp=?, phone=?,
                               location_url=?, rating_url=? WHERE id=?""",
                            values + [mid],
                        )
                    else:
                        conn.execute(
                            """INSERT INTO merchants (slug, name, latin, whatsapp, phone,
                               location_url, rating_url) VALUES (?,?,?,?,?,?,?)""",
                            values,
                        )
                    msg = "تم حفظ بيانات المحل ✓"
                except sqlite3.IntegrityError:
                    msg = "الرابط المختصر (slug) مستخدم لمحل آخر، اختر غيره"
        elif action == "delete_merchant":
            with db() as conn:
                conn.execute("DELETE FROM merchants WHERE id=?", (request.form.get("id"),))
            msg = "تم حذف المحل"
        elif action == "add_wallet":
            mid = request.form.get("merchant_id")
            with db() as conn:
                nxt = conn.execute(
                    "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM wallets WHERE merchant_id=?",
                    (mid,),
                ).fetchone()[0]
                conn.execute(
                    """INSERT INTO wallets (merchant_id, name, account_number, package_name,
                       deep_link, ios_scheme, color, mark, logo_url, hint, is_active, sort_order)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (mid, request.form.get("name", "").strip(),
                     request.form.get("account_number", "").strip(),
                     request.form.get("package_name", "").strip(),
                     request.form.get("deep_link", "").strip(),
                     request.form.get("ios_scheme", "").strip(),
                     request.form.get("color", "#174078").strip(),
                     request.form.get("mark", "").strip(),
                     request.form.get("logo_url", "").strip(),
                     request.form.get("hint", "").strip(),
                     1 if request.form.get("is_active") else 0, nxt),
                )
            msg = "تمت إضافة المحفظة ✓"
        elif action == "update_wallet":
            wid = request.form.get("id")
            with db() as conn:
                conn.execute(
                    """UPDATE wallets SET name=?, account_number=?, package_name=?, deep_link=?,
                       ios_scheme=?, color=?, mark=?, logo_url=?, hint=?, is_active=? WHERE id=?""",
                    (request.form.get("name", "").strip(),
                     request.form.get("account_number", "").strip(),
                     request.form.get("package_name", "").strip(),
                     request.form.get("deep_link", "").strip(),
                     request.form.get("ios_scheme", "").strip(),
                     request.form.get("color", "#174078").strip(),
                     request.form.get("mark", "").strip(),
                     request.form.get("logo_url", "").strip(),
                     request.form.get("hint", "").strip(),
                     1 if request.form.get("is_active") else 0, wid),
                )
            msg = "تم تحديث المحفظة ✓"
        elif action == "toggle_wallet":
            with db() as conn:
                conn.execute("UPDATE wallets SET is_active = 1 - is_active WHERE id=?",
                             (request.form.get("id"),))
            msg = "تم تغيير حالة المحفظة"
        elif action == "delete_wallet":
            with db() as conn:
                conn.execute("DELETE FROM wallets WHERE id=?", (request.form.get("id"),))
            msg = "تم حذف المحفظة"
        elif action == "move_wallet":
            wid = request.form.get("id")
            direction = int(request.form.get("direction", "0"))
            with db() as conn:
                cur = conn.execute("SELECT merchant_id, sort_order FROM wallets WHERE id=?", (wid,)).fetchone()
                if cur:
                    op, order = ("<", "DESC") if direction < 0 else (">", "ASC")
                    target = conn.execute(
                        f"""SELECT id, sort_order FROM wallets
                            WHERE merchant_id=? AND sort_order {op} ? ORDER BY sort_order {order} LIMIT 1""",
                        (cur["merchant_id"], cur["sort_order"]),
                    ).fetchone()
                    if target:
                        conn.execute("UPDATE wallets SET sort_order=? WHERE id=?", (target["sort_order"], wid))
                        conn.execute("UPDATE wallets SET sort_order=? WHERE id=?", (cur["sort_order"], target["id"]))
            msg = "تم تغيير الترتيب"

    with db() as conn:
        merchants = [dict(r) for r in conn.execute("SELECT * FROM merchants ORDER BY id")]
        selected_id = request.values.get("merchant_id")
        if selected_id and any(str(m["id"]) == str(selected_id) for m in merchants):
            current = next(m for m in merchants if str(m["id"]) == str(selected_id))
        else:
            current = merchants[0] if merchants else None
        wallets = ([dict(r) for r in conn.execute(
            "SELECT * FROM wallets WHERE merchant_id=? ORDER BY sort_order, id", (current["id"],))]
            if current else [])

    return render_template(
        "admin.html", mode="dashboard", error="", msg=msg,
        merchants=merchants, current=current, wallets=wallets,
        presets=WALLET_PRESETS, netlify_url=NETLIFY_CUSTOMER_URL,
        api_url=request.host_url.rstrip("/"),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
