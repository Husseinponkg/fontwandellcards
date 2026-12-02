"""Invitation and contribution card routes and services."""
import io
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime
from urllib.parse import quote

import qrcode
import requests
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.datastructures import UploadFile
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

BASE_DIR = os.path.dirname(__file__)
TEMPLATE_DIR = os.path.join(BASE_DIR, "invite_cards", "templates")
STATIC_DIR = os.path.join(BASE_DIR, "invite_cards", "static")
UPLOAD_DIR = os.path.join(os.path.dirname(BASE_DIR), "uploads", "card-images")
QR_PREVIEW_IMAGE = os.path.join(BASE_DIR, "image.png")
router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATE_DIR)
DB = os.path.join(BASE_DIR, "cards.db")
BASE_URL = os.environ.get("BASE_URL", "https://fontwandelevents.com").rstrip("/")  # public address of this app
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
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
    "blue": "Blue Garden",
    "navy": "Navy & Gold",
    "ivory": "Ivory Floral",
    "wine": "Wine & Gold",
    "forest": "Forest",
    "plum": "Plum",
    "linen": "Linen",
    "sendoff": "Send-off Poster",
}
KINDS = {"invitation": "Invitation", "contribution": "Contribution"}
CHANNELS = {
    "sms": "Internet SMS (any phone)",
    "mobile": "Mobile SMS (my SIM)",
    "whatsapp": "WhatsApp",
}
LIMITS = dict(headline=60, title=120, host=80, message=500, date=10, time=30, venue=120,
              address=160, dress=60, rsvp=120, goal=60, method=40, pay_number=40,
              pay_name=80, pay_ref=60, deadline=10)
DEFAULTS = dict(kind="invitation", theme="blue", headline="You are invited to",
                title="", host="", message="", date="", time="", venue="", address="",
                dress="", rsvp="", goal="", method="", pay_number="", pay_name="",
                pay_ref="", deadline="", image="")
FINAL = {"DELIVERED", "READ", "UNDELIVERABLE", "EXPIRED", "REJECTED", "FAILED"}


def db():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS cards (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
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
    return con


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
            image = ImageOps.exif_transpose(source)
            image.thumbnail((1600, 1600))
            if "A" in image.getbands() or "transparency" in image.info:
                rgba = image.convert("RGBA")
                normalized = Image.new("RGB", rgba.size, "white")
                normalized.paste(rgba, mask=rgba.getchannel("A"))
                image = normalized
            else:
                image = image.convert("RGB")

            output = io.BytesIO()
            image.save(output, format="JPEG", quality=88, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Upload a valid JPEG, PNG, or WebP couple photo.") from exc

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filename = f"{secrets.token_hex(16)}.jpg"
    with open(os.path.join(UPLOAD_DIR, filename), "xb") as image_file:
        image_file.write(output.getvalue())
    return filename


def pretty_date(v):
    try:
        return datetime.strptime(v, "%Y-%m-%d").strftime("%A, %d %B %Y")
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


# ----------------------------------------------------------------- NextSMS client
class SendError(Exception):
    pass


def ns_call(method, path, **kw):
    if not NS_TOKEN:
        raise SendError("NEXTSMS_TOKEN is not set on the server.")
    headers = {"Authorization": f"Bearer {NS_TOKEN}", "Accept": "application/json"}
    if method == "POST":
        headers["Content-Type"] = "application/json"
    try:
        r = requests.request(method, NS_API + path, headers=headers, timeout=30, **kw)
    except requests.RequestException as e:
        raise SendError(f"Could not reach NextSMS: {e}")
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code != 200:
        errs = data.get("errors")
        detail = "; ".join(f"{k}: {' '.join(v) if isinstance(v, list) else v}" for k, v in errs.items()) if isinstance(errs, dict) else ""
        raise SendError(f"NextSMS error {r.status_code}: {data.get('message', 'request failed')} {detail}".strip())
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


def chunks(seq, n=500):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def send_card(request, card_id, c, link, channel, recips, text, form, test):
    ref = f"card-{card_id}"
    prefix = "/test" if test else ""
    names = {r["to"]: r["name"] for r in recips}
    out = []

    def collect(data):
        for m in data.get("messages", []):
            st = m.get("status", {})
            mid = m.get("messageId")
            out.append(dict(to=m.get("to", ""), name=names.get(m.get("to"), ""),
                            group=st.get("groupName", ""), detail=st.get("name", ""),
                            mid=str(mid) if mid else None))

    for batch in chunks(recips):
        if channel == "whatsapp":
            keys = [k.strip() for k in form.get("wa_params", "").split(",") if k.strip()]
            values = dict(title=c["title"], date=pretty_date(c["date"]) or "soon",
                          venue=c["venue"] or "the venue", link=link)
            body = {"account": form.get("wa_account", "").strip(),
                    "template": form.get("wa_template", "").strip(),
                    "to": [int(r["to"]) for r in batch], "reference": ref}
            if not body["account"] or not body["template"]:
                raise SendError("Enter your WhatsApp account and template name.")
            if keys:
                body["personalisation"] = [
                    {k: (r["name"] or "Guest") if k == "name" else values.get(k, "-") for k in keys}
                    for r in batch]
            if form.get("wa_qr_header") and card_id:
                body["header"] = {"image": {"file": public_url(request, "qr", card_id=card_id)}}
            collect(ns_call("POST", f"/api/whatsapp/v2{prefix}/text/single", json=body))
        elif channel == "sms":
            messages = [
                {
                    "from": NS_SENDER,
                    "to": recipient["to"],
                    "text": text.replace("{name}", recipient["name"] or "Friend"),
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
                path = f"/api/sms/v2{prefix}/text/single"
            else:
                body = {"messages": messages, "flash": 0, "reference": ref}
                path = f"/api/sms/v2{prefix}/text/multi"
            collect(ns_call("POST", path, json=body))
        elif "{name}" in text:
            msgs = [{"from": NS_SENDER, "to": r["to"], "text": text.replace("{name}", r["name"] or "Friend")}
                    for r in batch]
            collect(ns_call("POST", f"/api/{channel}/v2{prefix}/text/multi", json={"messages": msgs, "reference": ref}))
        else:
            body = {"from": NS_SENDER, "to": [r["to"] for r in batch], "text": text, "reference": ref}
            collect(ns_call("POST", f"/api/{channel}/v2{prefix}/text/single", json=body))

    if not test:
        with db() as con:
            for o in out:
                if o["mid"]:
                    con.execute("INSERT INTO sends (card_id,to_num,name,channel,message_id,status) VALUES (?,?,?,?,?,?)",
                                (card_id, o["to"], o["name"], channel, o["mid"], o["detail"] or o["group"]))
    return out


def default_text(c, link):
    if c["kind"] == "contribution":
        opening = f"you are invited to contribute: {c['title']}."
    else:
        opening = f"you are invited: {c['title']}."
    parts = [f"Dear {{name}}, {opening}"]
    when = ", ".join(value for value in (pretty_date(c["date"]), c["time"]) if value)
    if when:
        parts.append(f"When: {when}.")
    where = ", ".join(value for value in (c["venue"], c["address"]) if value)
    if where:
        parts.append(f"Where: {where}.")
    if c["kind"] == "contribution":
        contribution_details = ", ".join(value for value in (
            c["goal"],
            f"{c['method']} {c['pay_number']}".strip(),
        ) if value)
        if contribution_details:
            parts.append(f"Contribution details: {contribution_details}.")
    if c["rsvp"]:
        parts.append(f"RSVP: {c['rsvp']}.")
    parts.append(f"Card details: {link}")
    return " ".join(parts)


def manage_page(request, card_id, key, c, result=None, error=None, form=None, code=200):
    link = card_url(request, card_id)
    with db() as con:
        sends = con.execute("SELECT to_num,name,channel,status,sent_at,message_id FROM sends WHERE card_id=? ORDER BY id DESC LIMIT 200",
                            (card_id,)).fetchall()
        feedback = con.execute(
            "SELECT guest_name,response,message,created_at FROM feedback WHERE card_id=? ORDER BY id DESC LIMIT 200",
            (card_id,),
        ).fetchall()
        rsvp_counts = con.execute(
            """SELECT COUNT(*),
                      COALESCE(SUM(CASE WHEN response='attending' THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN response='declined' THEN 1 ELSE 0 END), 0)
               FROM feedback WHERE card_id=?""",
            (card_id,),
        ).fetchone()
    f = form or {}
    return templates.TemplateResponse(
        request=request,
        name="manage.html",
        context={
            "c": c, "card_id": card_id, "key": key, "link": link, "sends": sends,
            "feedback": feedback,
            "rsvp_counts": {
                "total": rsvp_counts[0], "attending": rsvp_counts[1], "declined": rsvp_counts[2],
            },
            "result": result, "error": error, "channels": CHANNELS,
            "configured": bool(NS_TOKEN), "sender": NS_SENDER, "f": f,
            "text": f.get("text") or default_text(c, link),
            "recipients": f.get("recipients", ""), "channel": f.get("channel", "sms"),
            "wa_account": f.get("wa_account", WA_ACCOUNT),
            "wa_template": f.get("wa_template", WA_TEMPLATE),
            "wa_params": f.get("wa_params", WA_PARAMS),
            "share": "https://wa.me/?text=" + quote(f"{c['title']} - {link}"),
        },
        status_code=code,
    )


# ---------------------------------------------------------------------- routes
@router.get("/")
async def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"c": DEFAULTS, "themes": THEMES, "kinds": KINDS, "error": None},
    )


@router.post("/create")
async def create(request: Request):
    form = await request.form()
    c = {k: str(form.get(k, "")).strip()[:n] for k, n in LIMITS.items()}
    c["kind"] = form.get("kind") if form.get("kind") in KINDS else "invitation"
    c["theme"] = form.get("theme") if form.get("theme") in THEMES else "wine"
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
                "c": {**DEFAULTS, **c}, "themes": THEMES, "kinds": KINDS,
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
                "c": {**DEFAULTS, **c}, "themes": THEMES, "kinds": KINDS,
                "error": str(exc),
            },
            status_code=400,
        )
    card_id, key = secrets.token_urlsafe(6), secrets.token_urlsafe(16)
    c["key"] = key                      # owner secret: unlocks the send page, never shown on the public card
    with db() as con:
        con.execute("INSERT INTO cards VALUES (?, ?)", (card_id, json.dumps(c)))
    return RedirectResponse(
        request.url_for("manage", card_id=card_id, key=key),
        status_code=303,
    )


@router.get("/uploads/{filename}", name="couple_image")
async def couple_image(filename: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.jpg", filename):
        raise HTTPException(status_code=404, detail="Image not found")
    image_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.isfile(image_path):
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(
        image_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/card/{card_id}")
async def view(request: Request, card_id: str):
    c = load(card_id)
    link = card_url(request, card_id)
    share = "https://wa.me/?text=" + quote(f"{c['title']} - {link}")
    feedback_response = None
    rsvp_id = request.query_params.get("rsvp", "")
    if re.fullmatch(r"[0-9]{1,18}", rsvp_id):
        with db() as con:
            row = con.execute(
                "SELECT response FROM feedback WHERE id=? AND card_id=?",
                (rsvp_id, card_id),
            ).fetchone()
        if row:
            feedback_response = row[0]
    return templates.TemplateResponse(
        request=request,
        name="card.html",
        context={
            "c": c,
            "card_id": card_id,
            "link": link,
            "share": share,
            "feedback_sent": feedback_response is not None or request.query_params.get("feedback") == "sent",
            "feedback_response": feedback_response,
            "feedback_error": None,
            "guest_name": "",
            "selected_response": "",
            "feedback_message": "",
        },
    )


@router.post("/card/{card_id}/feedback")
async def submit_feedback(request: Request, card_id: str):
    c = load(card_id)
    form = await request.form()
    guest_name = str(form.get("guest_name", "")).strip()[:100]
    response = str(form.get("response", "")).strip()
    message = str(form.get("message", "")).strip()[:500]
    if not guest_name or response not in {"attending", "declined"}:
        link = card_url(request, card_id)
        share = "https://wa.me/?text=" + quote(f"{c['title']} - {link}")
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
                "feedback_error": "Enter your name and choose whether you can attend.",
                "guest_name": guest_name,
                "selected_response": response,
                "feedback_message": message,
            },
            status_code=400,
        )
    with db() as con:
        cursor = con.execute(
            "INSERT INTO feedback (card_id, guest_name, response, message) VALUES (?, ?, ?, ?)",
            (card_id, guest_name, response, message),
        )
        feedback_id = cursor.lastrowid
    return RedirectResponse(
        f"{request.url_for('view', card_id=card_id)}?rsvp={feedback_id}#feedback",
        status_code=303,
    )


@router.get("/qr-preview.png", name="qr_preview")
async def qr_preview():
    return FileResponse(QR_PREVIEW_IMAGE, media_type="image/png")


@router.get("/card/{card_id}/qr.png")
async def qr(request: Request, card_id: str):
    load(card_id)
    return Response(
        content=qr_png(card_url(request, card_id)).getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="card-{card_id}-qr.png"'},
    )


@router.get("/manage/{card_id}/{key}")
async def manage(request: Request, card_id: str, key: str):
    return manage_page(request, card_id, key, load_owned(card_id, key))


@router.post("/manage/{card_id}/{key}/send")
async def send(request: Request, card_id: str, key: str):
    c = load_owned(card_id, key)
    form = dict(await request.form())
    channel = form.get("channel") if form.get("channel") in CHANNELS else "sms"
    form["channel"] = channel
    recips, bad = parse_recipients(form.get("recipients", ""))
    text = form.get("text", "").strip()
    err = None
    if not recips:
        err = "Add at least one valid phone number (255712345678 or 0712345678)."
    elif channel != "whatsapp" and not text:
        err = "Write the message to send."
    elif channel == "sms" and not NS_SENDER:
        err = "NEXTSMS_SENDER (your approved Sender ID) is not set on the server."
    if err:
        return manage_page(request, card_id, key, c, error=err, form=form, code=400)
    try:
        out = await run_in_threadpool(
            send_card, request, card_id, c, card_url(request, card_id),
            channel, recips, text, form, bool(form.get("test")),
        )
    except SendError as e:
        return manage_page(request, card_id, key, c, error=str(e), form=form, code=502)
    result = dict(rows=out, bad=bad, test=bool(form.get("test")),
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
