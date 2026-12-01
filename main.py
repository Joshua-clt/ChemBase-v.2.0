import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Literal, cast

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from nicegui import app, ui

from chem_data import (
    LABO_FILES_DIR,
    build_3dmol_html,
    clean_val,
    generate_bottle_label_html,
    generate_labo_entry_html,
    generate_molecule_html,
    sanitize_filename,
)
from database import (
    authenticate_user_checked,
    change_own_password,
    create_lab,
    get_all_inventory,
    get_all_labo_entries,
    get_all_syntheses,
    get_lab_by_api_key,
    get_labo_attachment,
    get_membership,
    get_user_by_username,
    get_user_labs,
    init_db,
    join_lab_by_code,
    log_activity,
    read_db_status,
    register_user_account,
    request_password_reset,
)
from theme import LOGO_SVG, NAV_ICONS, THEME_TOGGLE_SVGS, inject_theme, safe_html
from views_admin_analytics import build_analytics_and_admin_views
from views_catalog import build_catalog_and_proposal_views
from views_labo import build_labo_view
from views_stocks import build_stocks_view

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)
os.makedirs(LABO_FILES_DIR, exist_ok=True)

IS_RENDER = os.environ.get("RENDER") is not None
STORAGE_SECRET = (
    os.environ.get("STORAGE_SECRET")
    or (secrets.token_hex(32) if IS_RENDER else "chembase-local-dev-secret-2026")
)
SESSION_COOKIE_NAME = "cb_auth"
SESSION_TTL_SECONDS = 7 * 24 * 3600

LAB_ROLE_LABELS = {
    "owner": "Fondateur",
    "admin": "Responsable",
    "member": "Chercheur",
    "viewer": "Lecteur",
}

TAB_META = {
    "recherche": ("Catalogue & Synthèses", "Fiches, réactions & faisabilité"),
    "stocks": ("Inventaire & Commandes", "Quantités, seuils & traçabilité"),
    "labo": ("Cahier de Laboratoire", "Stœchiométrie & essais archivés"),
    "dashboard": ("Analytique R&D", "Rendements, dangers SGH & veille"),
    "proposition": ("Nouvelle Fiche", "Extraction PubChem & contribution"),
    "admin": ("Administration", "Modération, équipe & sécurité"),
}

init_db()


# ------------------------------------------------------------------
# JETONS & COOKIES SIGNÉS HMAC-SHA256 POUR VERROUILLER LES ROUTES API
# ------------------------------------------------------------------
def _sign_token(purpose: str, username: str, ttl_seconds: int) -> str:
    exp = int(time.time()) + int(ttl_seconds)
    u_b64 = base64.urlsafe_b64encode(username.encode("utf-8")).decode("ascii").rstrip("=")
    payload = f"{purpose}.{u_b64}.{exp}"
    sig = hmac.new(STORAGE_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def _verify_token(purpose: str, token: str) -> str | None:
    if not token:
        return None
    parts = token.split(".")
    if len(parts) != 4 or parts[0] != purpose:
        return None
    _p, u_b64, exp_s, sig = parts
    try:
        if int(exp_s) < int(time.time()):
            return None
        payload = f"{purpose}.{u_b64}.{exp_s}"
        expected = hmac.new(STORAGE_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        pad = "=" * (-len(u_b64) % 4)
        return base64.urlsafe_b64decode((u_b64 + pad).encode("ascii")).decode("utf-8")
    except Exception:
        return None


def _get_authenticated_user(request: Request) -> dict[str, Any] | None:
    cookie_val = request.cookies.get(SESSION_COOKIE_NAME, "")
    uname = _verify_token("session", cookie_val)
    if not uname:
        return None
    return get_user_by_username(uname)


def _resolve_api_lab(request: Request, requested_lab_id: int | None = None) -> dict[str, Any] | None:
    provided = clean_val(request.headers.get("X-API-Key"))
    if provided:
        return get_lab_by_api_key(provided)
    user = _get_authenticated_user(request)
    if not user:
        return None
    labs = get_user_labs(int(user["id"]))
    if not labs:
        return None
    if requested_lab_id is not None:
        return next((lb for lb in labs if int(lb["id"]) == int(requested_lab_id)), None)
    return labs[0]


def _unauthorized_html() -> HTMLResponse:
    return HTMLResponse(
        content="<!DOCTYPE html><html lang='fr'><body style='font-family:sans-serif;padding:40px;background:#0b1212;color:#e6edf3;'>"
        "<h3>Accès non autorisé</h3><p>Connectez-vous à ChemBase pour consulter ce document.</p>"
        "<a href='/' style='color:#38bdf8;'>← Retour à ChemBase</a></body></html>",
        status_code=401,
    )


@app.get("/api/session/establish")
def establish_session_cookie(token: str = ""):
    uname = _verify_token("ticket", token)
    if not uname:
        return Response(status_code=403)
    resp = Response(status_code=204)
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=_sign_token("session", uname, SESSION_TTL_SECONDS),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=IS_RENDER,
        path="/",
    )
    return resp


@app.post("/api/session/clear")
def clear_session_cookie():
    resp = Response(status_code=204)
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return resp


_LAST_STUDIO_WAKE = 0.0


def _wake_chemstudio_async():
    global _LAST_STUDIO_WAKE
    studio_url = clean_val(os.environ.get("CHEMSTUDIO_URL", "")).rstrip("/")
    if not studio_url:
        return
    now = time.time()
    if now - _LAST_STUDIO_WAKE < 300:
        return
    _LAST_STUDIO_WAKE = now

    def _ping():
        try:
            urllib.request.urlopen(f"{studio_url}/api/ping", timeout=15)
        except Exception:
            pass

    threading.Thread(target=_ping, daemon=True).start()


@app.get("/api/ping")
def api_ping():
    return JSONResponse(content={"ok": True, "app": "ChemBase"})


# ------------------------------------------------------------------
# ROUTES PROTÉGÉES ET ISOLÉES PAR LABORATOIRE
# ------------------------------------------------------------------
@app.get("/api/3d", response_class=HTMLResponse)
def serve_3d_viewer(request: Request, cas: str = "", dark: int = 1):
    if not _get_authenticated_user(request):
        return _unauthorized_html()
    return HTMLResponse(content=build_3dmol_html(cas, dark_mode=bool(dark)))


@app.get("/api/label", response_class=HTMLResponse)
def serve_bottle_label(
    request: Request,
    nom: str = "",
    cas: str = "",
    formule: str = "",
    pictos: str = "",
    stockage: str = "",
    op: str = "chercheur",
):
    user = _get_authenticated_user(request)
    if not user:
        return _unauthorized_html()
    return HTMLResponse(
        content=generate_bottle_label_html(
            nom=nom,
            cas=cas,
            formule=formule,
            pictos=pictos,
            stockage=stockage,
            operateur=op or str(user["username"]),
        )
    )


@app.get("/api/print/fiche/{synth_id}", response_class=HTMLResponse)
def serve_print_fiche(request: Request, synth_id: int, lab_id: int | None = None):
    user = _get_authenticated_user(request)
    if not user:
        return _unauthorized_html()
    uid = int(user["id"])
    labs_to_check: list[int] = []
    if lab_id is not None:
        if not get_membership(uid, int(lab_id)):
            return _unauthorized_html()
        labs_to_check = [int(lab_id)]
    else:
        labs_to_check = [int(lb["id"]) for lb in get_user_labs(uid)]

    row = None
    for lid in labs_to_check:
        row = next((r for r in get_all_syntheses(lab_id=lid) if int(r["id"]) == int(synth_id)), None)
        if row:
            break
    if not row:
        return HTMLResponse(content="<html><body><h3>Fiche introuvable.</h3></body></html>", status_code=404)
    return HTMLResponse(content=generate_molecule_html(row).decode("utf-8"))


@app.get("/api/print/labo/{entry_id}", response_class=HTMLResponse)
def serve_print_labo(request: Request, entry_id: int, lab_id: int | None = None):
    user = _get_authenticated_user(request)
    if not user:
        return _unauthorized_html()
    uid = int(user["id"])
    labs_to_check: list[int] = []
    if lab_id is not None:
        if not get_membership(uid, int(lab_id)):
            return _unauthorized_html()
        labs_to_check = [int(lab_id)]
    else:
        labs_to_check = [int(lb["id"]) for lb in get_user_labs(uid)]

    entry = None
    for lid in labs_to_check:
        entry = next((e for e in get_all_labo_entries(lab_id=lid) if int(e["id"]) == int(entry_id)), None)
        if entry:
            break
    if not entry:
        return HTMLResponse(content="<html><body><h3>Essai introuvable.</h3></body></html>", status_code=404)
    return HTMLResponse(content=generate_labo_entry_html(entry))


@app.get("/api/labo/attachment/{entry_id}")
def serve_labo_attachment(request: Request, entry_id: int, lab_id: int | None = None):
    user = _get_authenticated_user(request)
    if not user:
        return _unauthorized_html()
    uid = int(user["id"])
    labs_to_check: list[int] = []
    if lab_id is not None:
        if not get_membership(uid, int(lab_id)):
            return _unauthorized_html()
        labs_to_check = [int(lab_id)]
    else:
        labs_to_check = [int(lb["id"]) for lb in get_user_labs(uid)]

    att = None
    for lid in labs_to_check:
        att = get_labo_attachment(entry_id, lab_id=lid)
        if att:
            break
    if not att:
        return HTMLResponse(content="<html><body><h3>Pièce jointe introuvable.</h3></body></html>", status_code=404)
    fname, mime, raw_bytes = att
    safe_name = sanitize_filename(fname) or f"attachment_{entry_id}"
    return Response(
        content=raw_bytes,
        media_type=mime,
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )


@app.get("/api/v1/catalog")
def api_v1_catalog(request: Request, q: str = "", lab_id: int | None = None):
    lab = _resolve_api_lab(request, requested_lab_id=lab_id)
    if not lab:
        return JSONResponse(content={"error": "Clé X-API-Key invalide ou session manquante"}, status_code=401)
    q_low = clean_val(q).lower()
    rows = get_all_syntheses(lab_id=int(lab["id"]))
    items = []
    for r in rows:
        item = {
            "id": r.get("id"),
            "produit": clean_val(r.get("Produit final")),
            "cas": clean_val(r.get("Numéro CAS")),
            "smiles": clean_val(r.get("SMILES")),
            "formule": clean_val(r.get("Formule brute & masse")),
            "reaction_1": clean_val(r.get("Réaction 1")),
            "reaction_2": clean_val(r.get("Réaction 2")),
            "reactifs": [clean_val(r.get(f"Réactifs {i}")) for i in range(1, 5) if clean_val(r.get(f"Réactifs {i}"))],
            "rendement": clean_val(r.get("Rendement")),
            "sgh": clean_val(r.get("Pictogrammes danger")),
        }
        if not q_low or q_low in item["produit"].lower() or q_low in item["cas"].lower():
            items.append(item)
    return JSONResponse(
        content={
            "lab_id": int(lab["id"]),
            "lab_name": str(lab["name"]),
            "count": len(items),
            "items": items,
        }
    )


@app.get("/api/v1/molecule/{cas}")
def api_v1_molecule(request: Request, cas: str, lab_id: int | None = None):
    lab = _resolve_api_lab(request, requested_lab_id=lab_id)
    if not lab:
        return JSONResponse(content={"error": "Clé X-API-Key invalide ou session manquante"}, status_code=401)
    target = clean_val(cas).lower()
    row = next(
        (r for r in get_all_syntheses(lab_id=int(lab["id"])) if clean_val(r.get("Numéro CAS")).lower() == target),
        None,
    )
    if not row:
        return JSONResponse(content={"error": "Molécule introuvable"}, status_code=404)
    return JSONResponse(content=dict(row))


DEFAULT_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
    '<defs><linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">'
    '<stop offset="0%" stop-color="#10b981"/>'
    '<stop offset="55%" stop-color="#38bdf8"/>'
    '<stop offset="100%" stop-color="#1d4ed8"/>'
    '</linearGradient></defs>'
    '<rect width="120" height="120" rx="26" fill="#0b1212"/>'
    '<polygon points="60,12 102,36 102,84 60,108 18,84 18,36" '
    'fill="none" stroke="url(#g)" stroke-width="9" stroke-linejoin="round"/>'
    '<text x="60" y="74" text-anchor="middle" font-family="Arial, sans-serif" '
    'font-size="40" font-weight="800" fill="#f8fafc">CB</text>'
    '</svg>'
)


def find_favicon() -> str:
    for folder in (BASE_DIR, IMAGES_DIR):
        for ext in ("png", "ico", "svg", "jpg", "jpeg"):
            path = os.path.join(folder, f"chembase_logo.{ext}")
            if os.path.exists(path):
                return path
    b64 = base64.b64encode(DEFAULT_FAVICON_SVG.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


@ui.page("/")
def index_page(new_cas: str = "", new_name: str = "", new_smiles: str = ""):
    inject_theme()
    _wake_chemstudio_async()

    saved_dark = bool(app.storage.user.get("dark", True))
    saved_user_name = str(app.storage.user.get("auth_username", "") or "")
    restored_user = get_user_by_username(saved_user_name) if saved_user_name else None

    dark = ui.dark_mode(value=saved_dark)
    state: dict[str, Any] = {
        "tab": "recherche",
        "dark": saved_dark,
        "username": restored_user["username"] if restored_user else "",
        "auth_user": restored_user,
        "lab_id": None,
        "lab_name": "",
        "lab_role": "",
    }
    pending_prefill: dict[str, str] = {
        "cas": clean_val(new_cas),
        "name": clean_val(new_name),
        "smiles": clean_val(new_smiles),
    }

    init_mode = "dark" if saved_dark else "light"
    ui.timer(0.05, lambda: ui.run_javascript(f'window.cbApplyTheme("{init_mode}");'), once=True)

    page_root = ui.element("div").style("width:100%;min-height:100vh;")
    active_refresh_hooks: dict[str, Any] = {}
    dirty_tabs: set[str] = set()

    flash_saved = app.storage.user.pop("flash_msg", None)
    if isinstance(flash_saved, (list, tuple)) and len(flash_saved) == 2:
        raw_t = str(flash_saved[0])
        f_type: Literal["positive", "negative", "warning", "info", "ongoing"] = (
            cast(Literal["positive", "negative", "warning", "info", "ongoing"], raw_t)
            if raw_t in ("positive", "negative", "warning", "info", "ongoing")
            else "info"
        )
        f_text = str(flash_saved[1])

        def _show_flash() -> None:
            ui.notify(f_text, type=f_type)

        ui.timer(0.12, _show_flash, once=True)

    def _redirect_home(
        establish_username: str | None = None,
        clear_cookie: bool = False,
        flash: tuple[str, str] | None = None,
    ):
        if flash is not None:
            app.storage.user["flash_msg"] = [flash[0], flash[1]]
        if establish_username:
            ticket = _sign_token("ticket", establish_username, 60)
            url = f"/api/session/establish?token={urllib.parse.quote(ticket)}"
            ui.run_javascript(
                f'fetch({json.dumps(url)}, {{credentials: "same-origin"}}).finally(() => window.location.replace("/"));'
            )
        elif clear_cookie:
            ui.run_javascript(
                'fetch("/api/session/clear", {method: "POST", credentials: "same-origin"}).finally(() => window.location.replace("/"));'
            )
        else:
            ui.run_javascript('window.location.replace("/");')

    def sync_http_cookie(username: str):
        ticket = _sign_token("ticket", username, 60)
        ui.run_javascript(
            f'fetch("/api/session/establish?token={urllib.parse.quote(ticket)}", {{credentials: "same-origin"}});'
        )

    def clear_http_cookie():
        ui.run_javascript('fetch("/api/session/clear", {method: "POST", credentials: "same-origin"});')

    def toggle_theme(_e=None):
        state["dark"] = not state["dark"]
        app.storage.user["dark"] = state["dark"]
        mode = "dark" if state["dark"] else "light"
        ui.run_javascript(f'window.cbToggleThemeWave("{mode}");')

        def sync_after_wave():
            dark.value = state["dark"]
            if state["tab"] in ("dashboard", "labo"):
                hook = active_refresh_hooks.get(state["tab"])
                if callable(hook):
                    hook()
                dirty_tabs.discard(state["tab"])
            else:
                dirty_tabs.update(("dashboard", "labo"))

        ui.timer(0.34, sync_after_wave, once=True)

    def do_logout(_e=None):
        auth_u = state.get("auth_user")
        if auth_u and state.get("lab_id") is not None:
            log_activity(
                str(auth_u["username"]),
                "CONNEXION",
                "Déconnexion",
                f"Fin de session ({auth_u.get('role', 'chercheur')})",
                role=str(auth_u.get("role", "chercheur")),
                lab_id=int(state["lab_id"]),
            )
        state["auth_user"] = None
        state["username"] = ""
        state["lab_id"] = None
        state["lab_name"] = ""
        state["lab_role"] = ""
        state["tab"] = "recherche"
        app.storage.user["auth_username"] = ""
        app.storage.user["active_lab_id"] = None
        _redirect_home(clear_cookie=True, flash=("info", "Vous avez été déconnecté."))

    def enter_authenticated_area():
        auth_u = state.get("auth_user")
        if not auth_u:
            render_auth_portal()
            return
        uid = int(auth_u["id"])
        user_labs = get_user_labs(uid)
        if not user_labs:
            state["lab_id"] = None
            state["lab_name"] = ""
            state["lab_role"] = ""
            render_lab_onboarding()
            return

        saved_lab_raw = app.storage.user.get("active_lab_id")
        saved_lab_id: int | None = None
        try:
            if saved_lab_raw is not None:
                saved_lab_id = int(saved_lab_raw)
        except Exception:
            saved_lab_id = None

        active_lab = next((lb for lb in user_labs if int(lb["id"]) == saved_lab_id), user_labs[0])
        app.storage.user["active_lab_id"] = int(active_lab["id"])
        state["lab_id"] = int(active_lab["id"])
        state["lab_name"] = str(active_lab["name"])
        state["lab_role"] = str(active_lab["lab_role"])
        state["auth_user"] = {
            "id": uid,
            "username": str(auth_u["username"]),
            "role": str(active_lab["role"]),
            "lab_role": str(active_lab["lab_role"]),
            "warnings": int(active_lab.get("warnings") or 0),
            "warning_acknowledged": int(active_lab.get("warning_acknowledged", 1)),
            "is_root": str(active_lab["lab_role"]) == "owner",
        }
        render_main_app(user_labs, active_lab)

    # ------------------------------------------------------------------
    # PORTAIL DE CONNEXION & INSCRIPTION LIBRE
    # ------------------------------------------------------------------
    def render_auth_portal():
        page_root.clear()
        active_refresh_hooks.clear()
        dirty_tabs.clear()
        clear_http_cookie()
        auth_mode: dict[str, str] = {"view": "login"}

        with page_root:
            with ui.element("div").classes("auth-shell"):
                with ui.element("div").style("position:fixed;top:18px;right:24px;z-index:10;"):
                    with (
                        ui.element("button")
                        .classes("glass-btn icon-btn")
                        .props('id="theme-toggle" title="Changer de thème" aria-label="Changer de thème"')
                        .on("click", toggle_theme)
                    ):
                        safe_html(THEME_TOGGLE_SVGS)

                with ui.element("div").classes("auth-card"):
                    with ui.element("div").style("display:flex;flex-direction:column;align-items:center;text-align:center;"):
                        with ui.element("div").classes("cb-logo-wrap").style("margin-bottom:-4px;"):
                            safe_html(LOGO_SVG)
                        safe_html(
                            '<div class="section-kicker">MULTI-LABORATORY R&amp;D PLATFORM</div>'
                            '<h1 style="margin:6px 0 2px 0;font-size:1.82rem;font-weight:800;display:flex;align-items:center;gap:8px;">'
                            'ChemBase <span class="version-pill">v3.0</span></h1>'
                            '<p class="muted-small" style="margin:4px 0 0 0;">Espaces laboratoires isolés · Inventaire &amp; Cahier de paillasse</p>'
                        )

                    form_slot = ui.element("div")

                    def draw_auth_form():
                        form_slot.clear()
                        with form_slot:
                            if auth_mode["view"] in ("login", "register"):
                                with ui.element("div").classes("auth-tabs"):
                                    cls_in = "auth-tab active" if auth_mode["view"] == "login" else "auth-tab"
                                    cls_reg = "auth-tab active" if auth_mode["view"] == "register" else "auth-tab"
                                    with ui.element("button").classes(cls_in).on("click", lambda _e: (auth_mode.update(view="login"), draw_auth_form())):
                                        safe_html("Connexion")
                                    with ui.element("button").classes(cls_reg).on("click", lambda _e: (auth_mode.update(view="register"), draw_auth_form())):
                                        safe_html("Créer un compte")

                            if auth_mode["view"] == "login":
                                in_u = ui.input(label="Identifiant", placeholder="Votre identifiant").props("outlined dense autofocus").style("width:100%;margin-bottom:10px;")
                                in_p = ui.input(label="Mot de passe", password=True, password_toggle_button=True).props("outlined dense").style("width:100%;margin-bottom:16px;")

                                def do_login(_e=None):
                                    user, msg = authenticate_user_checked(str(in_u.value or ""), str(in_p.value or ""))
                                    if not user:
                                        ui.notify(msg, type="negative")
                                        return
                                    state["auth_user"] = user
                                    state["username"] = str(user["username"])
                                    state["tab"] = "recherche"
                                    app.storage.user["auth_username"] = str(user["username"])
                                    _redirect_home(
                                        establish_username=str(user["username"]),
                                        flash=("positive", f"Bienvenue {user['username']}."),
                                    )

                                in_p.on("keydown.enter", do_login)
                                with ui.element("button").classes("glass-btn glass-btn-accent").style("width:100%;padding:11px;font-size:0.9rem;").on("click", do_login):
                                    safe_html("Se connecter à ChemBase")

                                with ui.element("div").style("text-align:center;margin-top:14px;"):
                                    with ui.element("button").style("background:transparent;border:none;color:var(--cyan);font-size:0.80rem;cursor:pointer;").on(
                                        "click", lambda _e: (auth_mode.update(view="forgot"), draw_auth_form())
                                    ):
                                        safe_html("Mot de passe oublié ?")

                            elif auth_mode["view"] == "register":
                                safe_html(
                                    '<p class="muted-small" style="margin:0 0 12px 0;">'
                                    'Créez votre compte personnel, puis <strong>créez votre propre laboratoire</strong> '
                                    'ou <strong>rejoignez une équipe existante</strong> avec son code d\'invitation.'
                                    '</p>'
                                )
                                reg_u = ui.input(label="Choisir un identifiant *", placeholder="Ex : j.dupont").props("outlined dense autofocus").style("width:100%;margin-bottom:10px;")
                                reg_p = ui.input(label="Mot de passe (min. 6 caractères) *", password=True, password_toggle_button=True).props("outlined dense").style("width:100%;margin-bottom:10px;")
                                reg_p2 = ui.input(label="Confirmer le mot de passe *", password=True, password_toggle_button=True).props("outlined dense").style("width:100%;margin-bottom:16px;")

                                def do_register(_e=None):
                                    if str(reg_p.value or "") != str(reg_p2.value or ""):
                                        ui.notify("Les deux mots de passe ne correspondent pas.", type="warning")
                                        return
                                    ok, msg, new_user = register_user_account(
                                        str(reg_u.value or ""),
                                        str(reg_p.value or ""),
                                    )
                                    if not ok or not new_user:
                                        ui.notify(msg, type="negative")
                                        return
                                    app.storage.user["auth_username"] = str(new_user["username"])
                                    app.storage.user["active_lab_id"] = None
                                    _redirect_home(
                                        establish_username=str(new_user["username"]),
                                        flash=("positive", msg),
                                    )

                                reg_p2.on("keydown.enter", do_register)
                                with ui.element("button").classes("glass-btn glass-btn-accent").style("width:100%;padding:11px;font-size:0.9rem;").on("click", do_register):
                                    safe_html("Créer mon compte")

                            else:
                                safe_html(
                                    '<div style="margin-top:16px;">'
                                    '<div class="section-kicker">RÉCUPÉRATION D\'ACCÈS</div>'
                                    '<p class="muted-small" style="margin:6px 0 14px 0;">Indiquez votre identifiant : une demande de réinitialisation sera transmise au responsable de votre laboratoire.</p></div>'
                                )
                                in_f = ui.input(label="Votre identifiant").props("outlined dense autofocus").style("width:100%;margin-bottom:14px;")

                                def send_forgot(_e=None):
                                    ok, msg = request_password_reset(str(in_f.value or ""))
                                    ui.notify(msg, type="positive" if ok else "negative")
                                    if ok:
                                        auth_mode["view"] = "login"
                                        draw_auth_form()

                                in_f.on("keydown.enter", send_forgot)
                                with ui.element("button").classes("glass-btn glass-btn-accent").style("width:100%;padding:10px;").on("click", send_forgot):
                                    safe_html("Envoyer la demande")

                                with ui.element("div").style("text-align:center;margin-top:12px;"):
                                    with ui.element("button").style("background:transparent;border:none;color:var(--sub-txt);font-size:0.80rem;cursor:pointer;").on(
                                        "click", lambda _e: (auth_mode.update(view="login"), draw_auth_form())
                                    ):
                                        safe_html("← Retour à la connexion")

                    draw_auth_form()

        mode_now = "dark" if state["dark"] else "light"
        ui.timer(0.05, lambda: ui.run_javascript(f'window.cbApplyTheme("{mode_now}");'), once=True)

    # ------------------------------------------------------------------
    # ACCUEIL MULTI-LABOS (CRÉER OU REJOINDRE UN PREMIER LABORATOIRE)
    # ------------------------------------------------------------------
    def _build_create_join_cards(uid: int, on_lab_ready):
        with ui.element("div").classes("onboarding-grid"):
            with ui.element("div").classes("hud-card"):
                safe_html(
                    '<div class="section-kicker">NOUVEL ESPACE</div>'
                    '<h2 style="margin:4px 0 6px 0;">Créer un laboratoire</h2>'
                    '<p class="muted-small" style="margin:0 0 14px 0;">'
                    'Créez un espace privé et étanche pour votre équipe. Vous devenez automatiquement <strong>Fondateur</strong> avec un code d\'invitation unique.'
                    '</p>'
                )
                in_lab_name = ui.input(label="Nom du laboratoire *", placeholder="Ex : Labo Synthèse Organique").props("outlined dense").style("width:100%;margin-bottom:10px;")
                chk_seed = ui.checkbox("Pré-remplir avec 4 synthèses d'exemple", value=True).style("margin-bottom:14px;")

                def do_create_lab(_e=None):
                    ok, msg, new_lab = create_lab(str(in_lab_name.value or ""), uid, seed_starter_catalog=bool(chk_seed.value))
                    ui.notify(msg, type="positive" if ok else "negative")
                    if ok and new_lab:
                        on_lab_ready(int(new_lab["id"]))

                in_lab_name.on("keydown.enter", do_create_lab)
                with ui.element("button").classes("glass-btn glass-btn-accent").style("width:100%;padding:10px;").on("click", do_create_lab):
                    safe_html("Créer mon espace laboratoire")

            with ui.element("div").classes("hud-card"):
                safe_html(
                    '<div class="section-kicker">REJOINDRE UNE ÉQUIPE</div>'
                    '<h2 style="margin:4px 0 6px 0;">Rejoindre un laboratoire</h2>'
                    '<p class="muted-small" style="margin:0 0 14px 0;">'
                    'Saisissez le code d\'invitation communiqué par le responsable du laboratoire pour accéder immédiatement à son catalogue et ses stocks.'
                    '</p>'
                )
                in_code = ui.input(label="Code d'invitation *", placeholder="Ex : LAB-4821-KX").props("outlined dense").style("width:100%;margin-bottom:16px;")

                def do_join_lab(_e=None):
                    ok, msg, joined = join_lab_by_code(uid, str(in_code.value or ""))
                    ui.notify(msg, type="positive" if ok else "negative")
                    if ok and joined:
                        on_lab_ready(int(joined["id"]))

                in_code.on("keydown.enter", do_join_lab)
                with ui.element("button").classes("glass-btn").style("width:100%;padding:10px;").on("click", do_join_lab):
                    safe_html("Rejoindre ce laboratoire")

    def render_lab_onboarding():
        page_root.clear()
        active_refresh_hooks.clear()
        dirty_tabs.clear()
        auth_u = state.get("auth_user")
        if not auth_u:
            render_auth_portal()
            return
        uid = int(auth_u["id"])
        uname = str(auth_u["username"])
        sync_http_cookie(uname)

        def on_ready(new_lab_id: int):
            app.storage.user["active_lab_id"] = int(new_lab_id)
            _redirect_home()

        with page_root:
            with ui.element("div").classes("auth-shell"):
                with ui.element("div").style("position:fixed;top:18px;right:24px;z-index:10;display:flex;align-items:center;gap:8px;"):
                    safe_html(f'<span class="status-pill"><span class="status-dot status-ok"></span><span>{html.escape(uname)}</span></span>')
                    with ui.element("button").classes("glass-btn").style("padding:7px 11px;font-size:0.76rem;").on("click", do_logout):
                        safe_html("Sortir")
                    with (
                        ui.element("button")
                        .classes("glass-btn icon-btn")
                        .props('id="theme-toggle" title="Changer de thème" aria-label="Changer de thème"')
                        .on("click", toggle_theme)
                    ):
                        safe_html(THEME_TOGGLE_SVGS)

                with ui.element("div").classes("onboarding-shell"):
                    with ui.element("div").style("text-align:center;"):
                        with ui.element("div").classes("cb-logo-wrap").style("margin-bottom:-4px;"):
                            safe_html(LOGO_SVG)
                        safe_html(
                            f'<div class="section-kicker">BIENVENUE, {html.escape(uname.upper())}</div>'
                            '<h1 style="margin:6px 0 6px 0;font-size:1.85rem;font-weight:800;">Choisissez votre espace laboratoire</h1>'
                            '<p class="muted-text">Vous n\'êtes encore rattaché à aucun laboratoire. Créez le vôtre en 10 secondes ou rejoignez une équipe.</p>'
                        )

                    _build_create_join_cards(uid, on_ready)

        mode_now = "dark" if state["dark"] else "light"
        ui.timer(0.05, lambda: ui.run_javascript(f'window.cbApplyTheme("{mode_now}");'), once=True)

    # ------------------------------------------------------------------
    # APPLICATION PRINCIPALE : SIDEBAR RÉTRACTABLE + TOPBAR FIXE COMPACTE
    # ------------------------------------------------------------------
    def render_main_app(user_labs: list[dict[str, Any]], active_lab: dict[str, Any]):
        page_root.clear()
        active_refresh_hooks.clear()
        dirty_tabs.clear()

        auth_user = state.get("auth_user")
        if not auth_user:
            render_auth_portal()
            return

        uid = int(auth_user["id"])
        uname = str(auth_user["username"])
        cur_lab_id = int(active_lab["id"])
        cur_lab_name = str(active_lab["name"])
        lab_role = str(active_lab["lab_role"])
        role = str(auth_user.get("role", "chercheur"))
        is_admin = lab_role in ("owner", "admin")
        is_super = lab_role == "owner"
        is_root = lab_role == "owner"
        is_readonly = lab_role == "viewer"

        sync_http_cookie(uname)

        tab_buttons: dict[str, Any] = {}
        tab_panels: dict[str, Any] = {}
        labo_bridge: dict[str, Any] = {"select": None}

        with page_root:
            # Modale Mon Compte
            account_dialog = ui.dialog().props('transition-show="fade" transition-hide="fade"')
            with account_dialog:
                account_body = ui.element("div").classes("cb-inspector-card").style("width:min(460px, 92vw) !important;")

            # Modale Créer / Rejoindre un autre laboratoire
            lab_mgr_dialog = ui.dialog().props('transition-show="fade" transition-hide="fade"')
            with lab_mgr_dialog:
                lab_mgr_body = ui.element("div").classes("cb-modal-card").style("width:min(820px, 94vw) !important;")

            def open_lab_manager_modal(_e=None):
                lab_mgr_body.clear()
                with lab_mgr_body:
                    with ui.element("div").classes("modal-head"):
                        with ui.element("div"):
                            safe_html('<div class="section-kicker">MULTI-LABORATOIRES</div>')
                            safe_html('<h2 style="margin:4px 0 0 0;font-size:1.3rem;">Créer ou rejoindre un autre laboratoire</h2>')
                        with ui.element("button").classes("glass-btn").on("click", lambda _ev: lab_mgr_dialog.close()):
                            safe_html("Fermer ✕")

                    def _on_new_lab(new_id: int):
                        app.storage.user["active_lab_id"] = int(new_id)
                        _redirect_home()

                    _build_create_join_cards(uid, _on_new_lab)
                lab_mgr_dialog.open()

            def switch_lab(target_lab_id: int):
                if int(target_lab_id) == cur_lab_id:
                    return
                app.storage.user["active_lab_id"] = int(target_lab_id)
                _redirect_home()

            def open_account_modal(_e=None):
                account_body.clear()
                with account_body:
                    with ui.element("div").classes("modal-head"):
                        with ui.element("div"):
                            safe_html('<div class="section-kicker">ESPACE PERSONNEL · SÉCURITÉ</div>')
                            role_lbl = LAB_ROLE_LABELS.get(lab_role, role)
                            root_b = ' <span class="root-badge">FONDATEUR</span>' if is_root else ""
                            safe_html(f'<h2 style="margin:4px 0 4px 0;font-size:1.25rem;">{html.escape(uname)}{root_b}</h2>')
                            safe_html(
                                f'<span class="mono-tag">{html.escape(role_lbl.upper())}</span> '
                                f'<span class="muted-small">· {html.escape(cur_lab_name)}</span>'
                            )
                        with ui.element("button").classes("glass-btn").on("click", lambda _ev: account_dialog.close()):
                            safe_html("Fermer ✕")

                    safe_html('<div class="detail-title" style="margin-bottom:8px;">Modifier mon mot de passe</div>')
                    p_old = ui.input(label="Mot de passe actuel *", password=True, password_toggle_button=True).props("outlined dense").style("width:100%;margin-bottom:10px;")
                    p_new = ui.input(label="Nouveau mot de passe (min. 6 car.) *", password=True, password_toggle_button=True).props("outlined dense").style("width:100%;margin-bottom:10px;")
                    p_new2 = ui.input(label="Confirmer le nouveau mot de passe *", password=True, password_toggle_button=True).props("outlined dense").style("width:100%;margin-bottom:14px;")

                    def do_change_pwd(_ev=None):
                        if str(p_new.value or "") != str(p_new2.value or ""):
                            ui.notify("Les deux nouveaux mots de passe ne correspondent pas.", type="warning")
                            return
                        ok, msg = change_own_password(uid, str(p_old.value or ""), str(p_new.value or ""), lab_id=cur_lab_id)
                        ui.notify(msg, type="positive" if ok else "negative")
                        if ok:
                            account_dialog.close()

                    with ui.element("div").style("display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:6px;"):
                        with ui.element("button").classes("glass-btn glass-btn-danger").on("click", lambda _ev: (account_dialog.close(), do_logout())):
                            safe_html("Déconnexion")
                        with ui.element("button").classes("glass-btn glass-btn-accent").on("click", do_change_pwd):
                            safe_html("Enregistrer")

                account_dialog.open()

            spotlight_dialog = ui.dialog().props('transition-show="fade" transition-hide="fade"')
            with spotlight_dialog:
                with ui.element("div").classes("cb-spotlight-card"):
                    safe_html(
                        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">'
                        '<span class="section-kicker">RECHERCHE RAPIDE · CTRL + K</span>'
                        '<span class="muted-small" style="font-family:\'JetBrains Mono\',monospace;">↑ ↓ naviguer · ↵ ouvrir · Échap fermer</span></div>'
                    )
                    spot_input = ui.input(
                        placeholder="Taper une molécule, un CAS, un réactif en stock ou un onglet..."
                    ).props("outlined dense clearable autofocus").style("width:100%;margin-bottom:12px;")
                    spot_results = ui.element("div").props('id="spotlight-results"').style("max-height:360px;overflow-y:auto;")

            # Fond sombre mobile lorsqu'on ouvre la sidebar
            ui.element("div").classes("cb-sb-backdrop").on("click", lambda _e: ui.run_javascript("window.cbCloseMobileNav();"))

            topbar_title_slot: Any = None

            def update_topbar_title(tab_key: str):
                if topbar_title_slot is None:
                    return
                t_title, t_sub = TAB_META.get(tab_key, ("ChemBase", ""))
                topbar_title_slot.clear()
                with topbar_title_slot:
                    safe_html(
                        f'<div style="display:flex;align-items:baseline;gap:10px;min-width:0;">'
                        f'<h1 class="cb-topbar-title">{html.escape(t_title)}</h1>'
                        f'<span class="cb-topbar-sub">{html.escape(t_sub)}</span>'
                        f'</div>'
                    )

            def switch_tab(tab_key: str):
                if tab_key == "admin" and not is_admin:
                    return
                if tab_key == "proposition" and is_readonly:
                    return
                if state["tab"] == tab_key:
                    ui.run_javascript("window.cbCloseMobileNav();")
                    return
                state["tab"] = tab_key

                for key, btn in tab_buttons.items():
                    btn.classes(add="active") if key == tab_key else btn.classes(remove="active")

                for key, panel in tab_panels.items():
                    panel.classes(add="active") if key == tab_key else panel.classes(remove="active")

                update_topbar_title(tab_key)

                if tab_key in dirty_tabs:
                    dirty_tabs.discard(tab_key)
                    hook = active_refresh_hooks.get(tab_key)
                    if callable(hook):
                        hook()

                ui.run_javascript("window.cbCloseMobileNav();")

            with ui.element("div").classes("app-layout"):
                # --- SIDEBAR GAUCHE RÉTRACTABLE ---
                with ui.element("aside").classes("cb-sidebar"):
                    with ui.element("div").classes("sb-brand").props('title="Retour au Catalogue"').on("click", lambda _e: switch_tab("recherche")):
                        with ui.element("div").classes("sb-logo"):
                            safe_html(LOGO_SVG)
                        safe_html('<div class="sb-brand-title sb-hide"><span>ChemBase</span><span class="version-pill">v3.0</span></div>')

                    with ui.element("div").classes("sb-lab-zone"):
                        with ui.element("button").classes("sb-lab-btn").props(f'title="Laboratoire actif : {html.escape(cur_lab_name)}"'):
                            safe_html(
                                f'<span style="display:inline-flex;align-items:center;gap:8px;min-width:0;">'
                                f'<span class="status-dot status-ok"></span>'
                                f'<span class="sb-lab-name sb-hide">{html.escape(cur_lab_name)}</span>'
                                f'</span>'
                                f'<span class="muted-small sb-hide">▾</span>'
                            )
                            with ui.menu():
                                for lb in user_labs:
                                    lb_id = int(lb["id"])
                                    mark = "✓ " if lb_id == cur_lab_id else ""
                                    r_txt = LAB_ROLE_LABELS.get(str(lb["lab_role"]), str(lb["lab_role"]))
                                    ui.menu_item(
                                        f"{mark}{lb['name']} ({r_txt})",
                                        on_click=lambda _e, target=lb_id: switch_lab(target),
                                    )
                                ui.separator()
                                ui.menu_item("+ Créer ou rejoindre un laboratoire", on_click=open_lab_manager_modal)

                    nav_slot = ui.element("nav").classes("sb-nav")
                    status_slot = ui.element("div").classes("sb-footer")

                # --- COLONNE PRINCIPALE + TOPBAR FIXE ---
                with ui.element("div").classes("cb-main-wrap"):
                    with ui.element("header").classes("cb-topbar"):
                        with ui.element("div").classes("cb-topbar-left"):
                            with (
                                ui.element("button")
                                .classes("glass-btn icon-btn cb-mobile-btn")
                                .props('title="Ouvrir le menu" aria-label="Menu"')
                                .on("click", lambda _e: ui.run_javascript("window.cbToggleMobileNav();"))
                            ):
                                safe_html(NAV_ICONS["menu"])

                            with (
                                ui.element("button")
                                .classes("glass-btn icon-btn cb-desktop-collapse")
                                .props('title="Réduire / Agrandir la barre latérale" aria-label="Barre latérale"')
                                .on("click", lambda _e: ui.run_javascript("window.cbToggleSidebar();"))
                            ):
                                safe_html(NAV_ICONS["sidebar"])

                            topbar_title_slot = ui.element("div").style("min-width:0;")

                        with ui.element("div").classes("cb-topbar-right"):
                            with (
                                ui.element("button")
                                .classes("glass-btn")
                                .props('id="spotlight-trigger" title="Recherche rapide (Ctrl + K)"')
                                .style("padding:6px 11px;")
                            ) as spot_trigger:
                                safe_html(
                                    f'<span style="width:15px;height:15px;display:inline-flex;opacity:0.8;">{NAV_ICONS["search"]}</span>'
                                    '<span class="spot-label-txt">Rechercher</span>'
                                    '<span class="kbd-hint">Ctrl K</span>'
                                )

                            with (
                                ui.element("button")
                                .classes("user-pill")
                                .props('title="Mon compte & Mot de passe"')
                                .on("click", open_account_modal)
                            ):
                                role_disp = LAB_ROLE_LABELS.get(lab_role, role).upper()
                                r_badge = (
                                    '<span class="root-badge user-role-hide">FONDATEUR</span>'
                                    if is_root
                                    else f'<span class="mono-tag user-role-hide">{html.escape(role_disp)}</span>'
                                )
                                safe_html(f'<span class="status-dot status-ok"></span><span>{html.escape(uname)}</span>{r_badge}')

                            with (
                                ui.element("button")
                                .classes("glass-btn")
                                .props('title="Se déconnecter"')
                                .style("padding:6px 10px;font-size:0.76rem;")
                                .on("click", do_logout)
                            ):
                                safe_html("Sortir")

                            with (
                                ui.element("button")
                                .classes("glass-btn icon-btn")
                                .props('id="theme-toggle" title="Changer de thème" aria-label="Changer de thème"')
                                .on("click", toggle_theme)
                            ):
                                safe_html(THEME_TOGGLE_SVGS)

                    def refresh_chrome():
                        for k in tab_panels:
                            if k != state["tab"]:
                                dirty_tabs.add(k)

                        st = read_db_status(lab_id=cur_lab_id)
                        dot_cls = "status-ok" if st["connected"] else "status-err"
                        st_txt = (
                            f"{st['engine']} · {st['molecules']} fiches"
                            if st["connected"]
                            else "DB introuvable"
                        )
                        status_slot.clear()
                        with status_slot:
                            safe_html(
                                f'<div class="status-pill" title="{html.escape(st_txt)}" style="width:100%;justify-content:flex-start;">'
                                f'<span class="status-dot {dot_cls}"></span>'
                                f'<span class="sb-hide" style="overflow:hidden;text-overflow:ellipsis;">{html.escape(st_txt)}</span>'
                                f'</div>'
                            )

                        admin_notifs = st["pending"] + st["alerts"] + (st["resets"] if is_super else 0)
                        main_nav = [
                            ("recherche", "Catalogue", 0),
                            ("stocks", "Inventaire", st["low_stock"]),
                            ("labo", "Cahier de Labo", 0),
                            ("dashboard", "Analytique", 0),
                        ]
                        manage_nav: list[tuple[str, str, int]] = []
                        if not is_readonly:
                            manage_nav.append(("proposition", "Nouvelle Fiche", 0))
                        if is_admin:
                            manage_nav.append(("admin", "Administration", admin_notifs))

                        tab_buttons.clear()
                        nav_slot.clear()
                        with nav_slot:
                            safe_html('<div class="sb-section-lbl sb-hide">ESPACE LABO</div>')
                            for key, label, badge_count in main_nav:
                                cls = "sb-item active" if key == state["tab"] else "sb-item"
                                badge_html = f'<span class="tab-badge">{badge_count}</span>' if badge_count > 0 else ""
                                icon_svg = NAV_ICONS.get(key, "")
                                with (
                                    ui.element("button")
                                    .classes(cls)
                                    .props(f'title="{html.escape(label)}"')
                                    .on("click", lambda _e, k=key: switch_tab(k))
                                ) as btn:
                                    safe_html(f'{icon_svg}<span class="sb-item-lbl sb-hide">{html.escape(label)}</span>{badge_html}')
                                tab_buttons[key] = btn

                            if manage_nav:
                                safe_html('<div class="sb-section-lbl sb-hide" style="margin-top:8px;">GESTION</div>')
                                for key, label, badge_count in manage_nav:
                                    cls = "sb-item active" if key == state["tab"] else "sb-item"
                                    badge_html = f'<span class="tab-badge">{badge_count}</span>' if badge_count > 0 else ""
                                    icon_svg = NAV_ICONS.get(key, "")
                                    with (
                                        ui.element("button")
                                        .classes(cls)
                                        .props(f'title="{html.escape(label)}"')
                                        .on("click", lambda _e, k=key: switch_tab(k))
                                    ) as btn:
                                        safe_html(f'{icon_svg}<span class="sb-item-lbl sb-hide">{html.escape(label)}</span>{badge_html}')
                                    tab_buttons[key] = btn

                    def launch_in_labo(prod_name: str):
                        switch_tab("labo")
                        if callable(labo_bridge["select"]):
                            labo_bridge["select"](prod_name)
                        ui.notify(f"« {prod_name} » chargé dans le calculateur de paillasse.", type="info")

                    render_catalog_tab, render_proposal_tab, open_fiche_fn, trigger_prefill = build_catalog_and_proposal_views(
                        state,
                        on_data_changed=refresh_chrome,
                        on_launch_in_labo=launch_in_labo,
                    )
                    render_stocks_tab, focus_stock_search = build_stocks_view(state, on_data_changed=refresh_chrome)
                    render_labo_tab, select_in_labo = build_labo_view(state, on_data_changed=refresh_chrome)
                    labo_bridge["select"] = select_in_labo
                    render_analytics_tab, render_admin_tab = build_analytics_and_admin_views(
                        state, on_data_changed=refresh_chrome
                    )

                    nav_targets = [
                        ("recherche", "Onglet · Catalogue & Synthèses"),
                        ("stocks", "Onglet · Inventaire & Commandes"),
                        ("labo", "Onglet · Cahier de Laboratoire"),
                        ("dashboard", "Onglet · Analytique"),
                    ]
                    if not is_readonly:
                        nav_targets.append(("proposition", "Onglet · Nouvelle Fiche"))
                    if is_admin:
                        nav_targets.append(("admin", "Onglet · Administration"))

                    def render_spotlight_items():
                        q = clean_val(spot_input.value).lower()
                        mols = get_all_syntheses(lab_id=cur_lab_id)
                        invs = get_all_inventory(lab_id=cur_lab_id)

                        spot_results.clear()
                        with spot_results:
                            found = 0
                            for r in mols:
                                prod = clean_val(r.get("Produit final"))
                                cas = clean_val(r.get("Numéro CAS"))
                                if not q or q in prod.lower() or q in cas.lower():
                                    async def open_from_spot(_e=None, row=r):
                                        spotlight_dialog.close()
                                        switch_tab("recherche")
                                        await open_fiche_fn(row)

                                    with ui.element("button").classes("spotlight-item").on("click", open_from_spot):
                                        safe_html(f'<span><strong>{html.escape(prod)}</strong> <span class="muted-small">CAS {html.escape(cas or "N/A")}</span></span><span class="mono-tag">FICHE</span>')
                                    found += 1
                                    if found >= 5:
                                        break

                            inv_hits = 0
                            for it in invs:
                                sub = clean_val(it.get("nom_substance"))
                                loc = clean_val(it.get("emplacement"))
                                if q and (q in sub.lower() or q in loc.lower()):
                                    def jump_stock(_e=None, name=sub):
                                        spotlight_dialog.close()
                                        switch_tab("stocks")
                                        focus_stock_search(name)

                                    with ui.element("button").classes("spotlight-item").on("click", jump_stock):
                                        safe_html(f'<span><strong>{html.escape(sub)}</strong> <span class="muted-small">{it["quantite"]:g} {html.escape(clean_val(it.get("unite")))} · {html.escape(loc)}</span></span><span class="yield-tag">STOCK</span>')
                                    inv_hits += 1
                                    found += 1
                                    if inv_hits >= 4:
                                        break

                            for key, lbl in nav_targets:
                                if not q or q in lbl.lower():
                                    def jump_tab(_e=None, k=key):
                                        spotlight_dialog.close()
                                        switch_tab(k)

                                    with ui.element("button").classes("spotlight-item").on("click", jump_tab):
                                        safe_html(f'<span>{html.escape(lbl)}</span><span class="muted-small">Aller ➔</span>')
                                    found += 1

                            if found == 0:
                                safe_html('<p class="muted-small" style="padding:8px;">Aucun résultat correspondant.</p>')

                        ui.run_javascript("setTimeout(() => window.cbSpotResetSelection && window.cbSpotResetSelection(), 20);")

                    def open_spotlight(_e=None):
                        spot_input.value = ""
                        render_spotlight_items()
                        spotlight_dialog.open()

                    spot_trigger.on("click", open_spotlight)
                    spot_input.on_value_change(lambda _e: render_spotlight_items())

                    with ui.element("div").classes("cb-content"):
                        with ui.element("main").classes("main-content"):
                            with ui.element("section").classes("tab-panel active") as p_rec:
                                active_refresh_hooks["recherche"] = render_catalog_tab()
                            tab_panels["recherche"] = p_rec

                            with ui.element("section").classes("tab-panel") as p_sto:
                                active_refresh_hooks["stocks"] = render_stocks_tab()
                            tab_panels["stocks"] = p_sto

                            with ui.element("section").classes("tab-panel") as p_labo:
                                active_refresh_hooks["labo"] = render_labo_tab()
                            tab_panels["labo"] = p_labo

                            with ui.element("section").classes("tab-panel") as p_ana:
                                active_refresh_hooks["dashboard"] = render_analytics_tab()
                            tab_panels["dashboard"] = p_ana

                            if not is_readonly:
                                with ui.element("section").classes("tab-panel") as p_prop:
                                    render_proposal_tab()
                                tab_panels["proposition"] = p_prop

                            if is_admin:
                                with ui.element("section").classes("tab-panel") as p_adm:
                                    active_refresh_hooks["admin"] = render_admin_tab()
                                tab_panels["admin"] = p_adm

                        safe_html(
                            f"""
                            <footer class="app-footer">
                              <span>CHEMBASE R&amp;D PLATFORM · ESPACE : {html.escape(cur_lab_name.upper())}</span>
                              <span>MULTI-LABORATOIRES · TRAÇABILITÉ &amp; API SÉCURISÉE</span>
                            </footer>
                            """
                        )

                    update_topbar_title(state["tab"])
                    refresh_chrome()
                    dirty_tabs.clear()

                    if any(pending_prefill.values()) and not is_readonly:
                        c_p, n_p, s_p = pending_prefill["cas"], pending_prefill["name"], pending_prefill["smiles"]
                        pending_prefill.update(cas="", name="", smiles="")
                        switch_tab("proposition")
                        trigger_prefill(c_p, n_p, s_p)
                        ui.notify("Molécule reçue depuis un module externe et pré-remplie.", type="info")

        mode_now = "dark" if state["dark"] else "light"
        ui.timer(0.05, lambda: ui.run_javascript(f'window.cbApplyTheme("{mode_now}");'), once=True)

    if state["auth_user"]:
        enter_authenticated_area()
    else:
        render_auth_portal()


if __name__ in {"__main__", "__mp_main__"}:
    port = int(os.environ.get("PORT", "8080"))
    ui.run(
        host="0.0.0.0",
        port=port,
        title="ChemBase — Multi-Laboratoires R&D, Cahier & Stocks",
        favicon=find_favicon(),
        dark=True,
        storage_secret=STORAGE_SECRET,
        reload=not IS_RENDER,
        uvicorn_reload_excludes=".*, *.sqlite, *.sqlite-*, *.bak, .py[cod], .sw.*, ~*",
        show=not IS_RENDER,
    )