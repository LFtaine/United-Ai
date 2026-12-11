import hashlib, os, subprocess, sys, tempfile
import httpx

REPO = "LFtaine/United-Ai"
PREFIX = f"https://github.com/{REPO}/releases/download/"

def current_build():
    try:
        from ._build import BUILD  # written by the CI at build time
        return int(BUILD)
    except Exception:
        return 0

def check(get=httpx.get):
    cur = current_build()
    try:
        r = get(f"https://api.github.com/repos/{REPO}/releases/latest",
                headers={"Accept": "application/vnd.github+json"}, timeout=15, follow_redirects=True)
    except httpx.HTTPError:
        return {"current": cur, "error": "Impossible de joindre GitHub (connexion internet ?)."}
    if r.status_code == 404:
        return {"current": cur, "error": "Dépôt introuvable ou privé : il doit être public pour les mises à jour automatiques."}
    if r.status_code != 200:
        return {"current": cur, "error": f"GitHub a répondu {r.status_code}."}
    j = r.json()
    try:
        latest = int(str(j["tag_name"]).split("-")[-1])
    except (KeyError, ValueError):
        return {"current": cur, "error": "Numéro de version distant illisible."}
    asset = next((a for a in j.get("assets", []) if a["name"] == "UnifiedAI-Setup.exe"), None)
    if not asset:
        return {"current": cur, "latest": latest, "available": False, "error": "Installateur absent de cette version."}
    return {"current": cur, "latest": latest, "available": latest > cur, "url": asset["browser_download_url"],
            "size": asset["size"], "digest": asset.get("digest")}

def fetch_installer(info, dest_dir=None, get=httpx.get):
    url = info.get("url", "")
    if not url.startswith(PREFIX):
        raise ValueError("Adresse de mise à jour non autorisée.")
    r = get(url, follow_redirects=True, timeout=300)
    if r.status_code != 200:
        raise ValueError(f"Téléchargement refusé ({r.status_code}).")
    data = r.content
    if len(data) < 1_000_000 or data[:2] != b"MZ":
        raise ValueError("Fichier téléchargé invalide.")
    d = info.get("digest") or ""
    if d.startswith("sha256:") and hashlib.sha256(data).hexdigest() != d[7:]:
        raise ValueError("Empreinte SHA-256 incorrecte : fichier rejeté.")
    path = os.path.join(dest_dir or tempfile.mkdtemp(prefix="unifiedai-update-"), "UnifiedAI-Setup.exe")
    with open(path, "wb") as f:
        f.write(data)
    return path

def launch_installer(path, popen=subprocess.Popen):
    """Detached: wait ~3 s so the app can exit, then run the installer silently (it relaunches the app)."""
    flags = 0x00000008 | 0x00000200 | 0x08000000 if sys.platform == "win32" else 0  # DETACHED|NEW_GROUP|NO_WINDOW
    popen(f'cmd /c ping -n 4 127.0.0.1 >nul & "{path}" /SILENT /NORESTART', shell=True, creationflags=flags, close_fds=True)
