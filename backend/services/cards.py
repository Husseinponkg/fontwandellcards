"""Invitation and contribution card routes and services."""
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime
from urllib.parse import quote
from zipfile import BadZipFile

import qrcode
import requests
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from middleware.auth import AuthMiddleware
from config.db import createConnection
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.datastructures import UploadFile
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

BASE_DIR = os.path.dirname(__file__)
TEMPLATE_DIR = os.path.join(BASE_DIR, "invite_cards", "templates")
STATIC_DIR = os.path.join(BASE_DIR, "invite_cards", "static")
STYLES_DIR = os.path.join(BASE_DIR, "invite_cards", "styles")
UPLOAD_DIR = os.path.join(os.path.dirname(BASE_DIR), "uploads", "card-images")
router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATE_DIR)
DB = os.path.join(BASE_DIR, "cards.db")
BASE_URL = os.environ.get("BASE_URL", "https://fontwandelevents.com").rstrip("/")  # public address of this app
LEGACY_CARDS_OWNER_EMAIL = os.environ.get("LEGACY_CARDS_OWNER_EMAIL", "").strip().casefold()
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
MAX_GUEST_WORKBOOK_BYTES = 5 * 1024 * 1024
MAX_GUEST_WORKBOOK_ROWS = 5000
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}

# --- NextSMS settings (environment variables, never put the token in code) ---
NS_API = os.environ.get("NEXTSMS_API", os.environ.get("NEXTSMS_BASE_URL", "https://messaging-service.co.tz")).rstrip("/")
NS_TOKEN = os.environ.get("NEXTSMS_TOKEN", os.environ.get("NEXTSMS_API_TOKEN", ""))  # Dashboard > Customization > API Keys
NS_SENDER = os.environ.get("NEXTSMS_SENDER", os.environ.get("NEXTSMS_SENDER_ID", ""))  # approved Sender ID
NS_VERIFY = os.environ.get("NEXTSMS_VERIFY_TOKEN", "")         # webhook Verify Token
CALLBACK_URL = os.environ.get("CALLBACKURL", os.environ.get("NEXTSMS_CALLBACK_URL", f"{BASE_URL}/cards/webhook/nextsms")).rstrip("/")
WA_ACCOUNT = os.environ.get("NEXTSMS_WA_ACCOUNT", "")
WA_TEMPLATE = os.environ.get("NEXTSMS_WA_TEMPLATE", "")
WA_PARAMS = os.environ.get("NEXTSMS_WA_PARAMS", "name,title,link")  # template placeholders, in plain words

THEMES = {
    "ivory": "Ivory & Gold",
    "wine": "Classic Wine",
    "forest": "Forest Green",
    "navy": "Navy Blue",
    "blush": "Rose Blush",
    "lavender": "Soft Lavender",
    "terracotta": "Terracotta",
    "midnight-gold": "Midnight & Gold",
    "botanical": "Botanical Floral",
    "floral-ivory": "Ivory Floral",
}
KINDS = {"invitation": "Invitation", "contribution": "Contribution"}
CHANNELS = {
    "sms": "Internet SMS (any phone)",
    "mobile": "Mobile SMS (my SIM)",
    "whatsapp": "WhatsApp",
}
LIMITS = dict(headline=60, title=120, host=80, message=500, date=10, time=30, venue=120,
              address=160, dress=80, dress_colors=100, rsvp=120, goal=60, method=40,
              pay_number=40, pay_name=80, pay_ref=60, deadline=10, message_footer=160)
DEFAULTS = dict(kind="invitation", theme="ivory", headline="You are invited",
                title="", host="", message="", date="", time="", venue="", address="",
                dress="", dress_colors="", rsvp="", goal="", method="", pay_number="", pay_name="",
                pay_ref="", deadline="", message_footer="We would be delighted to celebrate with you.",
                image="", bg_image="")
FINAL = {"DELIVERED", "READ", "UNDELIVERABLE", "EXPIRED", "REJECTED", "FAILED"}


def db():
    con = sqlite3.connect(DB, timeout=30)
    con.execute("PRAGMA busy_timeout=30000")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(
        "CREATE TABLE IF NOT EXISTS cards (id TEXT PRIMARY KEY, data TEXT NOT NULL, tenant_id INTEGER)"
    )
    card_columns = {row[1] for row in con.execute("PRAGMA table_info(cards)")}
    if "tenant_id" not in card_columns:
        con.execute("ALTER TABLE cards ADD COLUMN tenant_id INTEGER")
    con.execute("CREATE INDEX IF NOT EXISTS idx_cards_tenant_id ON cards(tenant_id)")
    con.execute("""CREATE TABLE IF NOT EXISTS sends (id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id TEXT, to_num TEXT, name TEXT, channel TEXT, message_id TEXT, status TEXT,
        sent_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    con.execute("""CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id TEXT NOT NULL,
        guest_name TEXT NOT NULL,
        response TEXT NOT NULL,
        message TEXT NOT NULL DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    feedback_columns = {row[1] for row in con.execute("PRAGMA table_info(feedback)")}
    if "guest_phone" not in feedback_columns:
        con.execute("ALTER TABLE feedback ADD COLUMN guest_phone TEXT NOT NULL DEFAULT ''")
    con.execute("""CREATE TABLE IF NOT EXISTS guests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id TEXT NOT NULL,
        name TEXT NOT NULL DEFAULT '',
        phone TEXT NOT NULL,
        response TEXT,
        message TEXT NOT NULL DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        invited_at TEXT,
        responded_at TEXT,
        UNIQUE(card_id, phone)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS guest_tokens (
        token_hash TEXT PRIMARY KEY,
        guest_id INTEGER NOT NULL,
        card_id TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_guest_tokens_card_hash ON guest_tokens(card_id, token_hash)")
    con.execute("""CREATE TABLE IF NOT EXISTS rsvp_verifications (
        token_hash TEXT PRIMARY KEY,
        card_id TEXT NOT NULL,
        guest_id INTEGER,
        feedback_id INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        CHECK ((guest_id IS NOT NULL AND feedback_id IS NULL)
            OR (guest_id IS NULL AND feedback_id IS NOT NULL))
    )""")
    con.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)")
    migrated = con.execute(
        "SELECT 1 FROM schema_migrations WHERE name='guest-roster-v1'"
    ).fetchone()
    if not migrated:
        con.execute(
            """INSERT OR IGNORE INTO guests (card_id, phone, name, invited_at)
               SELECT card_id, to_num, COALESCE(MAX(name), ''), MIN(sent_at)
               FROM sends
               WHERE card_id IS NOT NULL AND to_num IS NOT NULL AND to_num != ''
               GROUP BY card_id, to_num"""
        )
        con.execute("INSERT INTO schema_migrations (name) VALUES ('guest-roster-v1')")
    return con


def tenant_identity(user):
    tenant_id = user.get("tenant_id")
    if type(tenant_id) is not int or tenant_id <= 0:
        raise HTTPException(status_code=401, detail="A valid tenant session is required.")
    return tenant_id, str(user.get("email", "")).strip().casefold()

CARD_CREDIT_PRICE_TZS = 1500


async def require_card_access(tenant_id: int, amount: int = 1, channel: str = "sms"):
    conn = await createConnection()
    try:
        cur = conn.cursor()
        balance_column = "whatsapp_balance" if channel == "whatsapp" else "sms_balance"
        await cur.execute(
            f"SELECT {balance_column} FROM tenant_wallets WHERE tenant_id=%s",
            (tenant_id,),
        )
        row = await cur.fetchone()
        await cur.close()
    finally:
        await conn.close()
    credits = int(row[0] or 0) if row else 0
    if credits < amount:
        raise HTTPException(
            status_code=402,
            detail=f"Insufficient credits. You need {amount} credit(s) but have {credits}. Buy a package and wait for admin approval.",
        )
    return credits


async def consume_card_credit(tenant_id: int, amount: int = 1, channel: str = "sms"):
    conn = await createConnection()
    try:
        cur = conn.cursor()
        balance_column = "whatsapp_balance" if channel == "whatsapp" else "sms_balance"
        await cur.execute(
            f"SELECT {balance_column} FROM tenant_wallets WHERE tenant_id=%s FOR UPDATE",
            (tenant_id,),
        )
        row = await cur.fetchone()
        balance = int(row[0] or 0) if row else 0
        if balance < amount:
            await conn.rollback()
            raise HTTPException(
                status_code=402,
                detail=f"Insufficient package credits. You need {amount} but have {balance}. Buy/upgrade package and wait for admin approval.",
            )
        await cur.execute(
            f"UPDATE tenant_wallets SET {balance_column} = {balance_column} - %s, updated_at=CURRENT_TIMESTAMP WHERE tenant_id=%s",
            (amount, tenant_id),
        )
        await conn.commit()
        await cur.close()
        return balance - amount
    except HTTPException:
        raise
    except Exception as e:
        await conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        await conn.close()


async def refund_card_credit(tenant_id: int, amount: int = 1, channel: str = "sms"):
    if amount <= 0:
        return
    conn = await createConnection()
    try:
        cur = conn.cursor()
        if channel == "whatsapp":
            await cur.execute(
                """
                INSERT INTO tenant_wallets (tenant_id, sms_balance, whatsapp_balance, email_balance, updated_at)
                VALUES (%s, 0, %s, 0, CURRENT_TIMESTAMP)
                ON CONFLICT (tenant_id) DO UPDATE SET
                    whatsapp_balance = tenant_wallets.whatsapp_balance + EXCLUDED.whatsapp_balance,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (tenant_id, amount),
            )
        else:
            await cur.execute(
                """
                INSERT INTO tenant_wallets (tenant_id, sms_balance, whatsapp_balance, email_balance, updated_at)
                VALUES (%s, %s, 0, 0, CURRENT_TIMESTAMP)
                ON CONFLICT (tenant_id) DO UPDATE SET
                    sms_balance = tenant_wallets.sms_balance + EXCLUDED.sms_balance,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (tenant_id, amount),
            )
        await conn.commit()
        await cur.close()
    except Exception:
        await conn.rollback()
        raise
    finally:
        await conn.close()



async def optional_tenant_user(request: Request):
    if not request.headers.get("Authorization"):
        return None
    return await AuthMiddleware()(request)


def assign_legacy_cards(tenant_id, email):
    if not LEGACY_CARDS_OWNER_EMAIL or email != LEGACY_CARDS_OWNER_EMAIL:
        return
    with db() as con:
        migration = con.execute(
            "INSERT OR IGNORE INTO schema_migrations (name) VALUES ('legacy-card-tenant-owner-v1')"
        )
        if migration.rowcount:
            con.execute(
                "UPDATE cards SET tenant_id=? WHERE tenant_id IS NULL",
                (tenant_id,),
            )


_rembg_session = None


def _get_rembg_session():
    global _rembg_session
    if _rembg_session is not None:
        return _rembg_session
    try:
        from rembg import new_session
    except Exception:
        return None
    try:
        _rembg_session = new_session("u2net")
    except Exception:
        _rembg_session = None
    return _rembg_session


async def save_couple_image(upload):
    if not isinstance(upload, UploadFile) or not upload.filename:
        return ""

    try:
        raw = await upload.read(MAX_IMAGE_BYTES + 1)
    finally:
        await upload.close()

    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("The couple photo must be 5 MB or smaller.")
    if not raw:
        raise ValueError("The uploaded couple photo is empty.")

    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in ALLOWED_IMAGE_FORMATS:
                raise ValueError("Upload a JPEG, PNG, or WebP couple photo.")
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("The couple photo dimensions are too large.")
            source.verify()

        with Image.open(io.BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.thumbnail((1600, 1600))

            cutout = None
            session = _get_rembg_session()
            try:
                from rembg import remove as rembg_remove
            except Exception:
                rembg_remove = None

            if rembg_remove is not None and session is not None:
                try:
                    cutout = rembg_remove(
                        image,
                        session=session,
                        alpha_matting=True,
                        alpha_matting_foreground_threshold=240,
                        alpha_matting_background_threshold=10,
                        alpha_matting_erode_size=10,
                    )
                except Exception:
                    try:
                        cutout = rembg_remove(image, session=session)
                    except Exception:
                        cutout = None

            if cutout is not None:
                if not isinstance(cutout, Image.Image):
                    cutout = Image.open(io.BytesIO(cutout))
                cutout = cutout.convert("RGBA")
                bbox = cutout.getchannel("A").getbbox()
                if bbox:
                    pad = 12
                    cutout = cutout.crop((
                        max(0, bbox[0] - pad),
                        max(0, bbox[1] - pad),
                        min(cutout.width, bbox[2] + pad),
                        min(cutout.height, bbox[3] + pad),
                    ))
                    output = io.BytesIO()
                    cutout.save(output, format="PNG", optimize=True)
                    ext = "png"
                else:
                    cutout = None

            if cutout is None:
                output = io.BytesIO()
                image.convert("RGB").save(output, format="JPEG", quality=88, optimize=True)
                ext = "jpg"
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Upload a valid JPEG, PNG, or WebP couple photo.") from exc

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filename = f"{secrets.token_hex(16)}.{ext}"
    with open(os.path.join(UPLOAD_DIR, filename), "xb") as image_file:
        image_file.write(output.getvalue())
    return filename


def pretty_date(v):
    try:
        return datetime.strptime(v, "%Y-%m-%d").strftime("%A, %d %B %Y")
    except (ValueError, TypeError):
        return v or ""


def pretty_date_sw(v):
    try:
        date = datetime.strptime(v, "%Y-%m-%d")
        weekdays = ("Jumatatu", "Jumanne", "Jumatano", "Alhamisi", "Ijumaa", "Jumamosi", "Jumapili")
        months = ("Januari", "Februari", "Machi", "Aprili", "Mei", "Juni",
                  "Julai", "Agosti", "Septemba", "Oktoba", "Novemba", "Desemba")
        return f"{weekdays[date.weekday()]}, {date.day} {months[date.month - 1]} {date.year}"
    except (ValueError, TypeError):
        return v or ""


templates.env.filters["pretty_date"] = pretty_date


def public_url(request, route_name, **path_params):
    route_url = request.url_for(route_name, **path_params)
    return f"{BASE_URL}{route_url.path}" if BASE_URL else str(route_url)


def card_url(request, card_id):
    return public_url(request, "view", card_id=card_id)


def qr_png(text):
    buf = io.BytesIO()
    qrcode.make(text, box_size=8, border=2).save(buf, "PNG")
    buf.seek(0)
    return buf


def load(card_id):
    with db() as con:
        row = con.execute("SELECT data FROM cards WHERE id=?", (card_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Card not found")
    return {**DEFAULTS, **json.loads(row[0])}


def load_owned(card_id, key):
    c = load(card_id)
    if not c.get("key") or not secrets.compare_digest(c["key"], key):
        raise HTTPException(status_code=404, detail="Card not found")
    return c


def load_guest_invite(card_id, token):
    if not token or not re.fullmatch(r"[A-Za-z0-9_-]{20,128}", token):
        return None
    with db() as con:
        row = con.execute(
            """SELECT g.id,g.name,g.phone,g.response
               FROM guest_tokens t JOIN guests g ON g.id=t.guest_id
               WHERE t.card_id=? AND t.token_hash=?""",
            (card_id, guest_token_hash(token)),
        ).fetchone()
    if not row:
        return None
    return {"id": row[0], "name": row[1], "phone": row[2], "response": row[3]}


# ----------------------------------------------------------------- NextSMS client
import logging as _logging
_logger = _logging.getLogger("cards.sms")

class SendError(Exception):
    pass


def ns_call(method, path, **kw):
    if not NS_TOKEN:
        raise SendError("NEXTSMS_TOKEN is not set on the server.")
    headers = {"Authorization": f"Bearer {NS_TOKEN}", "Accept": "application/json"}
    if method == "POST":
        headers["Content-Type"] = "application/json"
    _logger.info("NEXTSMS %s %s token_len=%d sender=%s", method, path, len(NS_TOKEN), NS_SENDER)
    try:
        r = requests.request(method, NS_API + path, headers=headers, timeout=30, **kw)
    except requests.RequestException as e:
        _logger.error("NEXTSMS unreachable %s%s: %s", NS_API, path, e)
        raise SendError(f"Could not reach NextSMS: {e}")
    try:
        data = r.json()
    except ValueError:
        data = {}
    _logger.info("NEXTSMS response %s %s -> HTTP %s body=%s", method, path, r.status_code, str(data)[:500])
    if r.status_code != 200:
        errs = data.get("errors")
        detail = "; ".join(f"{k}: {' '.join(v) if isinstance(v, list) else v}" for k, v in errs.items()) if isinstance(errs, dict) else ""
        msg = f"NextSMS error {r.status_code}: {data.get('message', 'request failed')} {detail}".strip()
        _logger.error(msg)
        raise SendError(msg)
    return data


def norm_number(raw):
    d = re.sub(r"\D", "", raw)
    if d.startswith("0") and len(d) == 10:
        d = "255" + d[1:]
    elif len(d) == 9:
        d = "255" + d
    return d if re.fullmatch(r"255\d{9}", d) else None


def parse_recipients(text):
    """One per line: 'number' or 'number, name'. Returns (recipients, bad_lines)."""
    seen, good, bad = set(), [], []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = re.split(r"[,;\t]", line, maxsplit=1)
        num = norm_number(parts[0])
        if not num:
            bad.append(line)
        elif num not in seen:
            seen.add(num)
            good.append({"to": num, "name": parts[1].strip() if len(parts) > 1 else ""})
    return good, bad


def parse_guest_workbook(raw):
    try:
        workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise ValueError("Upload a valid .xlsx guest workbook.") from exc

    try:
        rows = workbook.active.iter_rows(values_only=True)
        headers = next(rows, None)
        if not headers:
            raise ValueError("The Excel sheet is empty. Add Name and Phone columns.")

        def header_key(value):
            return re.sub(r"[\s_-]+", "", str(value or "").strip().lower())

        normalized = [header_key(value) for value in headers]
        name_headers = {"name", "guest", "guestname", "fullname", "jina", "jinalamgeni"}
        phone_headers = {
            "phone", "phonenumber", "mobile", "mobilenumber", "number", "simu", "nambayasimu",
        }
        name_index = next((i for i, value in enumerate(normalized) if value in name_headers), None)
        phone_index = next((i for i, value in enumerate(normalized) if value in phone_headers), None)
        if name_index is None or phone_index is None:
            raise ValueError("The first sheet must include Name and Phone columns.")

        guests, errors, seen = [], [], set()
        for row_number, row in enumerate(rows, start=2):
            if row_number > MAX_GUEST_WORKBOOK_ROWS + 1:
                raise ValueError(f"The workbook can contain at most {MAX_GUEST_WORKBOOK_ROWS} guest rows.")
            if not row or not any(value is not None and str(value).strip() for value in row):
                continue
            name = str(row[name_index] or "").strip() if name_index < len(row) else ""
            phone_value = row[phone_index] if phone_index < len(row) else ""
            if isinstance(phone_value, (int, float)) and float(phone_value).is_integer():
                raw_phone = str(int(phone_value))
            else:
                raw_phone = str(phone_value or "").strip()
            phone = norm_number(raw_phone)
            if not name or not phone:
                errors.append(f"Row {row_number}: enter a name and a valid Tanzania phone number.")
                continue
            if phone in seen:
                errors.append(f"Row {row_number}: duplicate phone number {phone} was skipped.")
                continue
            seen.add(phone)
            guests.append({"name": name[:100], "phone": phone})
        return guests, errors
    finally:
        workbook.close()


def workbook_bytes(sheet_name, headers, rows=()):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name
    sheet.append(headers)
    for row in rows:
        cells = []
        for value in row:
            text = "" if value is None else str(value)
            if text.lstrip().startswith(("=", "+", "-", "@")):
                text = "'" + text
            cells.append(text)
        sheet.append(cells)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column in sheet.columns:
        width = min(max(max(len(str(cell.value or "")) for cell in column) + 2, 12), 42)
        sheet.column_dimensions[column[0].column_letter].width = width
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def guest_token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def save_rsvp_verification(con, card_id, *, guest_id=None, feedback_id=None):
    token = secrets.token_urlsafe(24)
    con.execute(
        """INSERT INTO rsvp_verifications (token_hash, card_id, guest_id, feedback_id)
           VALUES (?, ?, ?, ?)""",
        (guest_token_hash(token), card_id, guest_id, feedback_id),
    )
    return token


def load_rsvp_verification(card_id, token):
    if not token or not re.fullmatch(r"[A-Za-z0-9_-]{20,128}", token):
        return None
    with db() as con:
        row = con.execute(
            """SELECT COALESCE(g.name, f.guest_name), COALESCE(g.response, f.response)
               FROM rsvp_verifications v
               LEFT JOIN guests g ON g.id=v.guest_id AND g.card_id=v.card_id
               LEFT JOIN feedback f ON f.id=v.feedback_id AND f.card_id=v.card_id
               WHERE v.card_id=? AND v.token_hash=?""",
            (card_id, guest_token_hash(token)),
        ).fetchone()
    if not row or not row[1]:
        return None
    return {"guest_name": row[0], "response": row[1]}


def has_attending_rsvp(card_id, phone):
    with db() as con:
        guest = con.execute(
            "SELECT response FROM guests WHERE card_id=? AND phone=?",
            (card_id, phone),
        ).fetchone()
        if guest:
            return guest[0] == "attending"
        feedback = con.execute(
            """SELECT response FROM feedback
               WHERE card_id=? AND guest_phone=?
               ORDER BY created_at DESC, id DESC LIMIT 1""",
            (card_id, phone),
        ).fetchone()
    return bool(feedback and feedback[0] == "attending")


def guest_invitation_url(link, token):
    return f"{link}?guest={quote(token, safe='')}#feedback"


def chunks(seq, n=500):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def send_card(request, card_id, c, link, channel, recips, text, form):
    ref = f"card-{card_id}"
    names = {r["to"]: r["name"] for r in recips}
    prepared = []
    for recipient in recips:
        token = secrets.token_urlsafe(24)
        prepared.append({
            **recipient,
            "invite_token": token,
            "invite_link": guest_invitation_url(link, token),
        })

    # Persist guest invitation tokens before contacting the SMS provider.
    # This prevents a provider timeout or response mismatch from producing
    # a link that does not exist in SQLite.
    with db() as con:
        for recipient in prepared:
            con.execute(
                """INSERT INTO guests (card_id, name, phone, invited_at)
                   VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(card_id, phone) DO UPDATE SET
                     name=CASE WHEN excluded.name != '' THEN excluded.name ELSE guests.name END,
                     invited_at=CURRENT_TIMESTAMP""",
                (card_id, recipient["name"], recipient["to"]),
            )
            guest_id = con.execute(
                "SELECT id FROM guests WHERE card_id=? AND phone=?",
                (card_id, recipient["to"]),
            ).fetchone()[0]
            con.execute(
                "INSERT OR IGNORE INTO guest_tokens (token_hash,guest_id,card_id) VALUES (?,?,?)",
                (guest_token_hash(recipient["invite_token"]), guest_id, card_id),
            )
    out = []

    def collect(data):
        batch_out = []
        for m in data.get("messages", []):
            st = m.get("status", {})
            mid = m.get("messageId")
            to_num = str(m.get("to", ""))
            batch_out.append(dict(to=to_num, name=names.get(to_num, ""),
                                  group=st.get("groupName", ""), detail=st.get("name", ""),
                                  mid=str(mid) if mid else None))
        out.extend(batch_out)
        return batch_out

    def format_text(recipient):
        return (text.replace("{name}", recipient["name"] or "Friend")
                .replace("{link}", recipient["invite_link"]))

    def record_batch(batch, batch_out):
        with db() as con:
            for recipient in batch:
                con.execute(
                    """INSERT INTO guests (card_id, name, phone, invited_at)
                       VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                       ON CONFLICT(card_id, phone) DO UPDATE SET
                         name=CASE WHEN excluded.name != '' THEN excluded.name ELSE guests.name END,
                         invited_at=CURRENT_TIMESTAMP""",
                    (card_id, recipient["name"], recipient["to"]),
                )
                guest_id = con.execute(
                    "SELECT id FROM guests WHERE card_id=? AND phone=?",
                    (card_id, recipient["to"]),
                ).fetchone()[0]
                con.execute(
                    "INSERT OR IGNORE INTO guest_tokens (token_hash,guest_id,card_id) VALUES (?,?,?)",
                    (guest_token_hash(recipient["invite_token"]), guest_id, card_id),
                )
            for item in batch_out:
                if item["mid"]:
                    con.execute(
                        """INSERT INTO sends
                           (card_id,to_num,name,channel,message_id,status)
                           VALUES (?,?,?,?,?,?)""",
                        (card_id, item["to"], item["name"], channel,
                         item["mid"], item["detail"] or item["group"]),
                    )

    for batch in chunks(prepared):
        if channel == "whatsapp":
            keys = [k.strip() for k in form.get("wa_params", "").split(",") if k.strip()]
            values = dict(title=c["title"], date=pretty_date(c["date"]) or "soon",
                          venue=c["venue"] or "the venue", link=link)
            body = {"account": form.get("wa_account", "").strip(),
                    "template": form.get("wa_template", "").strip(),
                    "to": [int(r["to"]) for r in batch], "reference": ref}
            if not body["account"] or not body["template"]:
                raise SendError("Enter your WhatsApp account and template name.")
            if "link" not in keys:
                raise SendError("Add a link placeholder to the WhatsApp template and its parameter list for RSVP tracking.")
            if keys:
                body["personalisation"] = [
                    {
                        k: ((r["name"] or "Guest") if k == "name"
                            else r["invite_link"] if k == "link"
                            else values.get(k, "-"))
                        for k in keys
                    }
                    for r in batch]
            batch_out = collect(ns_call("POST", "/api/whatsapp/v2/text/single", json=body))
        elif channel == "sms":
            messages = [
                {
                    "from": NS_SENDER,
                    "to": recipient["to"],
                    "text": format_text(recipient),
                }
                for recipient in batch
            ]
            if len(messages) == 1:
                message = messages[0]
                body = {
                    "from": message["from"],
                    "to": message["to"],
                    "text": message["text"],
                    "flash": 0,
                    "reference": ref,
                }
                path = "/api/sms/v2/text/single"
            else:
                body = {"messages": messages, "flash": 0, "reference": ref}
                path = "/api/sms/v2/text/multi"
            batch_out = collect(ns_call("POST", path, json=body))
        else:
            messages = [
                {"from": NS_SENDER, "to": recipient["to"], "text": format_text(recipient)}
                for recipient in batch
            ]
            if len(messages) == 1:
                body = {
                    "from": messages[0]["from"], "to": [messages[0]["to"]],
                    "text": messages[0]["text"], "reference": ref,
                }
                path = f"/api/{channel}/v2/text/single"
            else:
                body = {"messages": messages, "reference": ref}
                path = f"/api/{channel}/v2/text/multi"
            batch_out = collect(ns_call("POST", path, json=body))
        record_batch(batch, batch_out)
    return out


def default_text(c, link):
    if c["kind"] == "contribution":
        opening = f"nakualika uchangie: {c['title']}."
    else:
        opening = f"unakualikwa: {c['title']}."
    parts = [f"Hujambo {{name}}, {opening}"]
    when = ", ".join(value for value in (pretty_date_sw(c["date"]), c["time"]) if value)
    if when:
        parts.append(f"Wakati: {when}.")
    where = ", ".join(value for value in (c["venue"], c["address"]) if value)
    if where:
        parts.append(f"Mahali: {where}.")
    if c["kind"] == "contribution":
        contribution_details = ", ".join(value for value in (
            c["goal"],
            f"{c['method']} {c['pay_number']}".strip(),
        ) if value)
        if contribution_details:
            parts.append(f"Taarifa za mchango: {contribution_details}.")
    if c["rsvp"]:
        parts.append(f"Thibitisha: {c['rsvp']}.")
    parts.append("Fungua kadi: {link}")
    return " ".join(parts)


def manage_page(request, card_id, key, c, result=None, error=None, form=None, code=200,
                import_result=None, import_errors=None):
    link = card_url(request, card_id)
    with db() as con:
        sends = con.execute("SELECT to_num,name,channel,status,sent_at,message_id FROM sends WHERE card_id=? ORDER BY id DESC LIMIT 200",
                            (card_id,)).fetchall()
        feedback = con.execute(
            """SELECT guest_name,guest_phone,response,message,created_at
               FROM feedback WHERE card_id=? ORDER BY id DESC""",
            (card_id,),
        ).fetchall()
        guests = con.execute(
            """SELECT name,phone,response,message,created_at,invited_at,responded_at
               FROM guests WHERE card_id=? ORDER BY created_at,id""",
            (card_id,),
        ).fetchall()
        feedback_counts = con.execute(
            """SELECT COUNT(*),
                      COALESCE(SUM(CASE WHEN response='attending' THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN response='declined' THEN 1 ELSE 0 END), 0)
               FROM feedback WHERE card_id=?""",
            (card_id,),
        ).fetchone()
        guest_counts = con.execute(
            """SELECT COUNT(*),
                      COALESCE(SUM(CASE WHEN invited_at IS NOT NULL THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN response='attending' THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN response='declined' THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN invited_at IS NOT NULL AND response IS NULL THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN invited_at IS NULL THEN 1 ELSE 0 END), 0)
               FROM guests WHERE card_id=?""",
            (card_id,),
        ).fetchone()
    guest_rows = []
    for name, phone, response, message, created_at, invited_at, responded_at in guests:
        status = (
            "Attending" if response == "attending"
            else "Not attending" if response == "declined"
            else "Awaiting RSVP" if invited_at
            else "Not sent"
        )
        guest_rows.append({
            "name": name, "phone": phone, "status": status, "message": message,
            "date": responded_at or invited_at or created_at,
        })
    f = form or {}
    recipient_text = f.get("recipients")
    if recipient_text is None:
        recipient_text = "\n".join(f"{guest['phone']}, {guest['name']}" for guest in guest_rows)
    return templates.TemplateResponse(
        request=request,
        name="manage.html",
        context={
            "c": c, "card_id": card_id, "key": key, "link": link, "sends": sends,
            "feedback": feedback, "guest_rows": guest_rows,
            "rsvp_counts": {
                "guests": guest_counts[0], "invited": guest_counts[1],
                "attending": guest_counts[2] + feedback_counts[1],
                "declined": guest_counts[3] + feedback_counts[2],
                "pending": guest_counts[4], "not_sent": guest_counts[5],
                "total": guest_counts[2] + guest_counts[3] + feedback_counts[0],
            },
            "result": result, "error": error, "import_result": import_result,
            "import_errors": import_errors or [], "channels": CHANNELS,
            "configured": bool(NS_TOKEN), "sender": NS_SENDER, "f": f,
            "text": f.get("text") or default_text(c, link),
            "recipients": recipient_text, "channel": f.get("channel", "sms"),
            "wa_account": f.get("wa_account", WA_ACCOUNT),
            "wa_template": f.get("wa_template", WA_TEMPLATE),
            "wa_params": f.get("wa_params", WA_PARAMS),
            "share": "https://wa.me/?text=" + quote(f"Karibu kwenye {c['title']}\nFungua kadi: {link}"),
        },
        status_code=code,
    )


# ---------------------------------------------------------------------- routes
def list_style_images():
    if not os.path.isdir(STYLES_DIR):
        return []
    files = []
    for name in os.listdir(STYLES_DIR):
        if re.fullmatch(r"[A-Za-z0-9._-]+\.(?:jpe?g|png|webp)", name, re.IGNORECASE):
            files.append(name)
    def key(name):
        m = re.match(r"(\d+)", name)
        return (int(m.group(1)) if m else 9999, name.lower())
    return sorted(files, key=key)


@router.get("/styles/{filename}", name="style_image")
async def style_image(filename: str):
    if not re.fullmatch(r"[A-Za-z0-9._-]+\.(?:jpe?g|png|webp)", filename, re.IGNORECASE):
        raise HTTPException(status_code=404, detail="Style not found")
    image_path = os.path.join(STYLES_DIR, filename)
    if not os.path.isfile(image_path):
        raise HTTPException(status_code=404, detail="Style not found")
    media = "image/png" if filename.lower().endswith(".png") else "image/webp" if filename.lower().endswith(".webp") else "image/jpeg"
    return FileResponse(image_path, media_type=media, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/")
async def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"c": DEFAULTS, "themes": THEMES, "kinds": KINDS, "style_images": list_style_images(), "error": None},
    )


@router.post("/create")
async def create(request: Request, user: dict | None = Depends(optional_tenant_user)):
    tenant_id = None
    if user:
        tenant_id, tenant_email = tenant_identity(user)
        assign_legacy_cards(tenant_id, tenant_email)
    form = await request.form()
    c = {k: str(form.get(k, "")).strip()[:n] for k, n in LIMITS.items()}
    c["kind"] = form.get("kind") if form.get("kind") in KINDS else "invitation"
    c["theme"] = form.get("theme") if form.get("theme") in THEMES else "wine"
    bg_image = str(form.get("bg_image", "")).strip()
    allowed_bg = set(list_style_images())
    c["bg_image"] = bg_image if bg_image in allowed_bg else ""
    error = None
    if not c["title"]:
        error = "Add a title for your card."
    elif c["kind"] == "invitation" and not c["venue"]:
        error = "Add the venue where the event will be held."
    elif c["kind"] == "invitation" and not c["date"]:
        error = "Add the event date to show its countdown on the invitation."
    elif c["kind"] == "invitation":
        try:
            if datetime.strptime(c["date"], "%Y-%m-%d").strftime("%Y-%m-%d") != c["date"]:
                raise ValueError
        except ValueError:
            error = "Enter a valid event date."
    if error:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "c": {**DEFAULTS, **c}, "themes": THEMES, "kinds": KINDS, "style_images": list_style_images(),
                "error": error,
            },
            status_code=400,
        )
    try:
        c["image"] = await save_couple_image(form.get("couple_image"))
    except ValueError as exc:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "c": {**DEFAULTS, **c}, "themes": THEMES, "kinds": KINDS, "style_images": list_style_images(),
                "error": str(exc),
            },
            status_code=400,
        )
    card_id, key = secrets.token_urlsafe(6), secrets.token_urlsafe(16)
    c["key"] = key                      # owner secret: unlocks the send page, never shown on the public card
    try:
        with db() as con:
            con.execute(
                "INSERT INTO cards (id, data, tenant_id) VALUES (?, ?, ?)",
                (card_id, json.dumps(c), tenant_id),
            )
    except sqlite3.Error as exc:
        _logger.error("Could not save card %s: %s", card_id, exc)
        raise HTTPException(
            status_code=503,
            detail="The card database is temporarily unavailable. Please try again.",
        ) from exc
    return RedirectResponse(
        request.url_for("manage", card_id=card_id, key=key),
        status_code=303,
    )


@router.get("/uploads/{filename}", name="couple_image")
async def couple_image(filename: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.(?:jpg|png)", filename):
        raise HTTPException(status_code=404, detail="Image not found")
    image_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.isfile(image_path):
        raise HTTPException(status_code=404, detail="Image not found")
    media = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
    return FileResponse(
        image_path,
        media_type=media,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/card/{card_id}")
async def view(request: Request, card_id: str):
    c = load(card_id)
    link = card_url(request, card_id)
    share = "https://wa.me/?text=" + quote(f"Karibu kwenye {c['title']}\nFungua kadi: {link}")
    invite_token = request.query_params.get("guest", "")
    invite = load_guest_invite(card_id, invite_token)
    if invite_token and not invite:
        raise HTTPException(status_code=404, detail="This guest invitation link is not valid.")
    verification_token = request.query_params.get("verify", "")
    verification = load_rsvp_verification(card_id, verification_token)
    feedback_response = (
        verification["response"] if verification
        else invite["response"] if invite
        else None
    )
    rsvp_id = request.query_params.get("rsvp", "")
    if feedback_response is None and re.fullmatch(r"[0-9]{1,18}", rsvp_id):
        with db() as con:
            row = con.execute(
                "SELECT response FROM feedback WHERE id=? AND card_id=?",
                (rsvp_id, card_id),
            ).fetchone()
        if row:
            feedback_response = row[0]
    response = templates.TemplateResponse(
        request=request,
        name="card.html",
        context={
            "c": c,
            "card_id": card_id,
            "link": link,
            "share": share,
            "feedback_sent": feedback_response is not None or request.query_params.get("feedback") == "sent",
            "feedback_response": feedback_response,
            "verification_token": verification_token if verification and feedback_response == "attending" else "",
            "feedback_error": None,
            "guest_name": verification["guest_name"] if verification else invite["name"] if invite else "",
            "guest_phone": invite["phone"] if invite else "",
            "invite_token": invite_token,
            "selected_response": "",
            "feedback_message": "",
        },
    )
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@router.post("/card/{card_id}/feedback")
async def submit_feedback(request: Request, card_id: str):
    c = load(card_id)
    form = await request.form()
    guest_name = str(form.get("guest_name", "")).strip()[:100] or "Guest"
    response = str(form.get("response", "")).strip()
    message = str(form.get("message", "")).strip()[:500]
    invite_token = str(form.get("guest_token") or request.query_params.get("guest", "")).strip()
    invite = load_guest_invite(card_id, invite_token)
    if invite_token and not invite:
        raise HTTPException(status_code=404, detail="This guest invitation link is not valid.")
    guest_phone = invite["phone"] if invite else norm_number(str(form.get("guest_phone", "")).strip())
    if not guest_phone:
        guest_phone = f"anon-{secrets.token_hex(6)}"
    error = None
    if response not in {"attending", "declined"}:
        error = "Choose whether you can attend."
    if error:
        link = card_url(request, card_id)
        share = "https://wa.me/?text=" + quote(f"Karibu kwenye {c['title']}\nFungua kadi: {link}")
        return templates.TemplateResponse(
            request=request,
            name="card.html",
            context={
                "c": c,
                "card_id": card_id,
                "link": link,
                "share": share,
                "feedback_sent": False,
                "feedback_response": None,
                "feedback_error": error,
                "guest_name": guest_name,
                "guest_phone": guest_phone or str(form.get("guest_phone", "")).strip(),
                "invite_token": invite_token,
                "selected_response": response,
                "feedback_message": message,
            },
            status_code=400,
        )
    if invite:
        with db() as con:
            con.execute(
                """UPDATE guests SET name=?,response=?,message=?,responded_at=CURRENT_TIMESTAMP
                   WHERE id=? AND card_id=?""",
                (guest_name, response, message, invite["id"], card_id),
            )
            verification_token = save_rsvp_verification(
                con, card_id, guest_id=invite["id"],
            )
        return RedirectResponse(
            f"{request.url_for('view', card_id=card_id)}?verify={quote(verification_token, safe='')}#feedback",
            status_code=303,
        )
    with db() as con:
        invited_guest = con.execute(
            "SELECT id FROM guests WHERE card_id=? AND phone=?",
            (card_id, guest_phone),
        ).fetchone()
        if invited_guest:
            con.execute(
                """UPDATE guests SET name=?,response=?,message=?,responded_at=CURRENT_TIMESTAMP
                   WHERE id=? AND card_id=?""",
                (guest_name, response, message, invited_guest[0], card_id),
            )
            verification_token = save_rsvp_verification(
                con, card_id, guest_id=invited_guest[0],
            )
        else:
            cursor = con.execute(
                """INSERT INTO feedback (card_id, guest_name, guest_phone, response, message)
                   VALUES (?, ?, ?, ?, ?)""",
                (card_id, guest_name, guest_phone, response, message),
            )
            verification_token = save_rsvp_verification(
                con, card_id, feedback_id=cursor.lastrowid,
            )
    return RedirectResponse(
        f"{request.url_for('view', card_id=card_id)}?verify={quote(verification_token, safe='')}#feedback",
        status_code=303,
    )


@router.get("/verify/{card_id}/{token}", name="rsvp_verification")
async def rsvp_verification(request: Request, card_id: str, token: str):
    c = load(card_id)
    verification = load_rsvp_verification(card_id, token)
    verified = bool(verification and verification["response"] == "attending")
    return templates.TemplateResponse(
        request=request,
        name="verify.html",
        context={
            "c": c,
            "verified": verified,
            "guest_name": verification["guest_name"] if verified else "",
        },
        status_code=200 if verified else 404,
    )


@router.get("/verify-event/{card_id}", name="event_verification")
async def event_verification(request: Request, card_id: str):
    return templates.TemplateResponse(
        request=request,
        name="event_verify.html",
        context={
            "c": load(card_id),
            "card_id": card_id,
            "submitted": False,
            "verified": False,
        },
    )


@router.post("/verify-event/{card_id}", name="event_verification_submit")
async def event_verification_submit(request: Request, card_id: str):
    form = await request.form()
    phone = norm_number(str(form.get("guest_phone") or "").strip())
    verified = bool(phone and has_attending_rsvp(card_id, phone))
    return templates.TemplateResponse(
        request=request,
        name="event_verify.html",
        context={
            "c": load(card_id),
            "card_id": card_id,
            "submitted": True,
            "verified": verified,
        },
    )


@router.get("/verification/{card_id}/qr.png", name="event_verification_qr")
async def event_verification_qr(request: Request, card_id: str):
    load(card_id)
    verification_url = public_url(request, "event_verification", card_id=card_id)
    return Response(
        content=qr_png(verification_url).getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="event-rsvp-{card_id}.png"'},
    )


@router.get("/verification/{card_id}/{token}/qr.png", name="rsvp_verification_qr")
async def rsvp_verification_qr(request: Request, card_id: str, token: str):
    load(card_id)
    verification = load_rsvp_verification(card_id, token)
    if not verification or verification["response"] != "attending":
        raise HTTPException(status_code=404, detail="Verified RSVP not found.")
    verification_url = public_url(
        request, "rsvp_verification", card_id=card_id, token=token,
    )
    return Response(
        content=qr_png(verification_url).getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="verified-rsvp-{card_id}.png"'},
    )


@router.get("/manage/{card_id}/{key}")
async def manage(request: Request, card_id: str, key: str):
    c = load_owned(card_id, key)
    return manage_page(request, card_id, key, c)


@router.get("/manage/{card_id}/{key}/guests/template.xlsx", name="guest_template")
async def guest_template(card_id: str, key: str):
    load_owned(card_id, key)
    content = workbook_bytes("Guests", ("Name", "Phone"))
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="guest-list-template-{card_id}.xlsx"'},
    )


@router.post("/manage/{card_id}/{key}/guests/import", name="import_guests")
async def import_guests(request: Request, card_id: str, key: str):
    c = load_owned(card_id, key)
    form = await request.form()
    upload = form.get("guest_file")
    if not isinstance(upload, UploadFile) or not upload.filename:
        return manage_page(request, card_id, key, c, error="Choose an .xlsx guest list to upload.", code=400)
    if not upload.filename.lower().endswith(".xlsx"):
        await upload.close()
        return manage_page(request, card_id, key, c, error="Upload an Excel workbook with the .xlsx extension.", code=400)
    try:
        raw = await upload.read(MAX_GUEST_WORKBOOK_BYTES + 1)
    finally:
        await upload.close()
    if len(raw) > MAX_GUEST_WORKBOOK_BYTES:
        return manage_page(request, card_id, key, c, error="The guest workbook must be 5 MB or smaller.", code=400)
    try:
        guests, errors = parse_guest_workbook(raw)
    except ValueError as exc:
        return manage_page(request, card_id, key, c, error=str(exc), code=400)
    if not guests:
        return manage_page(
            request, card_id, key, c,
            error="No valid guests were found. Check the Name and Phone columns.",
            import_errors=errors[:20], code=400,
        )
    with db() as con:
        for guest in guests:
            con.execute(
                """INSERT INTO guests (card_id, name, phone) VALUES (?, ?, ?)
                   ON CONFLICT(card_id, phone) DO UPDATE SET
                     name=CASE WHEN excluded.name != '' THEN excluded.name ELSE guests.name END""",
                (card_id, guest["name"], guest["phone"]),
            )
    return manage_page(
        request, card_id, key, c,
        import_result={"imported": len(guests), "skipped": len(errors)},
        import_errors=errors[:20],
    )


@router.get("/manage/{card_id}/{key}/attendance.xlsx", name="attendance_report")
async def attendance_report(card_id: str, key: str):
    load_owned(card_id, key)
    with db() as con:
        guests = con.execute(
            """SELECT name,phone,response,message,invited_at,responded_at
               FROM guests WHERE card_id=? ORDER BY name,phone""",
            (card_id,),
        ).fetchall()
        feedback = con.execute(
            """SELECT guest_name,guest_phone,response,message,created_at
               FROM feedback WHERE card_id=? ORDER BY guest_name""",
            (card_id,),
        ).fetchall()
    rows = []
    for name, phone, response, message, invited_at, responded_at in guests:
        status = (
            "Attending" if response == "attending"
            else "Not attending" if response == "declined"
            else "Awaiting RSVP" if invited_at
            else "Not sent"
        )
        rows.append((name, phone, status, message, invited_at or "", responded_at or ""))
    for name, phone, response, message, created_at in feedback:
        status = "Attending" if response == "attending" else "Not attending"
        rows.append((name, phone, status, message, "", created_at))
    content = workbook_bytes(
        "Attendance",
        ("Name", "Phone", "Attendance status", "RSVP message", "Invitation sent", "RSVP received"),
        rows,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="attendance-report-{card_id}.xlsx"'},
    )


def tenant_rsvp_report(tenant_id):
    with db() as con:
        guests = con.execute(
            """SELECT 'guest',g.id,g.card_id,c.data,g.name,g.phone,g.response,g.message,
                      COALESCE(g.responded_at,g.created_at)
               FROM guests g JOIN cards c ON c.id=g.card_id
               WHERE c.tenant_id=? AND g.response IN ('attending','declined')""",
            (tenant_id,),
        ).fetchall()
        feedback = con.execute(
            """SELECT 'feedback',f.id,f.card_id,c.data,f.guest_name,f.guest_phone,
                      f.response,f.message,f.created_at
               FROM feedback f JOIN cards c ON c.id=f.card_id
               WHERE c.tenant_id=? AND f.response IN ('attending','declined')
               ORDER BY f.id DESC""",
            (tenant_id,),
        ).fetchall()

    records = []
    for source, record_id, card_id, card_json, name, phone, response, message, responded_at in [*guests, *feedback]:
        card = json.loads(card_json)
        records.append({
            "record_source": source,
            "record_id": record_id,
            "card_id": card_id,
            "event": card.get("title", ""),
            "name": name,
            "phone": phone,
            "response": response,
            "message": message,
            "responded_at": responded_at or "",
        })

    records.sort(key=lambda row: row["responded_at"], reverse=True)
    latest_by_guest = {}
    records_without_phone = []
    for record in records:
        if record["phone"]:
            latest_by_guest.setdefault((record["card_id"], record["phone"]), record)
        else:
            records_without_phone.append(record)
    records = [*latest_by_guest.values(), *records_without_phone]
    records.sort(key=lambda row: row["responded_at"], reverse=True)

    return {
        "summary": {
            "total": len(records),
            "attending": sum(row["response"] == "attending" for row in records),
            "not_attending": sum(row["response"] == "declined" for row in records),
        },
        "records": records,
    }


@router.get("/tenant/rsvps")
async def tenant_rsvps(user: dict = Depends(AuthMiddleware())):
    tenant_id, email = tenant_identity(user)
    assign_legacy_cards(tenant_id, email)
    return tenant_rsvp_report(tenant_id)


@router.delete("/tenant/rsvps/{record_source}/{record_id}")
async def delete_tenant_rsvp(
    record_source: str,
    record_id: int,
    user: dict = Depends(AuthMiddleware()),
):
    tenant_id, email = tenant_identity(user)
    assign_legacy_cards(tenant_id, email)
    with db() as con:
        if record_source == "guest":
            result = con.execute(
                """UPDATE guests SET response=NULL,message='',responded_at=NULL
                   WHERE id=? AND response IN ('attending','declined')
                     AND EXISTS (
                         SELECT 1 FROM cards
                         WHERE cards.id=guests.card_id AND cards.tenant_id=?
                     )""",
                (record_id, tenant_id),
            )
        elif record_source == "feedback":
            result = con.execute(
                """DELETE FROM feedback
                   WHERE id=? AND response IN ('attending','declined')
                     AND EXISTS (
                         SELECT 1 FROM cards
                         WHERE cards.id=feedback.card_id AND cards.tenant_id=?
                     )""",
                (record_id, tenant_id),
            )
        else:
            raise HTTPException(status_code=404, detail="RSVP record not found.")

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="RSVP record not found.")
    return {"deleted": True}


@router.get("/tenant/rsvps.xlsx")
async def tenant_rsvp_export(user: dict = Depends(AuthMiddleware())):
    tenant_id, email = tenant_identity(user)
    assign_legacy_cards(tenant_id, email)
    report = tenant_rsvp_report(tenant_id)
    rows = [
        (
            record["event"], record["name"], record["phone"],
            "Attending" if record["response"] == "attending" else "Not attending",
            record["message"], record["responded_at"],
        )
        for record in report["records"]
    ]
    content = workbook_bytes(
        "RSVPs",
        ("Event", "Guest", "Phone", "Response", "Message", "Response date"),
        rows,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="rsvp-records.xlsx"'},
    )


@router.post("/manage/{card_id}/{key}/send")
async def send(request: Request, card_id: str, key: str, user: dict | None = Depends(optional_tenant_user)):
    c = load_owned(card_id, key)
    form = dict(await request.form())
    channel = form.get("channel") if form.get("channel") in CHANNELS else "sms"
    form["channel"] = channel
    recips, bad = parse_recipients(form.get("recipients", ""))
    amount = max(1, len(recips))
    # Tenant sending: deduct from the authenticated tenant's package credits,
    # not the card creator (cards may be created anonymously with tenant_id=NULL).
    send_tenant_id = None
    if user:
        send_tenant_id, _ = tenant_identity(user)
        await require_card_access(int(send_tenant_id), amount=amount, channel=channel)
    text = form.get("text", "").strip()
    err = None
    if not recips:
        err = "Add at least one valid phone number (255712345678 or 0712345678)."
    elif channel != "whatsapp" and not text:
        err = "Write the message to send."
    elif channel != "whatsapp" and "{link}" not in text:
        text = (text + " " + "{link}").strip() if text else "{link}"
        form["text"] = text
    elif channel == "sms" and not NS_SENDER:
        err = "NEXTSMS_SENDER (your approved Sender ID) is not set on the server."
    if err:
        return manage_page(request, card_id, key, c, error=err, form=form, code=400)
    reserved = amount if send_tenant_id else 0
    if send_tenant_id and reserved > 0:
        # reserve tenant package credits first; admin NextSMS balance does not grant tenant sends
        await consume_card_credit(int(send_tenant_id), amount=reserved, channel=channel)
    try:
        out = await run_in_threadpool(
            send_card, request, card_id, c, card_url(request, card_id),
            channel, recips, text, form,
        )
        accepted = sum(1 for o in out if o.get("group") != "REJECTED")
        rejected = max(0, reserved - accepted)
        if send_tenant_id and rejected > 0:
            await refund_card_credit(int(send_tenant_id), amount=rejected, channel=channel)
    except HTTPException as e:
        if send_tenant_id and reserved > 0:
            try:
                await refund_card_credit(int(send_tenant_id), amount=reserved, channel=channel)
            except Exception:
                _logger.exception("Failed to refund reserved credits after HTTPException")
        return manage_page(request, card_id, key, c, error=e.detail, form=form, code=e.status_code)
    except SendError as e:
        if send_tenant_id and reserved > 0:
            try:
                await refund_card_credit(int(send_tenant_id), amount=reserved, channel=channel)
            except Exception:
                _logger.exception("Failed to refund reserved credits after SendError")
        return manage_page(request, card_id, key, c, error=str(e), form=form)
    except Exception as e:  # noqa: BLE001
        if send_tenant_id and reserved > 0:
            try:
                await refund_card_credit(int(send_tenant_id), amount=reserved, channel=channel)
            except Exception:
                _logger.exception("Failed to refund reserved credits after unexpected error")
        return manage_page(request, card_id, key, c, error=f"Send failed: {e}", form=form)
    result = dict(rows=out, bad=bad,
                  ok=sum(1 for o in out if o["group"] != "REJECTED"))
    return manage_page(request, card_id, key, c, result=result, form=form)


@router.post("/manage/{card_id}/{key}/refresh")
async def refresh(request: Request, card_id: str, key: str):
    c = load_owned(card_id, key)
    error = await run_in_threadpool(refresh_statuses, card_id)
    return manage_page(request, card_id, key, c, error=error)


def refresh_statuses(card_id):
    with db() as con:
        pending = [r[0] for r in con.execute(
            "SELECT message_id FROM sends WHERE card_id=? AND message_id IS NOT NULL AND status NOT IN (%s)"
            % ",".join("?" * len(FINAL)), (card_id, *FINAL))]
    try:
        for batch in chunks(pending, 50):
            data = ns_call("GET", "/api/v2/reports", params=[("messageId", m) for m in batch] + [("size", 200)])
            with db() as con:
                for report in data.get("results", []):
                    con.execute("UPDATE sends SET status=? WHERE message_id=?",
                                (report.get("delivery") or report.get("status", {}).get("name", ""),
                                 str(report["messageId"])))
    except SendError as e:
        return str(e)
    return None


@router.api_route("/webhook/nextsms", methods=["GET", "POST"])
async def webhook(request: Request):
    if request.method == "GET":
        return {"status": "ok", "callback": CALLBACK_URL}
    try:
        data = await request.json()
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if NS_VERIFY and data.get("token") != NS_VERIFY:
        raise HTTPException(status_code=403, detail="Invalid verification token")
    if data.get("messageId") and data.get("status"):
        with db() as con:
            con.execute("UPDATE sends SET status=? WHERE message_id=?", (data["status"], str(data["messageId"])))
    return Response(status_code=200)


@router.post("/sms-test")
async def sms_test(request: Request):
    """Diagnostic: send a single test SMS to verify NextSMS connectivity and credentials.

    Body JSON: {"to": "2557XXXXXXXX", "text": "test message"}
    Returns the NextSMS response or the exact error.
    """
    form = await request.json()
    to = form.get("to")
    text = form.get("text") or "FontSmartCards SMS test"
    if not to:
        raise HTTPException(status_code=400, detail="Provide 'to' phone number.")
    try:
        out = await run_in_threadpool(
            send_card_direct, to, text
        )
        return {"ok": True, "nextsms": out}
    except SendError as e:
        return {"ok": False, "error": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Send failed: {e}"}


def send_card_direct(to, text):
    """Send one SMS directly via NextSMS (no card/guest tracking)."""
    body = {
        "from": NS_SENDER,
        "to": to,
        "text": text,
        "flash": 0,
        "reference": "sms-test",
    }
    return ns_call("POST", "/api/sms/v2/text/single", json=body)
