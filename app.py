
from flask import (
    Flask, request, redirect, render_template,
    Response, url_for, session
)

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect, CSRFError

from database import (
    create_table,
    urls_collection,
    click_history_collection
)

from qr_generator import generate_qr_code

from datetime import datetime, timedelta, timezone
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError
from flask_limiter.errors import RateLimitExceeded

from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)

from urllib.parse import urlsplit, urlunsplit
from werkzeug.security import check_password_hash
from functools import wraps

import string
import secrets
import csv
import io
import re
import ipaddress
import os


app = Flask(__name__)


# ==========================================
# SECURITY SETTINGS
# ==========================================

SECRET_KEY = os.environ.get("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable is not set")

app.secret_key = SECRET_KEY

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024
)


# ==========================================
# RATE LIMITER AND CSRF
# ==========================================

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[]
)

csrf = CSRFProtect(app)

@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    # response.headers["Content-Security-Policy"] = "default-src 'self';"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# ==========================================
# FAVICON
# ==========================================

@app.route("/favicon.ico")
def favicon():
    return "", 204


# ==========================================
# ADMIN SETTINGS
# ==========================================

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "")
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", "")


# ==========================================
# MONGODB CONNECTION
# ==========================================

create_table()


# ==========================================
# ADMIN LOGIN PROTECTION
# ==========================================

def login_required(view_function):

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        if not session.get("admin_logged_in"):
            return redirect(url_for("login"))

        return view_function(*args, **kwargs)

    return wrapped_view


# ==========================================
# SECURITY HEADERS
# ==========================================

@app.after_request
def add_security_headers(response):

    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, max-age=0"
    )

    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
   # response.headers["Content-Security-Policy"] = "default-src 'self';"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    return response


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():

    if session.get("admin_logged_in"):
        return redirect(url_for("dashboard"))

    error = None

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not ADMIN_USERNAME or not ADMIN_PASSWORD_HASH:

            error = (
                "Admin login is not configured. "
                "Set ADMIN_USERNAME and ADMIN_PASSWORD_HASH."
            )

        elif (
            secrets.compare_digest(username, ADMIN_USERNAME)
            and check_password_hash(ADMIN_PASSWORD_HASH, password)
        ):

            session.clear()

            session["admin_logged_in"] = True
            session["admin_username"] = username
            session.permanent = True

            return redirect(url_for("dashboard"))

        else:

            error = "Invalid username or password!"

    return render_template("login.html", error=error)


# ==========================================
# ADMIN LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# URL VALIDATION
# ==========================================

def validate_url(original_url):

    original_url = original_url.strip()

    if not original_url:
        raise ValueError("Please enter a URL!")

    if len(original_url) > 2048:
        raise ValueError(
            "URL is too long! Maximum 2048 characters allowed."
        )

    if any(ord(char) < 32 or char.isspace() for char in original_url):
        raise ValueError("URL contains invalid characters.")

    if "\\" in original_url:
        raise ValueError("Invalid URL format.")

    # Check URL scheme

    if re.match(
        r"^[a-zA-Z][a-zA-Z0-9+.-]*://",
        original_url
    ):
        pass

    elif re.match(
        r"^[a-zA-Z][a-zA-Z0-9+.-]*:",
        original_url
    ):

        if not re.match(
            r"^[^/:?#]+:\d+(?:/|$)",
            original_url
        ):
            raise ValueError("Only HTTP and HTTPS URLs are allowed.")

        original_url = "https://" + original_url

    else:

        original_url = "https://" + original_url

    # Parse URL

    try:
        parsed = urlsplit(original_url)

        hostname = parsed.hostname

        if not hostname:
            raise ValueError("Invalid website address.")

        # Allow only HTTP and HTTPS

        if parsed.scheme.lower() not in ("http", "https"):
            raise ValueError("Only HTTP and HTTPS URLs are allowed.")

        # Block login credentials

        if parsed.username is not None or parsed.password is not None:
            raise ValueError(
                "URLs containing login credentials are not allowed."
            )

        # Block localhost

        if hostname.rstrip(".").lower() == "localhost":
            raise ValueError("Localhost URLs are not allowed.")

        # Validate port

        port = parsed.port

        if port is not None and not (1 <= port <= 65535):
            raise ValueError("Invalid port number.")

        # Check IP address

        try:
            ip = ipaddress.ip_address(hostname)

        except ValueError:
            ip = None

        if ip is not None:

            if not ip.is_global:
                raise ValueError(
                    "Private or reserved IP addresses are not allowed."
                )

        else:

            # Validate domain name

            try:

                ascii_hostname = hostname.encode("idna").decode("ascii")

                labels = ascii_hostname.rstrip(".").split(".")

                if not labels or any(
                    not label
                    or len(label) > 63
                    or not re.fullmatch(
                        r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?",
                        label
                    )
                    for label in labels
                ):
                    raise ValueError("Invalid website domain.")

            except UnicodeError:
                raise ValueError("Invalid website domain.")

        # Return normalized URL

        original_url = urlunsplit((
            parsed.scheme.lower(),
            parsed.netloc,
            parsed.path,
            parsed.query,
            parsed.fragment
        ))

        return original_url

    except ValueError as e:
        raise ValueError(str(e))


# ==========================================
# CHECK URL EXPIRATION
# ==========================================

def is_url_expired(url):

    expiry_date = url.get("expiry_date")

    if not expiry_date:
        return False

    if expiry_date.tzinfo is None:

        expiry_date = expiry_date.replace(
            tzinfo=timezone.utc
        )

    return datetime.now(timezone.utc) >= expiry_date


# ==========================================
# GENERATE SECURE SHORT CODE
# ==========================================

def generate_short_code(length=6):

    characters = string.ascii_letters + string.digits

    return ''.join(
        secrets.choice(characters)
        for _ in range(length)
    )


# ==========================================
# GENERATE NEXT ID
# ==========================================

def next_id(collection):

    last_record = collection.find_one(
        {},
        sort=[("id", DESCENDING)]
    )

    return 1 if last_record is None else last_record["id"] + 1


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# SHORTEN URL
# ==========================================

@app.route("/shorten", methods=["POST"])
def shorten():

    try:

        original_url = validate_url(
            request.form.get("original_url", "")
        )

    except ValueError as e:

        return str(e), 400

    expiry_days = request.form.get(
        "expiry_days", "0"
    )

    if expiry_days not in ("0", "1", "7", "30"):

        return "Invalid expiration selection!", 400

    now = datetime.now(timezone.utc)

    if expiry_days == "0":

        expiry_date = None
        expiry_text = "Never Expires"

    else:

        expiry_date = now + timedelta(
            days=int(expiry_days)
        )

        expiry_text = expiry_date.strftime(
            "%d-%m-%Y %I:%M %p UTC"
        )

    inserted = False

    for attempt in range(10):

        short_code = generate_short_code()

        try:

            print("SAVING TO MONGODB:", short_code)

            urls_collection.insert_one({

                "id": next_id(urls_collection),

                "short_code": short_code,

                "original_url": original_url,

                "clicks": 0,

                "created_at": now,

                "expiry_date": expiry_date

            })

            inserted = True
            break

        except DuplicateKeyError:

            continue

    if not inserted:

        return (
            "Unable to generate a unique short code. Please try again.",
            503
        )

    short_url = request.host_url + short_code

    qr_path = generate_qr_code(
        short_url,
        short_code
    )

    return render_template(
        "result.html",
        short_url=short_url,
        original_url=original_url,
        qr_path=qr_path,
        expiry_text=expiry_text
    )


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    total_urls = urls_collection.count_documents({})

    result = urls_collection.aggregate([
        {
            "$group": {
                "_id": None,
                "total": {"$sum": "$clicks"}
            }
        }
    ])

    total_clicks = next(
        result, {}
    ).get("total", 0)

    urls = list(
        urls_collection.find().sort(
            "id", DESCENDING
        )
    )

    expired_urls = 0

    for url in urls:

        url["is_expired"] = is_url_expired(url)

        if url["is_expired"]:

            expired_urls += 1
            url["expiry_status"] = "Expired"

        elif not url.get("expiry_date"):

            url["expiry_status"] = "Never Expires"

        else:

            url["expiry_status"] = "Active"

    daily_clicks = list(
        click_history_collection.aggregate([
            {
                "$group": {
                    "_id": {
                        "$substr": ["$clicked_at", 0, 10]
                    },
                    "total": {"$sum": 1}
                }
            },
            {
                "$sort": {
                    "_id": 1
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "click_date": "$_id",
                    "total": 1
                }
            }
        ])
    )

    return render_template(
        "dashboard.html",
        total_urls=total_urls,
        total_clicks=total_clicks,
        expired_urls=expired_urls,
        urls=urls,
        daily_clicks=daily_clicks
    )


# ==========================================
# INDIVIDUAL URL ANALYTICS
# ==========================================

@app.route("/analytics/<string:short_code>")
@login_required
def analytics(short_code):

    short_code = short_code.strip()

    if not re.fullmatch(r"[A-Za-z0-9]{6}", short_code):

        return "Invalid short code!", 400

    url = urls_collection.find_one({
        "short_code": short_code
    })

    if url is None:

        return (
            "Short URL not found! Please check the Short Code.",
            404
        )

    url["is_expired"] = is_url_expired(url)

    actual_code = url["short_code"]

    daily_clicks = list(
        click_history_collection.aggregate([
            {
                "$match": {
                    "short_code": actual_code
                }
            },
            {
                "$group": {
                    "_id": {
                        "$substr": ["$clicked_at", 0, 10]
                    },
                    "total": {"$sum": 1}
                }
            },
            {
                "$sort": {
                    "_id": 1
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "click_date": "$_id",
                    "total": 1
                }
            }
        ])
    )

    history = list(
        click_history_collection.find({
            "short_code": actual_code
        }).sort(
            "id", DESCENDING
        )
    )

    short_url = request.host_url + actual_code

    generate_qr_code(
        short_url,
        actual_code
    )

    qr_path = url_for(
        "static",
        filename=f"qrcodes/{actual_code}.png"
    )

    return render_template(
        "analytics.html",
        url=url,
        daily_clicks=daily_clicks,
        history=history,
        qr_path=qr_path
    )


# ==========================================
# CLICK HISTORY PAGE
# ==========================================

@app.route("/history")
@login_required
def click_history():

    history = list(
        click_history_collection.find().sort(
            "id", DESCENDING
        )
    )

    total_history = click_history_collection.count_documents({})

    return render_template(
        "history.html",
        history=history,
        total_history=total_history
    )


# ==========================================
# EXPORT CLICK HISTORY TO CSV
# ==========================================

@app.route("/export-history")
@login_required
def export_history():

    history = list(
        click_history_collection.find().sort(
            "id", DESCENDING
        )
    )

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "Click ID",
        "Short Code",
        "Click Date",
        "Click Time"
    ])

    for record in history:

        clicked_at = record.get(
            "clicked_at", ""
        )

        date_part, _, time_part = clicked_at.partition(" ")

        writer.writerow([
            record.get("id", ""),
            record.get("short_code", ""),
            date_part,
            time_part
        ])

    return Response(
        "\ufeff" + output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=click_history.csv"
        }
    )


# ==========================================
# EXPORT CLICK HISTORY TO EXCEL
# ==========================================

@app.route("/export-excel")
@login_required
def export_excel():

    history = list(
        click_history_collection.find().sort(
            "id", DESCENDING
        )
    )

    workbook = Workbook()

    sheet = workbook.active
    sheet.title = "Click History"

    sheet.append([
        "Click ID",
        "Short Code",
        "Click Date",
        "Click Time"
    ])

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="1F4E78"
    )

    for cell in sheet[1]:

        cell.fill = header_fill

        cell.font = Font(
            bold=True,
            color="FFFFFF",
            size=12
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    for record in history:

        clicked_at = record.get(
            "clicked_at", ""
        )

        date_part, _, time_part = clicked_at.partition(" ")

        sheet.append([
            record.get("id", ""),
            record.get("short_code", ""),
            date_part,
            time_part
        ])

    # Column Width

    for column, width in {
        "A": 15,
        "B": 20,
        "C": 20,
        "D": 20
    }.items():

        sheet.column_dimensions[column].width = width

    sheet.row_dimensions[1].height = 25

    thin_border = Border(
        bottom=Side(
            style="thin",
            color="D9E2F3"
        )
    )

    for row in sheet.iter_rows():

        for cell in row:

            cell.border = thin_border

            cell.alignment = Alignment(
                horizontal="center",
                vertical="center"
            )

    sheet.freeze_panes = "A2"

    sheet.auto_filter.ref = sheet.dimensions

    output = io.BytesIO()

    workbook.save(output)

    output.seek(0)

    return Response(
        output.getvalue(),
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition":
            "attachment; filename=click_history.xlsx"
        }
    )


# ==========================================
# DELETE SHORT URL
# ==========================================

@app.route("/delete/<int:url_id>", methods=["POST"])
@login_required
def delete_url(url_id):

    print("DELETE REQUEST RECEIVED:", url_id)

    url = urls_collection.find_one({
        "id": url_id
    })

    if url:

        click_history_collection.delete_many({
            "short_code": url["short_code"]
        })

        result = urls_collection.delete_one({
            "id": url_id
        })

        print("DELETED COUNT:", result.deleted_count)

    else:

        print("URL NOT FOUND:", url_id)

    return redirect(url_for("dashboard"))


# ==========================================
# REDIRECT TO ORIGINAL URL
# ==========================================

@app.route("/<string:short_code>")
def redirect_url(short_code):

    if not re.fullmatch(r"[A-Za-z0-9]{6}", short_code):

        return "Invalid short URL!", 400

    url = urls_collection.find_one({
        "short_code": short_code
    })

    if url is None:

        return "Short URL not found!", 404

    # Check Expiration

    if is_url_expired(url):

        return """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Link Has Expired</title>

            <meta name="viewport"
                  content="width=device-width, initial-scale=1">

            <style>
                body {
                    font-family: Arial, sans-serif;
                    background: #f4f6f9;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    min-height: 100vh;
                    margin: 0;
                }

                .box {
                    background: white;
                    padding: 40px;
                    border-radius: 14px;
                    text-align: center;
                    box-shadow: 0 5px 25px rgba(0,0,0,.1);
                    max-width: 420px;
                }

                h1 {
                    color: #dc3545;
                }

                p {
                    color: #555;
                }
            </style>
        </head>

        <body>
            <div class="box">

                <h1>Link Has Expired!</h1>

                <p>
                    This shortened URL is no longer active.
                </p>

                <p>
                    Please contact the person who shared this link.
                </p>

            </div>
        </body>
        </html>
        """, 410

    # Increase Click Count

    urls_collection.update_one(
        {
            "short_code": short_code
        },
        {
            "$inc": {
                "clicks": 1
            }
        }
    )

    # Save Click History

    click_history_collection.insert_one({

        "id": next_id(click_history_collection),

        "short_code": short_code,

        "clicked_at": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    })

    # Redirect User

    return redirect(
        url["original_url"],
        code=302
    )


# ==========================================
# ERROR HANDLERS
# ==========================================

@app.errorhandler(CSRFError)
def handle_csrf_error(error):

    return "Security Error: Invalid or missing CSRF token.", 400


@app.errorhandler(RateLimitExceeded)
def handle_rate_limit_error(error):

    return "Too many login attempts. Please try again later.", 429


@app.errorhandler(404)
def page_not_found(error):

    return "Page not found!", 404


@app.errorhandler(413)
def request_too_large(error):

    return "Request is too large!", 413


@app.errorhandler(500)
def internal_server_error(error):

    return "Internal server error. Please try again later.", 500


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
