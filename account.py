"""Sign-in for MOT Studio Render. Same account service as the MCP Practice Suite (so one e-mail and password for both), but a new
person must be approved by the administrator before the program opens: creating an account sends the administrator an e-mail with
Approve / Deny links, and the new person sees a waiting screen until the answer comes.  Standard library + PySide6 only."""
import datetime
import json
import urllib.error
import urllib.request

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout

import look

SB_URL = "https://erfgsisfvttercpytsnq.supabase.co"
SB_KEY = "sb_publishable_MzRfcJZToTLiwi_TimtM3A_ukRjN2bj"      # the public key (meant to be public; it cannot read or change accounts alone)
OFFLINE_DAYS = 14
SETTINGS = {}
save_settings = lambda: None


class SbError(Exception):
    def __init__(self, msg, offline=False, status=0):
        super().__init__(msg)
        self.offline, self.status = offline, status


def _sb(method, path, body=None, token=None, timeout=20):
    hdr = {"apikey": SB_KEY, "Content-Type": "application/json"}
    if token:                       # the publishable key is not a token, so it only goes in apikey
        hdr["Authorization"] = "Bearer " + token
    req = urllib.request.Request(SB_URL + path, data=json.dumps(body).encode() if body is not None else None, headers=hdr, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as ex:
        try:
            d = json.loads(ex.read().decode("utf-8"))
        except Exception:
            d = {}
        raise SbError(str(d.get("msg") or d.get("error_description") or d.get("message") or d.get("error") or "HTTP %s" % ex.code), False, ex.code)
    except Exception as ex:
        raise SbError("No internet connection (%s)" % ex, True)


def _pack(d):
    u = d.get("user") or {}
    return {"name": (u.get("user_metadata") or {}).get("name") or u.get("email", ""), "email": u.get("email", ""),
            "token": d.get("access_token", ""), "refresh": d.get("refresh_token", "")}


def login(email, pw):
    return _pack(_sb("POST", "/auth/v1/token?grant_type=password", {"email": email.strip().lower(), "password": pw}))


def refresh(rt):
    return _pack(_sb("POST", "/auth/v1/token?grant_type=refresh_token", {"refresh_token": rt}))


def signup(name, email, pw):
    _sb("POST", "/auth/v1/signup", {"email": email.strip().lower(), "password": pw, "data": {"name": name.strip(), "app": "mot_studio_render"}})


def send_code(email):
    _sb("POST", "/auth/v1/recover", {"email": email.strip().lower()})


def reset(email, code, new_pw):
    d = _sb("POST", "/auth/v1/verify", {"type": "recovery", "email": email.strip().lower(), "token": code.strip()})
    _sb("PUT", "/auth/v1/user", {"password": new_pw}, token=d.get("access_token"))


def request_access(token):
    """Makes the request (first time) and e-mails the administrator. Returns the state: pending / approved / denied."""
    d = _sb("POST", "/functions/v1/rs-access", {}, token=token, timeout=40)
    return d.get("state", "pending"), d.get("mail_error", "")


def admin_call(token, action="list", user_id=""):
    """The administrator's user list (the server only answers the admin e-mail)."""
    return _sb("POST", "/functions/v1/rs-admin", {"action": action, "user_id": user_id}, token=token).get("users", [])


def fresh_token():
    return refresh(_dec(SETTINGS.get("acct_refresh", "")))


def state(token):
    d = _sb("POST", "/rest/v1/rpc/rs_access_status", {}, token=token)
    return d.get("state", "none") if isinstance(d, dict) else "none"


# ---- remembering the sign-in on this PC (encrypted with the Windows account)
def _enc(t):
    try:
        import secrets_store
        return secrets_store.protect(t) if secrets_store.available() else t
    except Exception:
        return t


def _dec(t):
    try:
        import secrets_store
        return secrets_store.unprotect(t) if secrets_store.available() else t
    except Exception:
        return ""


def remember(u):
    SETTINGS["acct_refresh"] = _enc(u["refresh"])
    SETTINGS["acct_email"] = u["email"]
    SETTINGS["acct_name"] = u["name"]
    SETTINGS["acct_ok"] = datetime.date.today().isoformat()
    save_settings()


def forget():
    for k in ("acct_refresh", "acct_ok"):
        SETTINGS.pop(k, None)
    save_settings()


def _fresh():
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(SETTINGS.get("acct_ok", ""))).days <= OFFLINE_DAYS
    except Exception:
        return False


class _Call(QThread):
    done = Signal(object, object)

    def __init__(self, fn, *a):
        super().__init__()
        self.fn, self.a = fn, a

    def run(self):
        try:
            self.done.emit(self.fn(*self.a), None)
        except BaseException as ex:
            self.done.emit(None, ex)


def _wait(parent, fn, *a):
    """runs a network call without freezing the window"""
    from PySide6.QtCore import QEventLoop
    loop, box = QEventLoop(), {}
    th = _Call(fn, *a)
    th.done.connect(lambda v, e: (box.update(v=v, e=e), loop.quit()))
    th.start()
    loop.exec()
    th.wait()
    if box.get("e"):
        raise box["e"]
    return box.get("v")


class WaitDialog(QDialog):
    """Shown until the administrator answers. Asks every 5 seconds, so the program opens by itself once approved."""

    def __init__(self, user, mail_error=""):
        super().__init__()
        self.u, self.ok = user, False
        self.setWindowTitle("MOT Studio Render")
        self.setWindowIcon(look.app_icon())
        self.setFixedSize(460, 360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(46, 30, 46, 26)
        m = QLabel()
        m.setAlignment(Qt.AlignmentFlag.AlignCenter)
        m.setPixmap(look.logo_pixmap().scaledToHeight(96, Qt.TransformationMode.SmoothTransformation))
        lay.addWidget(m)
        self.t = QLabel()
        self.t.setWordWrap(True)
        self.t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.t, 1)
        self.msg = ("<span style='font-size:16px;font-weight:700'>Waiting for approval</span><br><br>"
                    "Your request was sent to the administrator. This window opens the program by itself as soon as it is approved.<br><br>"
                    "<span style='color:#9b968a'>%s</span>")
        self.t.setText(self.msg % ("Signed in as " + user["email"]))
        if mail_error:
            self.t.setText(self.msg % "The administrator could not be e-mailed yet. They will see it as soon as that is set up.")
        row = QHBoxLayout()
        a = QPushButton("Check now")
        a.clicked.connect(self.check)
        b = QPushButton("Sign out")
        b.clicked.connect(self.out)
        row.addWidget(a)
        row.addWidget(b)
        lay.addLayout(row)
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.check)
        self.tm.start(5000)
        self.busy = False

    def out(self):
        forget()
        self.reject()

    def check(self):
        if self.busy:
            return
        self.busy = True
        try:
            try:
                u = refresh(_dec(SETTINGS.get("acct_refresh", ""))) if SETTINGS.get("acct_refresh") else self.u
                self.u = u
                remember(u)
                st = state(u["token"])
            except SbError:
                return
            if st == "approved":
                SETTINGS["acct_ok"] = datetime.date.today().isoformat()
                save_settings()
                self.ok = True
                self.accept()
            elif st == "denied":
                self.tm.stop()
                forget()
                QMessageBox.information(self, "MOT Studio Render", "The administrator did not approve this account.")
                self.reject()
        finally:
            self.busy = False


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.user = None
        self.mode = "login"
        self.setWindowTitle("MOT Studio Render")
        self.setWindowIcon(look.app_icon())
        self.setFixedSize(460, 640)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(46, 30, 46, 26)
        lay.setSpacing(8)
        m = QLabel()
        m.setAlignment(Qt.AlignmentFlag.AlignCenter)
        m.setPixmap(look.logo_pixmap().scaledToHeight(110, Qt.TransformationMode.SmoothTransformation))
        lay.addWidget(m)
        t = QLabel("<span style='font-size:17px;font-weight:700;letter-spacing:3px'>MOT STUDIO RENDER</span>")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        lay.addStretch(1)
        self.head = QLabel()
        self.head.setStyleSheet("font-size:15px;font-weight:700;")
        lay.addWidget(self.head)
        self.f_name = QLineEdit(); self.f_name.setPlaceholderText("Your name")
        self.f_email = QLineEdit(); self.f_email.setPlaceholderText("Email address")
        self.f_email.setText(SETTINGS.get("acct_email", ""))
        self.f_code = QLineEdit(); self.f_code.setPlaceholderText("Code from the email")
        self.f_pw = QLineEdit(); self.f_pw.setPlaceholderText("Password")
        self.f_pw2 = QLineEdit(); self.f_pw2.setPlaceholderText("Repeat password")
        for f in (self.f_pw, self.f_pw2):
            f.setEchoMode(QLineEdit.EchoMode.Password)
        for f in (self.f_name, self.f_email, self.f_code, self.f_pw, self.f_pw2):
            f.setMinimumHeight(34)
            f.returnPressed.connect(self.go)
            lay.addWidget(f)
        self.show_pw = QCheckBox("Show password")
        self.show_pw.toggled.connect(lambda on: [f.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password) for f in (self.f_pw, self.f_pw2)])
        lay.addWidget(self.show_pw)
        self.keep = QCheckBox("Keep me signed in on this PC")
        self.keep.setChecked(True)
        lay.addWidget(self.keep)
        self.err = QLabel("")
        self.err.setWordWrap(True)
        lay.addWidget(self.err)
        self.btn = QPushButton()
        self.btn.setObjectName("run")
        self.btn.setMinimumHeight(42)
        self.btn.clicked.connect(self.go)
        lay.addWidget(self.btn)
        row = QHBoxLayout()
        self.l1, self.l2 = QPushButton(), QPushButton()
        for b in (self.l1, self.l2):
            b.setFlat(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("QPushButton{background:transparent;border:none;color:#9b968a;text-decoration:underline;}QPushButton:hover{color:#e0cf94;}")
            row.addWidget(b)
        lay.addLayout(row)
        self.l1.clicked.connect(lambda: self.set_mode("register" if self.mode == "login" else "login"))
        self.l2.clicked.connect(self.l2_click)
        self.setStyleSheet("QPushButton#run{background:#b39a55;border:1px solid #b39a55;color:#1a1608;font-weight:700;border-radius:8px;}"
                           "QPushButton#run:hover{background:#e0cf94;}")
        self.set_mode("login")

    def say(self, text, good=False):
        self.err.setStyleSheet("color:%s;" % ("#8fcf9a" if good else "#ff8f9c"))
        self.err.setText(text)

    def set_mode(self, m):
        self.mode = m
        self.say("")
        reg, res = m == "register", m == "reset"
        self.head.setText({"login": "Sign in", "register": "Create your account", "reset": "Reset your password"}[m])
        self.f_name.setVisible(reg)
        self.f_code.setVisible(res)
        self.f_pw.setPlaceholderText("New password (at least 8 characters)" if (reg or res) else "Password")
        self.f_pw2.setVisible(reg or res)
        self.keep.setVisible(m == "login")
        self.btn.setText({"login": "Sign in", "register": "Request access", "reset": "Set new password"}[m])
        self.l1.setText("Create a new account" if m == "login" else "I already have an account")
        self.l2.setText("Forgot password?" if m == "login" else ("Email me a code" if res else ""))
        self.l2.setVisible(m in ("login", "reset"))

    def l2_click(self):
        if self.mode == "login":
            self.set_mode("reset")
            return
        em = self.f_email.text().strip()
        if "@" not in em:
            self.say("Enter your email address first.")
            return
        try:
            _wait(self, send_code, em)
            self.say("A code was sent to that email. Enter it below with your new password.", True)
        except SbError as ex:
            self.say(str(ex))

    def finish(self, u, creating=False):
        """Account is fine: now the administrator's approval decides."""
        try:
            st, mail_err = _wait(self, request_access, u["token"])
        except SbError as ex:
            if ex.offline and SETTINGS.get("acct_email") == u["email"] and _fresh():
                self.user = u
                self.accept()
                return
            self.say(str(ex))
            return
        if self.keep.isChecked() or creating:
            remember(u)
        else:
            SETTINGS["acct_email"] = u["email"]
            save_settings()
        if st == "denied":
            self.say("The administrator did not approve this account.")
            forget()
            return
        if st != "approved":
            w = WaitDialog(u, mail_err)
            self.hide()
            w.exec()
            if not w.ok:
                self.show()
                return
            u = w.u
        SETTINGS["acct_ok"] = datetime.date.today().isoformat()
        save_settings()
        self.user = u
        self.accept()

    def go(self):
        em, pw = self.f_email.text().strip(), self.f_pw.text()
        if self.mode == "login":
            try:
                u = _wait(self, login, em, pw)
            except SbError as ex:
                if ex.offline:
                    self.say("No internet connection. Without internet you can only open the program on a PC that signed in within the last %d days." % OFFLINE_DAYS)
                else:
                    self.say("That email and password do not match." if ex.status in (400, 401, 422) else str(ex))
                return
            self.finish(u)
            return
        if "@" not in em or "." not in em.split("@")[-1]:
            self.say("Enter a valid email address.")
            return
        if len(pw) < 8:
            self.say("The password needs at least 8 characters.")
            return
        if pw != self.f_pw2.text():
            self.say("The two passwords are not the same.")
            return
        try:
            if self.mode == "register":
                if not self.f_name.text().strip():
                    self.say("Enter your name.")
                    return
                _wait(self, signup, self.f_name.text(), em, pw)
                try:
                    u = _wait(self, login, em, pw)
                except SbError as ex:
                    if "confirm" in str(ex).lower():
                        QMessageBox.information(self, "MOT Studio Render", "Your account was created.\n\nClick the link in the email we sent to confirm your address, then sign in here. "
                                                "After that the administrator is asked to approve you.")
                        self.set_mode("login")
                        return
                    raise
                self.finish(u, True)
            else:
                _wait(self, reset, em, self.f_code.text(), pw)
                QMessageBox.information(self, "MOT Studio Render", "Your password was changed. Sign in with the new one.")
                self.f_pw.clear(); self.f_pw2.clear()
                self.set_mode("login")
        except SbError as ex:
            self.say(str(ex))


def gate(app=None):
    """True when this person may use the program. Called once at start."""
    rt = _dec(SETTINGS.get("acct_refresh", "")) if SETTINGS.get("acct_refresh") else ""
    if rt:
        try:
            u = refresh(rt)
        except SbError as ex:
            if ex.offline and _fresh():
                return True                      # no internet: the last approved sign-in is good for 14 days
            if not ex.offline and ex.status in (400, 401, 403, 422):
                forget()
        else:
            remember(u)
            try:
                st = state(u["token"])
            except SbError as ex:
                return bool(ex.offline and _fresh())
            if st == "approved":
                SETTINGS["acct_ok"] = datetime.date.today().isoformat()
                save_settings()
                return True
            if st == "denied":
                forget()
                QMessageBox.information(None, "MOT Studio Render", "The administrator has switched your access off.")
            elif st in ("pending", "none"):
                try:
                    st, err = request_access(u["token"])
                except SbError:
                    err = ""
                if st == "approved":
                    return True
                w = WaitDialog(u, err)
                if w.exec() and w.ok:
                    return True
    d = LoginDialog()
    return bool(d.exec() and d.user)


class UsersDialog(QDialog):
    """Administrator only: who may use the program. Approve or revoke with one click."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QScrollArea, QWidget
        self.setWindowTitle("MOT Studio Render - users")
        self.setMinimumSize(560, 420)
        self.tok = None
        lay = QVBoxLayout(self)
        self.note = QLabel("")
        lay.addWidget(self.note)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        self.box = QWidget()
        self.col = QVBoxLayout(self.box)
        self.col.setAlignment(Qt.AlignmentFlag.AlignTop)
        sc.setWidget(self.box)
        lay.addWidget(sc, 1)
        self.reload()

    def reload(self, action="list", uid=""):
        try:
            if self.tok is None:
                u = _wait(self, fresh_token)
                remember(u)
                self.tok = u["token"]
            users = _wait(self, admin_call, self.tok, action, uid)
        except SbError as ex:
            self.note.setText("Could not load the list: %s" % ex)
            return
        while self.col.count():
            w = self.col.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.note.setText("%d people" % len(users))
        for u in users:
            row = QHBoxLayout()
            st = u["status"]
            col = {"approved": "#8fcf9a", "denied": "#ff8f9c"}.get(st, "#e0cf94")
            t = QLabel("<b>%s</b><br><span style='color:#9b968a'>%s</span>" % (u.get("name") or "", u["email"]))
            s = QLabel(st.upper())
            s.setStyleSheet("color:%s;font-weight:700;" % col)
            s.setFixedWidth(90)
            row.addWidget(t, 1)
            row.addWidget(s)
            if st != "approved":
                b = QPushButton("Approve")
                b.clicked.connect(lambda _=False, i=u["user_id"]: self.reload("approve", i))
                row.addWidget(b)
            if st != "denied":
                b = QPushButton("Revoke" if st == "approved" else "Deny")
                b.clicked.connect(lambda _=False, i=u["user_id"]: self.reload("deny", i))
                row.addWidget(b)
            w = QWidget()
            w.setLayout(row)
            self.col.addWidget(w)


def is_admin():
    """True when the signed-in person is the administrator (the server decides)."""
    try:
        u = fresh_token()
        remember(u)
        admin_call(u["token"])
        return True
    except Exception:
        return False
