"""Hosting-platform and web-framework detection.

Standard library only, so the exact same file can run inside the DirectAdmin plugin
(``directadmin-plugin/netbox_discovery/lib/frameworks.py`` is a copy, kept in sync by a test).

Nothing here executes code from the scanned sites: versions are read from well-known
files with a size cap, and a site's PHP is never run.
"""
import json, os, re, shutil, subprocess
from pathlib import Path

DA_ROOT = Path("/usr/local/directadmin")
MAX_READ = 512 * 1024
MAX_FINDINGS = 5000

def _run(args, timeout=10):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
        return p.stdout.strip() if p.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""

def _read(path):
    try:
        with open(path, "rb") as fh:
            return fh.read(MAX_READ).decode("utf-8", "replace")
    except OSError:
        return ""

def _first(pattern, text):
    m = re.search(pattern, text, re.M)
    return m.group(1) if m else ""

def _composer_version(root, *packages):
    """Version of the first matching package in composer.lock (falls back to composer.json)."""
    lock = _read(root / "composer.lock")
    if lock:
        try:
            data = json.loads(lock)
            for entry in data.get("packages", []) + data.get("packages-dev", []):
                if entry.get("name") in packages:
                    return str(entry.get("version", "")).lstrip("v")
        except (json.JSONDecodeError, AttributeError):
            pass
    return ""

def _has_dep(root, *packages):
    text = _read(root / "composer.json")
    return any(f'"{p}"' in text for p in packages)

# --- one detector per framework: (name, function(root) -> version string | None) -----------
def _wordpress(root):
    v = _read(root / "wp-includes" / "version.php")
    return _first(r"\$wp_version\s*=\s*'([^']+)'", v) if v else None

def _drupal(root):
    v = _read(root / "core" / "lib" / "Drupal.php")
    if v: return _first(r"const VERSION\s*=\s*'([^']+)'", v)
    v = _read(root / "includes" / "bootstrap.inc")  # Drupal 7
    return _first(r"define\('VERSION',\s*'([^']+)'", v) if v else None

def _joomla(root):
    for rel in ("libraries/src/Version.php", "libraries/cms/version/version.php", "includes/version.php"):
        v = _read(root / rel)
        if v:
            major = _first(r"MAJOR_VERSION\s*=\s*(\d+)", v); minor = _first(r"MINOR_VERSION\s*=\s*(\d+)", v)
            patch = _first(r"PATCH_VERSION\s*=\s*(\d+)", v)
            if major: return ".".join(x for x in (major, minor, patch) if x)
            rel_ = _first(r"\$RELEASE\s*=\s*'([^']+)'", v); dev = _first(r"\$DEV_LEVEL\s*=\s*'([^']+)'", v)
            return f"{rel_}.{dev}" if rel_ else ""
    return None

def _magento(root):
    if not (root / "app" / "etc" / "env.php").exists(): return None
    if (root / "bin" / "magento").exists() or _has_dep(root, "magento/product-community-edition", "magento/magento2-base"):
        return _composer_version(root, "magento/product-community-edition", "magento/magento2-base")
    return None

def _prestashop(root):
    v = _read(root / "config" / "autoload.php") + _read(root / "app" / "AppKernel.php")
    if "_PS_VERSION_" in v or (root / "app" / "AppKernel.php").exists() and "PrestaShop" in v:
        return _first(r"const VERSION\s*=\s*'([^']+)'", v)
    return None

def _laravel(root):
    if (root / "artisan").exists() and _has_dep(root, "laravel/framework"):
        return _composer_version(root, "laravel/framework")
    return None

def _symfony(root):
    if (root / "bin" / "console").exists() and _has_dep(root, "symfony/framework-bundle", "symfony/symfony", "symfony/flex"):
        return _composer_version(root, "symfony/framework-bundle", "symfony/symfony", "symfony/http-kernel")
    return None

def _codeigniter(root):
    if (root / "spark").exists() and _has_dep(root, "codeigniter4/framework"):
        return _composer_version(root, "codeigniter4/framework")
    v = _read(root / "system" / "core" / "CodeIgniter.php")  # CodeIgniter 3
    return _first(r"define\('CI_VERSION',\s*'([^']+)'", v) if v else None

def _yii(root):
    return _composer_version(root, "yiisoft/yii2", "yiisoft/yii2-app-basic") if _has_dep(root, "yiisoft/yii2") else None

def _craft(root):
    return _composer_version(root, "craftcms/cms") if _has_dep(root, "craftcms/cms") else None

def _django(root):
    if (root / "manage.py").exists() and "DJANGO_SETTINGS_MODULE" in _read(root / "manage.py"):
        req = _read(root / "requirements.txt")
        return _first(r"(?im)^django==([\w.]+)", req)
    return None

def _nodejs(root):
    pkg = _read(root / "package.json")
    if not pkg: return None
    try: data = json.loads(pkg)
    except json.JSONDecodeError: return None
    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    for dep, label in (("next", "Next.js"), ("nuxt", "Nuxt"), ("@nestjs/core", "NestJS"), ("express", "Express")):
        if dep in deps: return (label, str(deps[dep]).lstrip("^~"))
    return None

DETECTORS = [("WordPress", _wordpress), ("Drupal", _drupal), ("Joomla", _joomla), ("Magento", _magento),
             ("PrestaShop", _prestashop), ("Laravel", _laravel), ("Symfony", _symfony),
             ("CodeIgniter", _codeigniter), ("Yii", _yii), ("Craft CMS", _craft), ("Django", _django)]

def detect_framework(root):
    """Return a list of (framework, version) found directly in ``root`` (usually one)."""
    root = Path(root)
    found = []
    for name, fn in DETECTORS:
        try: version = fn(root)
        except OSError: version = None
        if version is not None: found.append((name, version))
    try: node = _nodejs(root)
    except OSError: node = None
    if node: found.append(node)
    return found

# --- hosting platform detection ------------------------------------------------------------
def _unit_active(unit):
    if not shutil.which("systemctl"): return None
    return _run(["systemctl", "is-active", unit]) == "active"

def detect_platforms():
    """Detect DirectAdmin, Docker and Podman. Each entry: name, version, status, source, metadata."""
    out = []
    da_bin = DA_ROOT / "directadmin"
    if da_bin.exists() or (DA_ROOT / "conf" / "directadmin.conf").exists():
        raw = _run([str(da_bin), "v"]) if da_bin.exists() else ""
        version = _first(r"(\d+\.\d+\.\d+)", raw)
        active = _unit_active("directadmin")
        out.append({"name": "DirectAdmin", "version": version, "source": "directadmin",
                    "status": "running" if active else ("stopped" if active is False else "installed"),
                    "metadata": {"path": str(DA_ROOT)}})
    for engine in ("docker", "podman"):
        exe = shutil.which(engine)
        if not exe: continue
        version = _first(r"(\d+\.\d+(?:\.\d+)?)", _run([engine, "--version"]))
        active = _unit_active(engine) if engine == "docker" else None  # podman is daemonless
        out.append({"name": engine.title(), "version": version, "source": engine,
                    "status": "running" if active else ("stopped" if active is False else "installed"),
                    "metadata": {"binary": exe, "daemonless": engine == "podman"}})
    return out

# --- DirectAdmin-aware site scanning -------------------------------------------------------
def _subdirs(path):
    try:
        return sorted(p for p in Path(path).iterdir() if p.is_dir() and not p.name.startswith("."))
    except OSError:
        return []

def directadmin_site_roots(home_base="/home", users=None):
    """Yield (user, domain, root_dir) for every plausible web root of every DirectAdmin user."""
    for home in _subdirs(home_base):
        user = home.name
        if users is not None and user not in users: continue
        for domain_dir in _subdirs(home / "domains"):
            if domain_dir.name == "default" or domain_dir.is_symlink(): continue
            seen = set()
            candidates = [domain_dir / "public_html", domain_dir / "private_html"]
            # project folders next to public_html (Laravel/Symfony keep public_html -> project/public)
            candidates += [d for d in _subdirs(domain_dir) if d.name not in ("public_html", "private_html", "logs", "stats")]
            for base in list(candidates):
                if base.name in ("public_html", "private_html"):
                    candidates += _subdirs(base)  # one level of sub-sites, e.g. public_html/blog
            for cand in candidates:
                try: real = cand.resolve()
                except OSError: continue
                if real in seen or not real.is_dir(): continue
                seen.add(real)
                yield user, domain_dir.name, cand
                if real.name == "public": yield user, domain_dir.name, real.parent  # symlinked project

def scan_directadmin(home_base="/home", users=None, limit=MAX_FINDINGS):
    """Scan DirectAdmin user domains for frameworks. Returns inventory items."""
    items, seen_paths = [], set()
    for user, domain, root in directadmin_site_roots(home_base, users):
        try: real = str(root.resolve())
        except OSError: continue
        if real in seen_paths: continue
        for framework, version in detect_framework(root):
            seen_paths.add(real)
            rel = os.path.relpath(real, f"{home_base}/{user}/domains/{domain}") if real.startswith(f"{home_base}/{user}/domains/{domain}") else real
            items.append({"name": f"{framework} @ {user}/{domain}" + ("" if rel in ("public_html", "private_html", ".") else f" [{rel}]"),
                          "version": version, "category": "framework", "source": "directadmin", "status": "installed",
                          "metadata": {"framework": framework, "da_user": user, "domain": domain, "path": real}})
            if len(items) >= limit: return items
    return items

def scan_paths(paths, depth=2, limit=MAX_FINDINGS):
    """Generic (non-DirectAdmin) scan of extra directories, e.g. /var/www."""
    items = []
    def walk(d, level):
        if len(items) >= limit: return
        for framework, version in detect_framework(d):
            items.append({"name": f"{framework} @ {d}", "version": version, "category": "framework", "source": "filesystem",
                          "status": "installed", "metadata": {"framework": framework, "path": str(d)}})
        if level < depth:
            for sub in _subdirs(d):
                if sub.name in ("node_modules", "vendor", "cache", "storage", "wp-content"): continue
                walk(sub, level + 1)
    for p in paths:
        if Path(p).is_dir(): walk(Path(p), 0)
    return items

def framework_inventory(mode="auto", paths=(), home_base="/home"):
    """mode: auto (DirectAdmin scan only when DirectAdmin is present), true (always), false (skip)."""
    items = []
    mode = (mode or "auto").lower()
    if mode in ("auto", "true", "yes", "1", "on") and (mode != "auto" or DA_ROOT.exists()):
        items += scan_directadmin(home_base)
    if paths: items += scan_paths(paths)
    return items

def platform_inventory():
    return [{**p, "category": "platform"} for p in detect_platforms()]
