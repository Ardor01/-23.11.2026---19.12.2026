"""Октагон — бронирование общих ресурсов. Educational server-side information system.

Runtime: Python 3.10+ and SQLite. The core server uses only the standard library.
Optional export packages are listed in requirements.txt.
"""
from __future__ import annotations
import csv
import io
import json
import logging
import os
import re
import secrets
import shutil
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from html import escape
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from database import BASE_DIR, BACKUP_DIR, DB_PATH, audit, connection, connect, create_backup, init_db, notify
from domain import ValidationError, validate_booking
from security import hash_password, verify_password

APP_HOST = os.environ.get("WORKPLACE_HOST", "127.0.0.1")
APP_PORT = int(os.environ.get("WORKPLACE_PORT", "8080"))
SESSIONS: dict[str, dict] = {}
SESSION_LOCK = threading.Lock()
LOGGER = logging.getLogger("workplace")
(BASE_DIR / "logs").mkdir(exist_ok=True)
logging.basicConfig(filename=BASE_DIR / "logs" / "app.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")

CSS = r"""
:root{--ink:#17243a;--muted:#6d7b90;--line:#e4eaf2;--bg:#f4f7fb;--card:#fff;--blue:#2457d6;--blue2:#eaf0ff;--green:#14845c;--red:#c43d4d;--amber:#a96b12;--shadow:0 12px 34px rgba(20,40,80,.07)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 Inter,Segoe UI,Arial,sans-serif}.shell{min-height:100vh}.topbar{height:68px;background:#fff;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 max(24px,calc((100vw - 1200px)/2));position:sticky;top:0;z-index:5}.brand{font-weight:800;font-size:17px;letter-spacing:-.3px}.brand span{color:var(--blue)}.topright{display:flex;align-items:center;gap:14px;color:var(--muted)}.layout{max-width:1200px;margin:26px auto;padding:0 20px;display:grid;grid-template-columns:220px minmax(0,1fr);gap:24px}.sidebar{background:#fff;border:1px solid var(--line);border-radius:16px;padding:14px;height:max-content;box-shadow:var(--shadow);position:sticky;top:86px}.navlabel{font-size:10px;font-weight:800;color:#9aa6b8;text-transform:uppercase;letter-spacing:1px;padding:13px 10px 6px}.nav a{display:flex;align-items:center;gap:10px;text-decoration:none;color:#506078;padding:10px;border-radius:10px;margin:2px 0}.nav a:hover,.nav a.active{background:var(--blue2);color:var(--blue);font-weight:700}.content{min-width:0}.pagehead{display:flex;justify-content:space-between;align-items:flex-start;gap:18px;margin:2px 0 20px}.pagehead h1{font-size:27px;line-height:1.2;margin:0 0 6px;letter-spacing:-.7px}.sub{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;box-shadow:var(--shadow);margin-bottom:18px}.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:18px}.stat{background:#fff;border:1px solid var(--line);border-radius:15px;padding:18px;box-shadow:var(--shadow)}.stat .n{font-size:28px;font-weight:800;line-height:1.2}.stat .k{color:var(--muted);margin-top:5px}.stat .hint{font-size:12px;color:#95a1b2;margin-top:8px}.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;border:1px solid transparent;border-radius:10px;padding:10px 14px;background:var(--blue);color:#fff;text-decoration:none;font-weight:700;cursor:pointer;font:inherit;font-weight:700}.btn:hover{filter:brightness(.96);text-decoration:none}.btn.secondary{background:#fff;border-color:var(--line);color:#34445c}.btn.soft{background:var(--blue2);color:var(--blue)}.btn.danger{background:#fff0f1;color:var(--red);border-color:#f6d4d8}.btn.small{padding:7px 10px;font-size:12px}.btnrow{display:flex;gap:8px;flex-wrap:wrap}.muted{color:var(--muted)}.tablewrap{overflow:auto;border:1px solid var(--line);border-radius:12px}table{width:100%;border-collapse:collapse;background:#fff;min-width:640px}th,td{text-align:left;padding:12px 13px;border-bottom:1px solid var(--line);vertical-align:middle}th{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:#8491a4;background:#f8faff}tr:last-child td{border-bottom:0}tbody tr:hover{background:#fbfcff}.badge{display:inline-block;padding:4px 8px;border-radius:20px;font-size:11px;font-weight:700;background:#edf2fa;color:#506078}.badge.green{background:#e5f6ef;color:#11764f}.badge.red{background:#fff0f1;color:#b72f40}.badge.amber{background:#fff6e8;color:#92600f}.formgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.field{display:flex;flex-direction:column;gap:6px}.field.full{grid-column:1/-1}label{font-weight:700;color:#35445a;font-size:13px}input,select,textarea{width:100%;border:1px solid #dce3ed;background:#fff;border-radius:9px;padding:11px 12px;color:var(--ink);font:inherit;outline:none}input:focus,select:focus,textarea:focus{border-color:#7190ee;box-shadow:0 0 0 3px #2457d619}textarea{min-height:90px;resize:vertical}.filters{display:flex;gap:9px;align-items:end;flex-wrap:wrap}.filters .field{min-width:150px;flex:1}.filters .field.search{min-width:210px}.alert{border-radius:10px;padding:12px 14px;margin:0 0 16px}.alert.ok{background:#e8f7ef;color:#176b4a}.alert.err{background:#fff0f1;color:#a52c3b}.alert.info{background:#edf3ff;color:#2c4fa8}.twocol{display:grid;grid-template-columns:1.25fr .75fr;gap:16px}.list{display:grid;gap:9px}.listitem{display:flex;justify-content:space-between;gap:14px;padding:12px;border:1px solid var(--line);border-radius:11px;text-decoration:none;color:var(--ink)}.listitem:hover{background:#fbfcff;text-decoration:none}.listitem strong{display:block}.empty{padding:28px;text-align:center;color:#8b98ab}.week{display:grid;grid-template-columns:repeat(7,minmax(100px,1fr));gap:8px;overflow:auto}.day{background:#fff;border:1px solid var(--line);border-radius:12px;min-height:175px;padding:10px}.dayhead{font-weight:800;margin-bottom:10px}.dayhead small{display:block;color:var(--muted);font-weight:500}.event{background:#edf2ff;border-left:3px solid #5477e7;padding:7px;margin:6px 0;border-radius:6px;font-size:11px}.event.cancel{background:#f4f5f7;border-left-color:#aab3c1;color:#7a8494}.event b{display:block}.pillrow{display:flex;gap:8px;flex-wrap:wrap}.pill{padding:8px 11px;background:#f4f7fc;border:1px solid var(--line);border-radius:9px;text-decoration:none;color:#506078}.auth{max-width:450px;margin:7vh auto;padding:0 16px}.authbox{background:#fff;border:1px solid var(--line);border-radius:18px;padding:28px;box-shadow:var(--shadow)}.authbox h1{margin-top:0}.authbox .field{margin:13px 0}.footer{text-align:center;color:#9aa5b5;font-size:11px;margin:26px 0}.inlineform{display:inline}.smalltext{font-size:12px}.right{text-align:right}.notice{border-left:3px solid var(--blue);padding:10px 14px;background:#f6f8ff;border-radius:7px;margin:10px 0}.actions{display:flex;gap:6px;flex-wrap:wrap}
@media(max-width:900px){.layout{grid-template-columns:1fr}.sidebar{position:static}.nav{display:flex;overflow:auto;gap:4px}.navlabel{display:none}.nav a{white-space:nowrap}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.twocol{grid-template-columns:1fr}}
@media(max-width:560px){.topbar{padding:0 14px}.topright .who{display:none}.layout{padding:0 12px;margin:16px auto}.cards{grid-template-columns:1fr 1fr}.formgrid{grid-template-columns:1fr}.field.full{grid-column:auto}.pagehead{flex-direction:column}.pagehead h1{font-size:23px}.card{padding:14px}.stat{padding:14px}.stat .n{font-size:23px}}
"""


def esc(value) -> str:
    return escape("" if value is None else str(value), quote=True)


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_role(user) -> str:
    return user["role_name"] if user else ""


def is_admin(user) -> bool:
    return bool(user and get_role(user) == "Администратор")


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query_one(sql, args=()):
    with db() as conn:
        return conn.execute(sql, args).fetchone()


def query_all(sql, args=()):
    with db() as conn:
        return conn.execute(sql, args).fetchall()


def record_audit(handler, user, action, entity, entity_id=None, details=""):
    try:
        audit(user["id"] if user else None, action, entity, entity_id, details, handler.client_ip())
    except Exception:
        LOGGER.exception("Failed to write audit log")


def add_notification(user_id, title, message):
    notify(int(user_id), title, message)


def get_user_by_id(user_id):
    return query_one("""SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=?""", (user_id,))


def get_active_resources():
    return query_all("SELECT * FROM resources WHERE is_active=1 ORDER BY name")


def make_url(path, **params):
    filtered = {k: v for k, v in params.items() if v not in (None, "")}
    return path + ("?" + urlencode(filtered) if filtered else "")


def nav_link(path, label, active, icon="•"):
    cls = "active" if active == path else ""
    return f'<a class="{cls}" href="{path}"><span>{icon}</span>{label}</a>'


def page(title, content, user=None, active="/", message="", kind="info"):
    if not user:
        return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{CSS}</style></head><body>{content}<div class="footer">Октагон — бронирование общих ресурсов · Учебная информационная система</div></body></html>'''
    unread = query_one("SELECT COUNT(*) c FROM notifications WHERE user_id=? AND is_read=0", (user["id"],))["c"]
    nav = '<div class="navlabel">Рабочее пространство</div>'
    nav += nav_link("/", "Обзор", active, "⌂")
    nav += nav_link("/calendar", "Календарь", active, "▦")
    nav += nav_link("/bookings", "Бронирования", active, "◷")
    nav += nav_link("/resources", "Ресурсы", active, "▤")
    nav += '<div class="navlabel">Личный раздел</div>'
    nav += nav_link("/notifications", f"Уведомления <span class='badge'>{unread}</span>", active, "♧")
    nav += nav_link("/profile", "Мой профиль", active, "◉")
    if is_admin(user):
        nav += '<div class="navlabel">Администрирование</div>'
        nav += nav_link("/admin/users", "Пользователи", active, "♙")
        nav += nav_link("/admin/logs", "Журнал действий", active, "≡")
        nav += nav_link("/reports", "Отчёты и экспорт", active, "▧")
        nav += nav_link("/admin/backup", "Резервное копирование", active, "⤓")
    alert = f'<div class="alert {esc(kind)}">{esc(message)}</div>' if message else ""
    role = esc(user["role_name"])
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} · Октагон</title><style>{CSS}</style></head><body><div class="shell"><header class="topbar"><div class="brand">◈ <span>Октагон</span></div><div class="topright"><a href="/notifications" class="pill">Уведомления {unread}</a><span class="who">{esc(user['full_name'])} · {role}</span><form class="inlineform" method="post" action="/logout"><input type="hidden" name="csrf" value="{esc(SESSIONS.get(getattr(_request_local, 'sid', ''), {}).get('csrf',''))}"><button class="btn secondary small">Выйти</button></form></div></header><div class="layout"><aside class="sidebar"><nav class="nav">{nav}</nav></aside><main class="content">{alert}{content}<div class="footer">Октагон — бронирование общих ресурсов · База данных SQLite · Журналирование действий</div></main></div></div></body></html>'''


_request_local = threading.local()


class WorkplaceHandler(BaseHTTPRequestHandler):
    server_version = "WorkplaceHTTP/1.0"

    def log_message(self, fmt, *args):
        LOGGER.info("%s - %s", self.client_address[0], fmt % args)

    def client_ip(self):
        return self.client_address[0] if self.client_address else ""

    def ensure_session(self):
        raw_cookie = self.headers.get("Cookie", "")
        sid = None
        try:
            jar = cookies.SimpleCookie()
            jar.load(raw_cookie)
            if "workplace_session" in jar:
                sid = jar["workplace_session"].value
        except Exception:
            sid = None
        with SESSION_LOCK:
            if not sid or sid not in SESSIONS:
                sid = secrets.token_urlsafe(32)
                SESSIONS[sid] = {"user_id": None, "csrf": secrets.token_urlsafe(24), "created": time.time()}
            data = SESSIONS[sid]
        self.sid = sid
        _request_local.sid = sid
        return data

    def current_user(self):
        data = self.ensure_session()
        uid = data.get("user_id")
        if not uid:
            return None
        user = get_user_by_id(uid)
        if not user or not user["is_active"]:
            # Revoked accounts must not keep using an already-issued session.
            with SESSION_LOCK:
                SESSIONS[self.sid]["user_id"] = None
                SESSIONS[self.sid]["csrf"] = secrets.token_urlsafe(24)
            return None
        return user

    def form_data(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1_000_000:
            raise ValueError("Слишком большой запрос.")
        raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        parsed = parse_qs(raw, keep_blank_values=True)
        return {k: v[-1] for k, v in parsed.items()}

    def send_html(self, body, status=200, set_cookie=True):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        if set_cookie and hasattr(self, "sid"):
            self.send_header("Set-Cookie", f"workplace_session={self.sid}; HttpOnly; SameSite=Lax; Path=/; Max-Age=28800")
        self.end_headers()
        self.wfile.write(payload)

    def redirect(self, location):
        self.send_response(303)
        self.send_header("Location", location)
        if hasattr(self, "sid"):
            self.send_header("Set-Cookie", f"workplace_session={self.sid}; HttpOnly; SameSite=Lax; Path=/; Max-Age=28800")
        self.end_headers()
    def send_file_bytes(self, data: bytes, filename: str, content_type: str):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def require_auth(self, user):
        if user:
            return True
        self.redirect("/login")
        return False

    def require_admin(self, user):
        if is_admin(user):
            return True
        self.send_html(page("Доступ запрещён", '<div class="auth"><div class="authbox"><h1>Доступ запрещён</h1><p>Этот раздел доступен только администратору.</p><a class="btn" href="/">Вернуться на главную</a></div></div>'))
        return False

    def check_csrf(self, form):
        data = self.ensure_session()
        token = form.get("csrf", "")
        if not token or not secrets.compare_digest(token, data.get("csrf", "")):
            self.send_html(page("Ошибка безопасности", '<div class="auth"><div class="authbox"><h1>Запрос отклонён</h1><p>Обновите страницу и повторите действие.</p><a class="btn" href="/">На главную</a></div></div>'), status=403)
            return False
        return True

    def do_GET(self):
        try:
            user = self.current_user()
            parsed = urlparse(self.path)
            path = parsed.path
            q = parse_qs(parsed.query)
            msg = q.get("msg", [""])[0]
            kind = q.get("kind", ["info"])[0]
            if path == "/login":
                if user:
                    return self.redirect("/")
                csrf = SESSIONS[self.sid]["csrf"]
                body = f'''<div class="auth"><div class="authbox"><div class="brand">◈ <span>Октагон</span></div><h1>Вход в систему</h1><p class="sub">Войдите, чтобы просматривать расписание и бронировать общие ресурсы.</p>{f'<div class="alert err">{esc(msg)}</div>' if msg else ''}<form method="post" action="/login"><input type="hidden" name="csrf" value="{esc(csrf)}"><div class="field"><label>Электронная почта</label><input type="email" name="email" required autocomplete="username" placeholder="name@example.ru"></div><div class="field"><label>Пароль</label><input type="password" name="password" required autocomplete="current-password"></div><button class="btn" style="width:100%">Войти</button></form><p class="smalltext muted">Нет учётной записи? <a href="/register">Зарегистрироваться</a></p></div></div>'''
                return self.send_html(page("Вход", body), set_cookie=True)
            if path == "/register":
                if user:
                    return self.redirect("/")
                csrf = SESSIONS[self.sid]["csrf"]
                body = f'''<div class="auth"><div class="authbox"><div class="brand">◈ <span>Октагон</span></div><h1>Регистрация</h1><p class="sub">Новая учётная запись получает роль «Пользователь».</p>{f'<div class="alert err">{esc(msg)}</div>' if msg else ''}<form method="post" action="/register"><input type="hidden" name="csrf" value="{esc(csrf)}"><div class="field"><label>Фамилия и имя</label><input name="full_name" required minlength="2" maxlength="120" autocomplete="name"></div><div class="field"><label>Электронная почта</label><input type="email" name="email" required autocomplete="email"></div><div class="field"><label>Пароль (не менее 10 символов)</label><input type="password" name="password" required minlength="10" autocomplete="new-password"></div><div class="field"><label>Повторите пароль</label><input type="password" name="password2" required minlength="10" autocomplete="new-password"></div><button class="btn" style="width:100%">Создать учётную запись</button></form><p class="smalltext muted">Уже зарегистрированы? <a href="/login">Войти</a></p></div></div>'''
                return self.send_html(page("Регистрация", body), set_cookie=True)
            if path == "/export":
                if not self.require_auth(user): return
                return self.export_data(user, q)
            if not self.require_auth(user): return
            if path == "/":
                return self.dashboard(user, msg, kind)
            if path == "/calendar":
                return self.calendar(user, q, msg, kind)
            if path == "/bookings":
                return self.bookings_page(user, q, msg, kind)
            if path in ("/booking/new", "/booking/edit"):
                return self.booking_form(user, path, q, msg)
            if path == "/resources":
                return self.resources_page(user, q, msg, kind)
            if path == "/notifications":
                return self.notifications_page(user, msg, kind)
            if path == "/profile":
                return self.profile_page(user, msg, kind)
            if path == "/admin/users":
                if not self.require_admin(user): return
                return self.users_page(user, q, msg, kind)
            if path == "/admin/logs":
                if not self.require_admin(user): return
                return self.logs_page(user, q, msg, kind)
            if path == "/reports":
                if not self.require_admin(user): return
                return self.reports_page(user, msg, kind)
            if path == "/admin/backup":
                if not self.require_admin(user): return
                return self.backup_page(user, msg, kind)
            return self.send_html(page("Не найдено", '<div class="auth"><div class="authbox"><h1>Страница не найдена</h1><a class="btn" href="/">На главную</a></div></div>', user), 404)
        except Exception as exc:
            LOGGER.exception("GET %s failed", self.path)
            self.send_html(page("Ошибка", '<div class="auth"><div class="authbox"><h1>Не удалось обработать запрос</h1><p>Подробности записаны в системный журнал.</p><a class="btn" href="/">На главную</a></div></div>'), 500)

    def do_POST(self):
        try:
            user = self.current_user()
            path = urlparse(self.path).path
            form = self.form_data()
            if not self.check_csrf(form): return
            if path == "/login":
                email = (form.get("email") or "").strip().lower()
                password = form.get("password") or ""
                row = query_one("SELECT u.*,r.name role_name FROM users u JOIN roles r ON r.id=u.role_id WHERE lower(email)=lower(?)", (email,))
                if not row or not row["is_active"] or not verify_password(password, row["password_hash"]):
                    record_audit(self, row, "Неуспешный вход", "users", row["id"] if row else None, f"email={email}")
                    return self.redirect("/login?" + urlencode({"msg": "Неверная электронная почта или пароль."}))
                # Rotate the pre-authentication session after a successful login.
                with SESSION_LOCK:
                    SESSIONS.pop(self.sid, None)
                    self.sid = secrets.token_urlsafe(32)
                    SESSIONS[self.sid] = {
                        "user_id": row["id"],
                        "csrf": secrets.token_urlsafe(24),
                        "created": time.time(),
                    }
                    _request_local.sid = self.sid
                with db() as conn:
                    conn.execute("UPDATE users SET last_login=? WHERE id=?", (now_str(), row["id"]))
                record_audit(self, row, "Вход в систему", "users", row["id"])
                return self.redirect("/")
            if path == "/register":
                if user: return self.redirect("/")
                full_name = (form.get("full_name") or "").strip()
                email = (form.get("email") or "").strip().lower()
                password = form.get("password") or ""
                password2 = form.get("password2") or ""
                if len(full_name) < 2 or len(full_name) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    return self.redirect("/register?" + urlencode({"msg": "Проверьте Ф.И.О. и адрес электронной почты."}))
                if password != password2:
                    return self.redirect("/register?" + urlencode({"msg": "Пароли не совпадают."}))
                try:
                    pwd_hash = hash_password(password)
                except ValueError as exc:
                    return self.redirect("/register?" + urlencode({"msg": str(exc)}))
                with db() as conn:
                    role_id = conn.execute("SELECT id FROM roles WHERE name='Пользователь'").fetchone()[0]
                    cur = conn.execute("INSERT INTO users(full_name,email,password_hash,role_id) VALUES(?,?,?,?)", (full_name,email,pwd_hash,role_id))
                    uid = cur.lastrowid
                row = get_user_by_id(uid)
                with SESSION_LOCK:
                    SESSIONS[self.sid]["user_id"] = uid
                    SESSIONS[self.sid]["csrf"] = secrets.token_urlsafe(24)
                record_audit(self, row, "Регистрация", "users", uid)
                add_notification(uid, "Добро пожаловать", "Учётная запись создана. Теперь можно просматривать расписание и создавать бронирования.")
                return self.redirect("/?msg=" + urlencode({"msg": "Регистрация завершена."})[4:])
            if path == "/logout":
                record_audit(self, user, "Выход из системы", "users", user["id"] if user else None)
                with SESSION_LOCK:
                    SESSIONS[self.sid]["user_id"] = None
                    SESSIONS[self.sid]["csrf"] = secrets.token_urlsafe(24)
                return self.redirect("/login")
            if not user:
                return self.redirect("/login")
            if path == "/booking/save": return self.save_booking(user, form)
            if path == "/booking/cancel": return self.cancel_booking(user, form)
            if path == "/resources/save": return self.save_resource(user, form)
            if path == "/resources/delete": return self.delete_resource(user, form)
            if path == "/admin/users/role":
                if not self.require_admin(user): return
                return self.change_user_role(user, form)
            if path == "/admin/users/save":
                if not self.require_admin(user): return
                return self.save_user(user, form)
            if path == "/admin/users/active":
                if not self.require_admin(user): return
                return self.toggle_user(user, form)
            if path == "/notifications/read": return self.mark_notifications_read(user, form)
            if path == "/profile/password": return self.change_password(user, form)
            if path == "/admin/backup/create":
                if not self.require_admin(user): return
                backup = create_backup()
                record_audit(self, user, "Создание резервной копии", "database", None, backup.name)
                return self.redirect("/admin/backup?" + urlencode({"msg": f"Создана копия {backup.name}", "kind": "ok"}))
            if path == "/admin/backup/restore":
                if not self.require_admin(user): return
                return self.restore_backup(user, form)
            return self.redirect("/")
        except sqlite3.IntegrityError as exc:
            LOGGER.warning("Integrity error on %s: %s", self.path, exc)
            message = "Такая запись уже существует или данные нарушают ограничения базы данных."
            if "booking_conflict" in str(exc): message = "Ресурс уже забронирован на выбранный интервал. Выберите другое время."
            target = "/booking/new" if "/booking/" in self.path else "/"
            return self.redirect(target + "?" + urlencode({"msg": message, "kind": "err"}))
        except Exception as exc:
            LOGGER.exception("POST %s failed", self.path)
            self.send_html(page("Ошибка", '<div class="auth"><div class="authbox"><h1>Не удалось сохранить данные</h1><p>Ошибка записана в журнал системы. Проверьте поля и повторите попытку.</p><a class="btn" href="/">На главную</a></div></div>'), 500)

    def dashboard(self, user, msg="", kind="info"):
        uid = user["id"]
        admin = is_admin(user)
        where = "" if admin else "WHERE b.user_id=?"
        args = () if admin else (uid,)
        stats = query_one(f"""SELECT COUNT(*) total,
            SUM(CASE WHEN booking_date=date('now','localtime') AND status='Подтверждено' THEN 1 ELSE 0 END) today,
            SUM(CASE WHEN booking_date>=date('now','localtime') AND status='Подтверждено' THEN 1 ELSE 0 END) upcoming
            FROM bookings b {where}""", args)
        active_resources = query_one("SELECT COUNT(*) c FROM resources WHERE is_active=1")["c"]
        active_users = query_one("SELECT COUNT(*) c FROM users WHERE is_active=1")["c"] if admin else None
        upcoming = query_all(f"""SELECT b.*,r.name resource_name,u.full_name FROM bookings b
            JOIN resources r ON r.id=b.resource_id JOIN users u ON u.id=b.user_id
            WHERE b.booking_date>=date('now','localtime') AND b.status='Подтверждено' {'' if admin else 'AND b.user_id=?'}
            ORDER BY b.booking_date,b.start_time LIMIT 6""", args)
        stats_html = f'''<div class="cards"><div class="stat"><div class="n">{int(stats['total'] or 0)}</div><div class="k">Всего бронирований</div><div class="hint">Видимые записи</div></div><div class="stat"><div class="n">{int(stats['today'] or 0)}</div><div class="k">На сегодня</div><div class="hint">Подтверждённые записи</div></div><div class="stat"><div class="n">{active_resources}</div><div class="k">Активные ресурсы</div><div class="hint">Помещения и оборудование</div></div><div class="stat"><div class="n">{active_users if admin else int(stats['upcoming'] or 0)}</div><div class="k">{'Учётные записи' if admin else 'Предстоящие брони'}</div><div class="hint">{'Пользователи системы' if admin else 'Ваши будущие записи'}</div></div></div>'''
        rows = "".join(f'''<tr><td><b>{esc(r['booking_date'])}</b><br><span class="muted smalltext">{esc(r['start_time'])}–{esc(r['end_time'])}</span></td><td>{esc(r['title'])}<br><span class="muted smalltext">{esc(r['resource_name'])}</span></td><td>{esc(r['full_name'])}</td><td><span class="badge green">Подтверждено</span></td></tr>''' for r in upcoming)
        table = f'''<div class="tablewrap"><table><thead><tr><th>Дата и время</th><th>Встреча / ресурс</th><th>Инициатор</th><th>Статус</th></tr></thead><tbody>{rows if rows else '<tr><td colspan="4"><div class="empty">Предстоящих бронирований пока нет.</div></td></tr>'}</tbody></table></div>'''
        content = f'''<div class="pagehead"><div><h1>Добро пожаловать, {esc(user['full_name'].split()[0])}</h1><div class="sub">Управляйте общими ресурсами и проверяйте расписание в одном месте.</div></div><a class="btn" href="/booking/new">＋ Новое бронирование</a></div>{stats_html}<div class="twocol"><section class="card"><div class="pagehead"><div><h2 style="font-size:18px;margin:0">Ближайшие бронирования</h2><div class="sub smalltext">Подтверждённые записи, начиная с сегодняшнего дня</div></div><a href="/bookings" class="btn secondary small">Все записи</a></div>{table}</section><section class="card"><h2 style="font-size:18px;margin:0 0 14px">Быстрые действия</h2><div class="list"><a class="listitem" href="/calendar"><span><strong>Открыть календарь</strong><span class="muted smalltext">Посмотреть занятость по дням</span></span><b>→</b></a><a class="listitem" href="/resources"><span><strong>Список ресурсов</strong><span class="muted smalltext">Найти переговорную или оборудование</span></span><b>→</b></a><a class="listitem" href="/notifications"><span><strong>Уведомления</strong><span class="muted smalltext">История сообщений о действиях</span></span><b>→</b></a></div><div class="notice smalltext">Рабочее время для бронирования: 09:00–18:00. Система блокирует пересекающиеся интервалы одного ресурса.</div></section></div>'''
        return self.send_html(page("Обзор", content, user, "/", msg, kind))

    def calendar(self, user, q, msg="", kind="info"):
        try: offset = int(q.get("week", ["0"])[0])
        except ValueError: offset = 0
        offset = max(-520, min(520, offset))
        today = date.today()
        monday = today - timedelta(days=today.weekday()) + timedelta(weeks=offset)
        days = [monday + timedelta(days=i) for i in range(7)]
        start = days[0].isoformat(); end = days[-1].isoformat()
        args = [start, end]
        filter_user = ""
        if not is_admin(user):
            filter_user = " AND b.user_id=?"
            args.append(user["id"])
        rows = query_all(f"""SELECT b.*,r.name resource_name,u.full_name FROM bookings b JOIN resources r ON r.id=b.resource_id
            JOIN users u ON u.id=b.user_id WHERE b.booking_date BETWEEN ? AND ? {filter_user}
            ORDER BY b.booking_date,b.start_time""", tuple(args))
        grouped = {d.isoformat(): [] for d in days}
        for r in rows: grouped[r["booking_date"]].append(r)
        day_names = ["Понедельник","Вторник","Среда","Четверг","Пятница","Суббота","Воскресенье"]
        columns = ""
        for i, d in enumerate(days):
            events = "".join(f'''<div class="event {'cancel' if r['status']=='Отменено' else ''}"><b>{esc(r['start_time'])}–{esc(r['end_time'])}</b>{esc(r['title'])}<br><span>{esc(r['resource_name'])}</span></div>''' for r in grouped[d.isoformat()]) or '<div class="muted smalltext">Нет записей</div>'
            columns += f'<div class="day"><div class="dayhead">{day_names[i]}<small>{d.strftime("%d.%m.%Y")}</small></div>{events}</div>'
        previous = make_url("/calendar", week=offset-1); following = make_url("/calendar", week=offset+1)
        content = f'''<div class="pagehead"><div><h1>Календарь бронирований</h1><div class="sub">Неделя с {monday.strftime('%d.%m.%Y')} по {days[-1].strftime('%d.%m.%Y')}</div></div><a class="btn" href="/booking/new">＋ Новое бронирование</a></div><div class="card"><div class="btnrow" style="justify-content:space-between;margin-bottom:14px"><div class="btnrow"><a class="btn secondary" href="{previous}">← Предыдущая</a><a class="btn secondary" href="/calendar">Текущая неделя</a><a class="btn secondary" href="{following}">Следующая →</a></div><span class="muted smalltext">{ 'Показаны все записи' if is_admin(user) else 'Показаны только ваши записи' }</span></div><div class="week">{columns}</div></div>'''
        return self.send_html(page("Календарь", content, user, "/calendar", msg, kind))

    def bookings_page(self, user, q, msg="", kind="info"):
        search = (q.get("q", [""])[0] or "").strip()
        start_date = q.get("from", [""])[0]
        end_date = q.get("to", [""])[0]
        resource_id = q.get("resource", [""])[0]
        status = q.get("status", [""])[0]
        sort = q.get("sort", ["date"])[0]
        order_sql = {"date":"b.booking_date,b.start_time", "resource":"r.name,b.booking_date", "title":"b.title,b.booking_date"}.get(sort, "b.booking_date,b.start_time")
        where = []; args = []
        if not is_admin(user): where.append("b.user_id=?"); args.append(user["id"])
        if search:
            where.append("(b.title LIKE ? OR b.purpose LIKE ? OR r.name LIKE ? OR u.full_name LIKE ?)")
            args.extend([f"%{search}%"]*4)
        if start_date: where.append("b.booking_date>=?"); args.append(start_date)
        if end_date: where.append("b.booking_date<=?"); args.append(end_date)
        if resource_id.isdigit(): where.append("b.resource_id=?"); args.append(int(resource_id))
        if status in ("Подтверждено", "Отменено"): where.append("b.status=?"); args.append(status)
        sql_where = "WHERE " + " AND ".join(where) if where else ""
        rows = query_all(f"""SELECT b.*,r.name resource_name,u.full_name FROM bookings b JOIN resources r ON r.id=b.resource_id JOIN users u ON u.id=b.user_id
            {sql_where} ORDER BY {order_sql} DESC""", tuple(args))
        body_rows = ""
        for r in rows:
            actions = []
            if is_admin(user) or r["user_id"] == user["id"]:
                if r["status"] == "Подтверждено":
                    actions.append(f'<a class="btn secondary small" href="/booking/edit?id={r["id"]}">Изменить</a><form class="inlineform" method="post" action="/booking/cancel"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]["csrf"])}"><input type="hidden" name="id" value="{r["id"]}"><button class="btn danger small" onclick="return confirm(\'Отменить бронирование?\')">Отменить</button></form>')
            body_rows += f'''<tr><td>{esc(r['booking_date'])}<br><span class="muted smalltext">{esc(r['start_time'])}–{esc(r['end_time'])}</span></td><td><b>{esc(r['title'])}</b><br><span class="muted smalltext">{esc(r['purpose'])}</span></td><td>{esc(r['resource_name'])}</td><td>{esc(r['full_name'])}</td><td><span class="badge {'green' if r['status']=='Подтверждено' else 'red'}">{esc(r['status'])}</span></td><td><div class="actions">{' '.join(actions) or '<span class="muted smalltext">—</span>'}</div></td></tr>'''
        resources = query_all("SELECT id,name FROM resources ORDER BY name")
        opts = '<option value="">Все ресурсы</option>' + ''.join(f'<option value="{r["id"]}" {"selected" if resource_id==str(r["id"]) else ""}>{esc(r["name"])}</option>' for r in resources)
        content = f'''<div class="pagehead"><div><h1>Бронирования</h1><div class="sub">Поиск, фильтрация и управление временными интервалами.</div></div><div class="btnrow"><a class="btn secondary" href="/export?entity=bookings&format=csv">CSV</a><a class="btn" href="/booking/new">＋ Создать</a></div></div><div class="card"><form method="get" action="/bookings" class="filters"><div class="field search"><label>Поиск</label><input name="q" value="{esc(search)}" placeholder="Название, ресурс, участник"></div><div class="field"><label>С даты</label><input type="date" name="from" value="{esc(start_date)}"></div><div class="field"><label>По дату</label><input type="date" name="to" value="{esc(end_date)}"></div><div class="field"><label>Ресурс</label><select name="resource">{opts}</select></div><div class="field"><label>Статус</label><select name="status"><option value="">Все</option><option {'selected' if status=='Подтверждено' else ''}>Подтверждено</option><option {'selected' if status=='Отменено' else ''}>Отменено</option></select></div><div class="field"><label>Сортировка</label><select name="sort"><option value="date" {'selected' if sort=='date' else ''}>По дате</option><option value="resource" {'selected' if sort=='resource' else ''}>По ресурсу</option><option value="title" {'selected' if sort=='title' else ''}>По названию</option></select></div><button class="btn">Применить</button><a class="btn secondary" href="/bookings">Сбросить</a></form></div><div class="card"><div class="sub smalltext" style="margin-bottom:10px">Найдено записей: {len(rows)}</div><div class="tablewrap"><table><thead><tr><th>Дата и время</th><th>Встреча</th><th>Ресурс</th><th>Инициатор</th><th>Статус</th><th>Действия</th></tr></thead><tbody>{body_rows or '<tr><td colspan="6"><div class="empty">По выбранным условиям записей нет.</div></td></tr>'}</tbody></table></div></div>'''
        return self.send_html(page("Бронирования", content, user, "/bookings", msg, kind))

    def booking_form(self, user, path, q, msg=""):
        bid = q.get("id", [""])[0]
        row = None
        if path == "/booking/edit":
            if not bid.isdigit(): return self.redirect("/bookings")
            row = query_one("SELECT * FROM bookings WHERE id=?", (int(bid),))
            if not row or (not is_admin(user) and row["user_id"] != user["id"]): return self.redirect("/bookings?msg=" + urlencode({"msg":"Запись не найдена или нет прав."})[4:])
            if row["status"] != "Подтверждено": return self.redirect("/bookings")
        resources = get_active_resources()
        current = lambda key, default="": esc(row[key] if row else default)
        options = ''.join(f'<option value="{r["id"]}" {"selected" if row and row["resource_id"]==r["id"] else ""}>{esc(r["name"])} · {esc(r["resource_type"])} (до {r["capacity"]} чел.)</option>' for r in resources)
        if not options: options = '<option value="">Сначала добавьте активный ресурс</option>'
        csrf = esc(SESSIONS[self.sid]["csrf"])
        heading = "Изменить бронирование" if row else "Новое бронирование"
        content = f'''<div class="pagehead"><div><h1>{heading}</h1><div class="sub">Укажите ресурс, дату и интервал использования.</div></div><a class="btn secondary" href="/bookings">← К списку</a></div>{f'<div class="alert err">{esc(msg)}</div>' if msg else ''}<section class="card"><form method="post" action="/booking/save"><input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="id" value="{current('id')}"><div class="formgrid"><div class="field full"><label>Название встречи / цель *</label><input name="title" required minlength="3" maxlength="160" value="{current('title')}" placeholder="Например: Совещание проектной команды"></div><div class="field full"><label>Ресурс *</label><select name="resource_id" required>{options}</select></div><div class="field"><label>Дата *</label><input type="date" name="booking_date" required min="{date.today().isoformat()}" value="{current('booking_date',date.today().isoformat())}"></div><div class="field"><label>Количество участников *</label><input type="number" name="participants" min="1" max="1000" required value="{current('participants','1')}"></div><div class="field"><label>Время начала *</label><input type="time" name="start_time" min="09:00" max="17:59" required value="{current('start_time','10:00')}"></div><div class="field"><label>Время окончания *</label><input type="time" name="end_time" min="09:01" max="18:00" required value="{current('end_time','11:00')}"></div><div class="field full"><label>Комментарий</label><textarea name="purpose" maxlength="1000" placeholder="Дополнительная информация">{current('purpose')}</textarea></div></div><div class="notice smalltext">Рабочий интервал: 09:00–18:00. Окончание должно быть позже начала. Система проверяет пересечения по ресурсу и дате перед сохранением.</div><div class="btnrow"><button class="btn">Сохранить бронирование</button><a class="btn secondary" href="/bookings">Отмена</a></div></form></section>'''
        return self.send_html(page(heading, content, user, "/bookings"))

    def save_booking(self, user, form):
        raw_id = (form.get("id") or "").strip()
        resource_id = (form.get("resource_id") or "").strip()
        if not resource_id.isdigit() or not query_one("SELECT id FROM resources WHERE id=? AND is_active=1", (int(resource_id),)):
            return self.redirect("/booking/new?msg=" + urlencode({"msg":"Выберите действующий ресурс."})[4:])
        try:
            booking_date, start, end, title, participants = validate_booking(
                form.get("booking_date"), form.get("start_time"), form.get("end_time"), form.get("title"), form.get("participants")
            )
        except ValidationError as exc:
            target = "/booking/edit?id=" + raw_id if raw_id.isdigit() else "/booking/new"
            return self.redirect(target + "&" + urlencode({"msg": str(exc), "kind":"err"}) if "?" in target else target + "?" + urlencode({"msg": str(exc), "kind":"err"}))
        if booking_date < date.today().isoformat():
            return self.redirect("/booking/new?" + urlencode({"msg":"Нельзя создавать бронирование на прошедшую дату.","kind":"err"}))
        purpose = (form.get("purpose") or "").strip()[:1000]
        with db() as conn:
            if raw_id:
                if not raw_id.isdigit(): return self.redirect("/bookings")
                existing = conn.execute("SELECT * FROM bookings WHERE id=?", (int(raw_id),)).fetchone()
                if not existing or (not is_admin(user) and existing["user_id"] != user["id"]): return self.redirect("/bookings")
                if existing["status"] != "Подтверждено": return self.redirect("/bookings")
                conn.execute("""UPDATE bookings SET resource_id=?,title=?,purpose=?,booking_date=?,start_time=?,end_time=?,participants=?,updated_at=? WHERE id=?""",
                    (int(resource_id),title,purpose,booking_date,start,end,participants,now_str(),int(raw_id)))
                bid = int(raw_id); owner_id = existing["user_id"]; action = "Изменение бронирования"
            else:
                cur = conn.execute("""INSERT INTO bookings(resource_id,user_id,title,purpose,booking_date,start_time,end_time,participants)
                    VALUES(?,?,?,?,?,?,?,?)""", (int(resource_id),user["id"],title,purpose,booking_date,start,end,participants))
                bid = cur.lastrowid; owner_id = user["id"]; action = "Создание бронирования"
        record_audit(self, user, action, "bookings", bid, f"{title}; {booking_date} {start}-{end}")
        add_notification(owner_id, "Бронирование сохранено", f"{title}: {booking_date}, {start}–{end}. Запись успешно сохранена.")
        return self.redirect("/bookings?" + urlencode({"msg":"Бронирование сохранено.","kind":"ok"}))

    def cancel_booking(self, user, form):
        bid = form.get("id", "")
        if not bid.isdigit(): return self.redirect("/bookings")
        row = query_one("SELECT * FROM bookings WHERE id=?", (int(bid),))
        if not row or (not is_admin(user) and row["user_id"] != user["id"]): return self.redirect("/bookings")
        with db() as conn:
            conn.execute("UPDATE bookings SET status='Отменено',updated_at=? WHERE id=?", (now_str(),int(bid)))
        record_audit(self, user, "Отмена бронирования", "bookings", int(bid), row["title"])
        add_notification(row["user_id"], "Бронирование отменено", f"Запись «{row['title']}» на {row['booking_date']} отменена.")
        return self.redirect("/bookings?" + urlencode({"msg":"Бронирование отменено.","kind":"ok"}))

    def resources_page(self, user, q, msg="", kind="info"):
        search = (q.get("q", [""])[0] or "").strip()
        type_filter = (q.get("type", [""])[0] or "").strip()
        where = ["is_active=1"]
        args = []
        if search:
            where.append("(name LIKE ? OR location LIKE ? OR description LIKE ?)"); args.extend([f"%{search}%"]*3)
        if type_filter: where.append("resource_type=?"); args.append(type_filter)
        rows = query_all("SELECT * FROM resources WHERE " + " AND ".join(where) + " ORDER BY name", tuple(args))
        types = query_all("SELECT DISTINCT resource_type FROM resources ORDER BY resource_type")
        type_opts = '<option value="">Все типы</option>' + ''.join(f'<option {"selected" if type_filter==r["resource_type"] else ""}>{esc(r["resource_type"])}</option>' for r in types)
        admin_form = ""
        if is_admin(user):
            edit_id = q.get("edit", [""])[0]
            edit = query_one("SELECT * FROM resources WHERE id=?", (int(edit_id),)) if edit_id.isdigit() else None
            field = lambda k, d="": esc(edit[k] if edit else d)
            admin_form = f'''<section class="card"><h2 style="font-size:18px;margin:0 0 14px">{'Изменить ресурс' if edit else 'Добавить ресурс'}</h2><form method="post" action="/resources/save"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><input type="hidden" name="id" value="{field('id')}"><div class="formgrid"><div class="field"><label>Название *</label><input name="name" required maxlength="120" value="{field('name')}" placeholder="Переговорная № 3"></div><div class="field"><label>Тип *</label><input name="resource_type" required maxlength="60" value="{field('resource_type','Переговорная')}" placeholder="Переговорная / Оборудование"></div><div class="field"><label>Расположение</label><input name="location" maxlength="120" value="{field('location')}"></div><div class="field"><label>Вместимость</label><input type="number" name="capacity" min="1" max="1000" value="{field('capacity','1')}"></div><div class="field full"><label>Описание</label><textarea name="description" maxlength="500">{field('description')}</textarea></div></div><div class="btnrow"><button class="btn">Сохранить ресурс</button>{'<a class="btn secondary" href="/resources">Отмена</a>' if edit else ''}</div></form></section>'''
        body_rows = ""
        for r in rows:
            actions = f'<a class="btn secondary small" href="/resources?edit={r["id"]}">Изменить</a><form class="inlineform" method="post" action="/resources/delete"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]["csrf"])}"><input type="hidden" name="id" value="{r["id"]}"><button class="btn danger small" onclick="return confirm(\'Скрыть ресурс?\')">Удалить</button></form>' if is_admin(user) else '<span class="muted smalltext">Просмотр</span>'
            body_rows += f'<tr><td><b>{esc(r["name"])}</b><br><span class="muted smalltext">{esc(r["description"])}</span></td><td>{esc(r["resource_type"])}</td><td>{esc(r["location"]) or "—"}</td><td>{r["capacity"]}</td><td><div class="actions">{actions}</div></td></tr>'
        content = f'''<div class="pagehead"><div><h1>Общие ресурсы</h1><div class="sub">Помещения, оборудование и рабочие места организации.</div></div><a class="btn secondary" href="/export?entity=resources&format=csv">Экспорт CSV</a></div><section class="card"><form class="filters" method="get"><div class="field search"><label>Поиск по названию и расположению</label><input name="q" value="{esc(search)}" placeholder="Введите часть названия"></div><div class="field"><label>Тип ресурса</label><select name="type">{type_opts}</select></div><button class="btn">Найти</button><a class="btn secondary" href="/resources">Сбросить</a></form></section>{admin_form}<section class="card"><div class="sub smalltext" style="margin-bottom:10px">Найдено ресурсов: {len(rows)}</div><div class="tablewrap"><table><thead><tr><th>Наименование</th><th>Тип</th><th>Местоположение</th><th>Вместимость</th><th>Действия</th></tr></thead><tbody>{body_rows or '<tr><td colspan="5"><div class="empty">Активные ресурсы не найдены.</div></td></tr>'}</tbody></table></div></section>'''
        return self.send_html(page("Ресурсы", content, user, "/resources", msg, kind))

    def save_resource(self, user, form):
        if not self.require_admin(user): return
        raw_id = form.get("id", "").strip()
        name = (form.get("name") or "").strip()
        resource_type = (form.get("resource_type") or "").strip()
        location = (form.get("location") or "").strip()
        description = (form.get("description") or "").strip()[:500]
        try: capacity = int(form.get("capacity", "1"))
        except ValueError: capacity = 0
        if len(name) < 3 or len(name) > 120 or len(resource_type) < 2 or not 1 <= capacity <= 1000:
            return self.redirect("/resources?" + urlencode({"msg":"Проверьте название, тип и вместимость ресурса.","kind":"err"}))
        with db() as conn:
            if raw_id.isdigit():
                conn.execute("UPDATE resources SET name=?,resource_type=?,location=?,capacity=?,description=?,updated_at=? WHERE id=?",(name,resource_type,location,capacity,description,now_str(),int(raw_id)))
                rid=int(raw_id); action="Изменение ресурса"
            else:
                cur=conn.execute("INSERT INTO resources(name,resource_type,location,capacity,description) VALUES(?,?,?,?,?)",(name,resource_type,location,capacity,description))
                rid=cur.lastrowid; action="Добавление ресурса"
        record_audit(self,user,action,"resources",rid,name)
        return self.redirect("/resources?"+urlencode({"msg":"Данные ресурса сохранены.","kind":"ok"}))

    def delete_resource(self, user, form):
        if not self.require_admin(user): return
        rid=form.get("id","")
        if not rid.isdigit(): return self.redirect("/resources")
        with db() as conn:
            count=conn.execute("SELECT COUNT(*) c FROM bookings WHERE resource_id=? AND status='Подтверждено' AND booking_date>=date('now','localtime')",(int(rid),)).fetchone()["c"]
            if count:
                return self.redirect("/resources?"+urlencode({"msg":"Нельзя скрыть ресурс с действующими будущими бронированиями.","kind":"err"}))
            conn.execute("UPDATE resources SET is_active=0,updated_at=? WHERE id=?",(now_str(),int(rid)))
        record_audit(self,user,"Деактивация ресурса","resources",int(rid))
        return self.redirect("/resources?"+urlencode({"msg":"Ресурс скрыт из списка активных.","kind":"ok"}))

    def users_page(self, user, q, msg="", kind="info"):
        search=(q.get("q",[""])[0] or "").strip()
        rows=query_all("""SELECT u.*,r.name role_name FROM users u JOIN roles r ON r.id=u.role_id
            WHERE (?='' OR u.full_name LIKE ? OR u.email LIKE ?) ORDER BY u.created_at DESC""",(search,f"%{search}%",f"%{search}%"))
        table=""
        for r in rows:
            role_opts=''.join(f'<option value="{role["id"]}" {"selected" if role["id"]==r["role_id"] else ""}>{esc(role["name"])}</option>' for role in query_all("SELECT * FROM roles ORDER BY id"))
            disabled = ("disabled" if r["id"]==user["id"] else "")
            table+=f'''<tr><td colspan="2"><form method="post" action="/admin/users/save" class="formgrid" style="gap:6px;grid-template-columns:1fr 1fr"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><input type="hidden" name="id" value="{r['id']}"><input name="full_name" aria-label="Ф.И.О." value="{esc(r['full_name'])}" required maxlength="120" style="min-width:130px;padding:7px"><input type="email" name="email" aria-label="Email" value="{esc(r['email'])}" required style="min-width:160px;padding:7px"><select name="role_id" style="min-width:140px;padding:7px">{role_opts}</select><button class="btn secondary small">Сохранить</button></form></td><td><span class="badge {'green' if r['is_active'] else 'red'}">{'Активна' if r['is_active'] else 'Заблокирована'}</span></td><td>{esc(r['created_at'])}</td><td><form method="post" action="/admin/users/active"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><input type="hidden" name="id" value="{r['id']}"><button class="btn {'danger' if r['is_active'] else 'soft'} small" {disabled}>{'Заблокировать' if r['is_active'] else 'Активировать'}</button></form></td></tr>'''
        content=f'''<div class="pagehead"><div><h1>Пользователи</h1><div class="sub">Управление учётными записями, ролями и доступом.</div></div></div><section class="card"><form class="filters" method="get"><div class="field search"><label>Поиск по имени или почте</label><input name="q" value="{esc(search)}" placeholder="Фамилия или email"></div><button class="btn">Найти</button><a class="btn secondary" href="/admin/users">Сбросить</a></form></section><section class="card"><div class="tablewrap"><table><thead><tr><th>Пользователь</th><th>Роль</th><th>Состояние</th><th>Создана</th><th>Доступ</th></tr></thead><tbody>{table or '<tr><td colspan="5"><div class="empty">Пользователи не найдены.</div></td></tr>'}</tbody></table></div><div class="notice smalltext">Самостоятельная регистрация создаёт роль «Пользователь». Назначение администратора выполняется только из этой панели.</div></section>'''
        return self.send_html(page("Пользователи",content,user,"/admin/users",msg,kind))

    def save_user(self,user,form):
        uid=form.get("id","")
        full_name=(form.get("full_name") or "").strip()
        email=(form.get("email") or "").strip().lower()
        role=form.get("role_id","")
        if not uid.isdigit() or not role.isdigit() or len(full_name)<2 or len(full_name)>120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):
            return self.redirect("/admin/users?"+urlencode({"msg":"Проверьте Ф.И.О., email и роль пользователя.","kind":"err"}))
        if int(uid)==user["id"] and int(role)!=user["role_id"]:
            return self.redirect("/admin/users?"+urlencode({"msg":"Нельзя изменить собственную роль администратора.","kind":"err"}))
        with db() as conn:
            if not conn.execute("SELECT id FROM roles WHERE id=?",(int(role),)).fetchone():
                return self.redirect("/admin/users")
            conn.execute("UPDATE users SET full_name=?,email=?,role_id=? WHERE id=?",(full_name,email,int(role),int(uid)))
        record_audit(self,user,"Изменение учётной записи","users",int(uid),f"{full_name}; {email}")
        return self.redirect("/admin/users?"+urlencode({"msg":"Учётная запись обновлена.","kind":"ok"}))

    def change_user_role(self,user,form):
        uid=form.get("id",""); role=form.get("role_id","")
        if not uid.isdigit() or not role.isdigit() or int(uid)==user["id"]: return self.redirect("/admin/users")
        with db() as conn:
            role_row=conn.execute("SELECT name FROM roles WHERE id=?",(int(role),)).fetchone()
            if not role_row: return self.redirect("/admin/users")
            conn.execute("UPDATE users SET role_id=? WHERE id=?",(int(role),int(uid)))
        record_audit(self,user,"Изменение роли пользователя","users",int(uid),role_row["name"])
        add_notification(int(uid),"Изменение роли","Администратор изменил роль вашей учётной записи.")
        return self.redirect("/admin/users?"+urlencode({"msg":"Роль пользователя обновлена.","kind":"ok"}))

    def toggle_user(self,user,form):
        uid=form.get("id","")
        if not uid.isdigit() or int(uid)==user["id"]: return self.redirect("/admin/users")
        with db() as conn:
            row=conn.execute("SELECT is_active FROM users WHERE id=?",(int(uid),)).fetchone()
            if not row: return self.redirect("/admin/users")
            new=0 if row["is_active"] else 1
            conn.execute("UPDATE users SET is_active=? WHERE id=?",(new,int(uid)))
        record_audit(self,user,"Изменение доступа пользователя","users",int(uid),"Активен" if new else "Заблокирован")
        return self.redirect("/admin/users?"+urlencode({"msg":"Состояние учётной записи обновлено.","kind":"ok"}))

    def logs_page(self,user,q,msg="",kind="info"):
        rows=query_all("""SELECT a.*,u.full_name FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 250""")
        body="".join(f'<tr><td>{esc(r["created_at"])}</td><td>{esc(r["full_name"] or "Система")}</td><td>{esc(r["action"])}</td><td>{esc(r["entity"])} {esc(r["entity_id"] or "")}</td><td>{esc(r["details"])}</td><td>{esc(r["ip_address"])}</td></tr>' for r in rows)
        content=f'''<div class="pagehead"><div><h1>Журнал действий</h1><div class="sub">Последние 250 событий: входы, изменения записей и операции администратора.</div></div><a class="btn secondary" href="/export?entity=logs&format=csv">Экспорт CSV</a></div><section class="card"><div class="tablewrap"><table><thead><tr><th>Дата</th><th>Пользователь</th><th>Действие</th><th>Объект</th><th>Детали</th><th>IP</th></tr></thead><tbody>{body or '<tr><td colspan="6"><div class="empty">Событий пока нет.</div></td></tr>'}</tbody></table></div></section>'''
        return self.send_html(page("Журнал действий",content,user,"/admin/logs",msg,kind))

    def notifications_page(self,user,msg="",kind="info"):
        rows=query_all("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100",(user["id"],))
        items="".join(f'<div class="listitem"><div><strong>{esc(r["title"])}</strong><div>{esc(r["message"])}</div><span class="muted smalltext">{esc(r["created_at"])}</span></div><span class="badge {"green" if r["is_read"] else "amber"}">{"Прочитано" if r["is_read"] else "Новое"}</span></div>' for r in rows)
        content=f'''<div class="pagehead"><div><h1>Уведомления</h1><div class="sub">Внутренние сообщения о создании, изменении и отмене бронирований.</div></div><form method="post" action="/notifications/read"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><button class="btn secondary">Отметить все прочитанными</button></form></div><section class="card"><div class="list">{items or '<div class="empty">Уведомлений пока нет.</div>'}</div></section>'''
        return self.send_html(page("Уведомления",content,user,"/notifications",msg,kind))

    def mark_notifications_read(self,user,form):
        with db() as conn: conn.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(user["id"],))
        record_audit(self,user,"Отметка уведомлений как прочитанных","notifications")
        return self.redirect("/notifications?"+urlencode({"msg":"Уведомления отмечены как прочитанные.","kind":"ok"}))

    def profile_page(self,user,msg="",kind="info"):
        content=f'''<div class="pagehead"><div><h1>Мой профиль</h1><div class="sub">Сведения об учётной записи и изменение пароля.</div></div></div><section class="card"><div class="list"><div class="listitem"><span>Ф.И.О.</span><b>{esc(user['full_name'])}</b></div><div class="listitem"><span>Электронная почта</span><b>{esc(user['email'])}</b></div><div class="listitem"><span>Роль</span><b>{esc(user['role_name'])}</b></div><div class="listitem"><span>Дата регистрации</span><b>{esc(user['created_at'])}</b></div></div></section><section class="card" style="max-width:620px"><h2 style="font-size:18px;margin:0 0 14px">Изменить пароль</h2><form method="post" action="/profile/password"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><div class="field"><label>Текущий пароль</label><input type="password" name="old_password" required></div><div class="field"><label>Новый пароль (минимум 10 символов)</label><input type="password" name="new_password" minlength="10" required></div><div class="field"><label>Повторите новый пароль</label><input type="password" name="new_password2" minlength="10" required></div><button class="btn">Обновить пароль</button></form></section>'''
        return self.send_html(page("Мой профиль",content,user,"/profile",msg,kind))

    def change_password(self,user,form):
        full=query_one("SELECT password_hash FROM users WHERE id=?",(user["id"],))
        old=form.get("old_password",""); new=form.get("new_password",""); new2=form.get("new_password2","")
        if not verify_password(old,full["password_hash"]): return self.redirect("/profile?"+urlencode({"msg":"Текущий пароль указан неверно.","kind":"err"}))
        if new!=new2: return self.redirect("/profile?"+urlencode({"msg":"Новые пароли не совпадают.","kind":"err"}))
        try: encoded=hash_password(new)
        except ValueError as exc: return self.redirect("/profile?"+urlencode({"msg":str(exc),"kind":"err"}))
        with db() as conn: conn.execute("UPDATE users SET password_hash=? WHERE id=?",(encoded,user["id"]))
        record_audit(self,user,"Изменение пароля","users",user["id"])
        return self.redirect("/profile?"+urlencode({"msg":"Пароль успешно изменён.","kind":"ok"}))

    def reports_page(self,user,msg="",kind="info"):
        counts=query_one("SELECT (SELECT COUNT(*) FROM users) u,(SELECT COUNT(*) FROM resources) r,(SELECT COUNT(*) FROM bookings) b,(SELECT COUNT(*) FROM audit_logs) a")
        content=f'''<div class="pagehead"><div><h1>Отчёты и экспорт</h1><div class="sub">Выгрузка списков в распространённые форматы.</div></div></div><div class="cards"><div class="stat"><div class="n">{counts['u']}</div><div class="k">Учётные записи</div></div><div class="stat"><div class="n">{counts['r']}</div><div class="k">Ресурсы</div></div><div class="stat"><div class="n">{counts['b']}</div><div class="k">Бронирования</div></div><div class="stat"><div class="n">{counts['a']}</div><div class="k">События журнала</div></div></div><section class="card"><h2 style="font-size:18px;margin-top:0">Экспорт бронирований</h2><p class="sub">Доступны CSV, Excel (XLSX), PDF и Word (DOCX).</p><div class="btnrow">{''.join(f'<a class="btn {"secondary" if fmt!="xlsx" else ""}" href="/export?entity=bookings&format={fmt}">{label}</a>' for fmt,label in [('csv','CSV'),('xlsx','Excel XLSX'),('pdf','PDF'),('docx','Word DOCX')])}</div></section><section class="card"><h2 style="font-size:18px;margin-top:0">Экспорт ресурсов</h2><div class="btnrow">{''.join(f'<a class="btn secondary" href="/export?entity=resources&format={fmt}">{label}</a>' for fmt,label in [('csv','CSV'),('xlsx','Excel XLSX'),('pdf','PDF'),('docx','Word DOCX')])}</div></section><section class="card"><h2 style="font-size:18px;margin-top:0">Экспорт пользователей и журнала</h2><div class="btnrow"><a class="btn secondary" href="/export?entity=users&format=csv">Пользователи CSV</a><a class="btn secondary" href="/export?entity=logs&format=csv">Журнал CSV</a></div><div class="notice smalltext">Выгрузки предназначены для учебного демонстрационного набора. Перед передачей реальных файлов следует исключить персональные данные, не относящиеся к задаче.</div></section>'''
        return self.send_html(page("Отчёты",content,user,"/reports",msg,kind))

    def backup_page(self,user,msg="",kind="info"):
        BACKUP_DIR.mkdir(exist_ok=True)
        files=sorted(BACKUP_DIR.glob("*.sqlite3"),key=lambda p:p.stat().st_mtime,reverse=True)
        options=''.join(f'<option value="{esc(p.name)}">{esc(p.name)} · {p.stat().st_size//1024} КБ</option>' for p in files)
        items=''.join(f'<div class="listitem"><span><b>{esc(p.name)}</b><br><span class="muted smalltext">{datetime.fromtimestamp(p.stat().st_mtime).strftime("%d.%m.%Y %H:%M:%S")} · {p.stat().st_size//1024} КБ</span></span><span class="badge green">Копия</span></div>' for p in files)
        content=f'''<div class="pagehead"><div><h1>Резервное копирование</h1><div class="sub">Создание копии SQLite и восстановление из выбранного файла.</div></div></div><div class="twocol"><section class="card"><h2 style="font-size:18px;margin-top:0">Создать резервную копию</h2><p class="sub">Копия формируется средствами SQLite backup API в папке backups.</p><form method="post" action="/admin/backup/create"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><button class="btn">Создать копию сейчас</button></form></section><section class="card"><h2 style="font-size:18px;margin-top:0">Восстановить данные</h2><p class="sub">Перед восстановлением автоматически создаётся резервная копия текущей БД.</p><form method="post" action="/admin/backup/restore" onsubmit="return confirm('Заменить текущую базу выбранной резервной копией?')"><input type="hidden" name="csrf" value="{esc(SESSIONS[self.sid]['csrf'])}"><div class="field"><label>Файл резервной копии</label><select name="filename" required>{options}</select></div><button class="btn danger" {"disabled" if not files else ""}>Восстановить</button></form></section></div><section class="card"><h2 style="font-size:18px;margin-top:0">Доступные копии</h2><div class="list">{items or '<div class="empty">Резервных копий пока нет.</div>'}</div></section>'''
        return self.send_html(page("Резервное копирование",content,user,"/admin/backup",msg,kind))

    def restore_backup(self,user,form):
        filename=form.get("filename","")
        if not re.fullmatch(r"workplace_backup_[0-9_]+\.sqlite3",filename): return self.redirect("/admin/backup")
        path=(BACKUP_DIR/filename).resolve()
        if path.parent!=BACKUP_DIR.resolve() or not path.is_file(): return self.redirect("/admin/backup")
        # Validate backup integrity before touching current database.
        test=sqlite3.connect(path)
        try:
            check=test.execute("PRAGMA integrity_check").fetchone()[0]
            if check!="ok": return self.redirect("/admin/backup?"+urlencode({"msg":"Резервная копия повреждена.","kind":"err"}))
        finally: test.close()
        create_backup()
        temp=DB_PATH.with_suffix(".restore.tmp")
        shutil.copy2(path,temp)
        os.replace(temp,DB_PATH)
        record_audit(self,user,"Восстановление базы данных","database",None,filename)
        # force login again, avoiding stale user context after restoring
        with SESSION_LOCK:
            SESSIONS[self.sid]["user_id"]=None
        return self.redirect("/login?"+urlencode({"msg":"База восстановлена. Войдите повторно."}))

    def export_data(self,user,q):
        entity=q.get("entity",["bookings"])[0]
        fmt=q.get("format",["csv"])[0]
        allowed={"bookings","resources","users","logs"}
        if entity not in allowed or fmt not in {"csv","xlsx","pdf","docx"}:
            return self.send_html(page("Ошибка экспорта",'<div class="auth"><div class="authbox"><h1>Неверный формат экспорта</h1><a class="btn" href="/">На главную</a></div></div>',user),400)
        if entity in {"users","logs"} and not is_admin(user): return self.send_html(page("Доступ запрещён",'<div class="auth"><div class="authbox"><h1>Доступ запрещён</h1></div></div>',user),403)
        if entity=="bookings":
            sql="""SELECT b.id,b.booking_date,b.start_time,b.end_time,b.title,b.purpose,r.name resource,u.full_name owner,b.participants,b.status FROM bookings b JOIN resources r ON r.id=b.resource_id JOIN users u ON u.id=b.user_id"""
            args=()
            if not is_admin(user): sql+=" WHERE b.user_id=?"; args=(user["id"],)
            sql+=" ORDER BY b.booking_date,b.start_time"
            rows=query_all(sql,args)
            headers=["ID","Дата","Начало","Окончание","Название","Комментарий","Ресурс","Инициатор","Участники","Статус"]
            data=[[r[k] for k in ["id","booking_date","start_time","end_time","title","purpose","resource","owner","participants","status"]] for r in rows]
            title="Отчёт по бронированиям"
        elif entity=="resources":
            rows=query_all("SELECT id,name,resource_type,location,capacity,description,is_active,created_at FROM resources ORDER BY name")
            headers=["ID","Наименование","Тип","Расположение","Вместимость","Описание","Активен","Создан"]
            data=[[r[k] for k in ["id","name","resource_type","location","capacity","description","is_active","created_at"]] for r in rows]
            title="Справочник ресурсов"
        elif entity=="users":
            rows=query_all("SELECT u.id,u.full_name,u.email,r.name role,u.is_active,u.created_at,u.last_login FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.id")
            headers=["ID","Ф.И.О.","Email","Роль","Активен","Создан","Последний вход"]
            data=[[r[k] for k in ["id","full_name","email","role","is_active","created_at","last_login"]] for r in rows]
            title="Учётные записи пользователей"
        else:
            rows=query_all("SELECT a.id,a.created_at,coalesce(u.full_name,'Система') actor,a.action,a.entity,a.entity_id,a.details,a.ip_address FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id")
            headers=["ID","Дата","Пользователь","Действие","Объект","ID объекта","Детали","IP"]
            data=[[r[k] for k in ["id","created_at","actor","action","entity","entity_id","details","ip_address"]] for r in rows]
            title="Журнал действий"
        filename=f"{entity}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        if fmt=="csv":
            out=io.StringIO(); writer=csv.writer(out,delimiter=";",lineterminator="\n"); writer.writerow(headers); writer.writerows(data)
            self.send_file_bytes(out.getvalue().encode("utf-8-sig"),filename+".csv","text/csv; charset=utf-8")
        elif fmt=="xlsx":
            try:
                from openpyxl import Workbook
                from openpyxl.styles import Font, PatternFill, Alignment
                wb=Workbook(); ws=wb.active; ws.title=entity[:31]; ws.append(headers)
                for row in data: ws.append([str(v) if v is not None else "" for v in row])
                for cell in ws[1]:
                    cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="2457D6"); cell.alignment=Alignment(horizontal="center")
                ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
                for col in ws.columns:
                    letter=col[0].column_letter
                    width=min(42,max(12,max(len(str(c.value or "")) for c in col)+2))
                    ws.column_dimensions[letter].width=width
                bio=io.BytesIO(); wb.save(bio)
                self.send_file_bytes(bio.getvalue(),filename+".xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            except ImportError:
                self.send_html(page("Экспорт недоступен",'<div class="auth"><div class="authbox"><h1>Не установлен openpyxl</h1><p>Выполните pip install -r requirements.txt.</p></div></div>',user),500)
        elif fmt=="docx":
            try:
                from docx import Document
                from docx.shared import Pt
                doc=Document(); doc.add_heading(title,0); doc.add_paragraph(f"Сформировано: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
                table=doc.add_table(rows=1,cols=len(headers)); table.style="Table Grid"
                for c,h in zip(table.rows[0].cells,headers): c.text=str(h)
                for row in data:
                    cells=table.add_row().cells
                    for c,v in zip(cells,row): c.text="" if v is None else str(v)
                bio=io.BytesIO(); doc.save(bio)
                self.send_file_bytes(bio.getvalue(),filename+".docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            except ImportError:
                self.send_html(page("Экспорт недоступен",'<div class="auth"><div class="authbox"><h1>Не установлен python-docx</h1><p>Выполните pip install -r requirements.txt.</p></div></div>',user),500)
        elif fmt=="pdf":
            try:
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib.enums import TA_CENTER
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
                from reportlab.pdfbase import pdfmetrics
                from reportlab.pdfbase.ttfonts import TTFont
                font_path=next((p for p in [r"C:\Windows\Fonts\arial.ttf",r"C:\Windows\Fonts\calibri.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"] if os.path.exists(p)),None)
                bold_path=next((p for p in [r"C:\Windows\Fonts\arialbd.ttf",r"C:\Windows\Fonts\calibrib.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"] if os.path.exists(p)),font_path)
                if not font_path: raise RuntimeError("Не найден системный шрифт с поддержкой кириллицы.")
                pdfmetrics.registerFont(TTFont("Workplace",font_path)); pdfmetrics.registerFont(TTFont("Workplace-Bold",bold_path))
                bio=io.BytesIO(); doc=SimpleDocTemplate(bio,pagesize=landscape(A4),rightMargin=24,leftMargin=24,topMargin=28,bottomMargin=28)
                styles=getSampleStyleSheet(); title_style=ParagraphStyle("RuTitle",parent=styles["Title"],fontName="Workplace-Bold",fontSize=16,leading=20,alignment=TA_CENTER,textColor=colors.HexColor("#17243a"))
                cell=ParagraphStyle("RuCell",parent=styles["BodyText"],fontName="Workplace",fontSize=7,leading=9)
                story=[Paragraph(esc(title),title_style),Spacer(1,10),Paragraph("Сформировано: "+datetime.now().strftime("%d.%m.%Y %H:%M"),cell),Spacer(1,10)]
                grid=[[Paragraph(esc(x),ParagraphStyle("head",parent=cell,fontName="Workplace-Bold",textColor=colors.white)) for x in headers]]
                grid += [[Paragraph(esc(v),cell) for v in row] for row in data]
                widths=[(landscape(A4)[0]-48)/len(headers)]*len(headers)
                table=Table(grid,colWidths=widths,repeatRows=1)
                table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#2457d6")),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#d7deea")),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
                story.append(table); doc.build(story)
                self.send_file_bytes(bio.getvalue(),filename+".pdf","application/pdf")
            except ImportError:
                self.send_html(page("Экспорт недоступен",'<div class="auth"><div class="authbox"><h1>Не установлен reportlab</h1><p>Выполните pip install -r requirements.txt.</p></div></div>',user),500)


def main():
    bootstrap_credentials = init_db()
    print("=" * 66)
    print("Октагон — бронирование общих ресурсов запущен")
    print(f"Адрес: http://{APP_HOST}:{APP_PORT}")
    if bootstrap_credentials:
        email, temporary_password = bootstrap_credentials
        print("Создана новая учётная запись администратора.")
        print(f"Логин: {email}")
        print(f"Одноразовый стартовый пароль: {temporary_password}")
        print("Сохраните пароль: повторно он не отображается. После входа смените его в профиле.")
    else:
        print("База уже инициализирована. Используйте ранее созданную учётную запись.")
    print("Для остановки нажмите Ctrl+C.")
    print("=" * 66)
    server=ThreadingHTTPServer((APP_HOST,APP_PORT),WorkplaceHandler)
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nСервер остановлен.")
    finally: server.server_close()


if __name__ == "__main__":
    main()
