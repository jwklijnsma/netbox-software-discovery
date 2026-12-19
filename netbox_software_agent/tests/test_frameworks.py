import json
from pathlib import Path
from netbox_software_agent import collectors, frameworks

def _site(base, user, domain, files):
    root = base / user / "domains" / domain / "public_html"
    for rel, content in files.items():
        f = root / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(content)
    return root

def test_detects_wordpress_and_symfony(tmp_path):
    _site(tmp_path, "alice", "example.nl", {"wp-includes/version.php": "<?php\n$wp_version = '6.8.1';\n"})
    _site(tmp_path, "bob", "shop.nl", {"bin/console": "", "composer.json": '{"require":{"symfony/framework-bundle":"^7"}}',
          "composer.lock": json.dumps({"packages": [{"name": "symfony/framework-bundle", "version": "v7.2.3"}]})})
    items = frameworks.scan_directadmin(str(tmp_path))
    by = {i["metadata"]["framework"]: i for i in items}
    assert by["WordPress"]["version"] == "6.8.1" and by["WordPress"]["metadata"]["da_user"] == "alice"
    assert by["Symfony"]["version"] == "7.2.3" and by["Symfony"]["category"] == "framework"

def test_subsite_and_unique_names(tmp_path):
    _site(tmp_path, "alice", "example.nl", {"blog/wp-includes/version.php": "$wp_version = '6.7';", "wp-includes/version.php": "$wp_version = '6.8';"})
    names = [i["name"] for i in frameworks.scan_directadmin(str(tmp_path))]
    assert len(names) == 2 and len(set(names)) == 2

def test_laravel_project_behind_symlinked_public(tmp_path):
    dom = tmp_path / "carol" / "domains" / "app.nl"; proj = dom / "laravel"
    (proj / "public").mkdir(parents=True); (dom / "public_html").symlink_to(proj / "public")
    (proj / "artisan").write_text(""); (proj / "composer.json").write_text('{"require":{"laravel/framework":"^11"}}')
    (proj / "composer.lock").write_text(json.dumps({"packages": [{"name": "laravel/framework", "version": "v11.9.0"}]}))
    items = frameworks.scan_directadmin(str(tmp_path))
    assert [(i["metadata"]["framework"], i["version"]) for i in items] == [("Laravel", "11.9.0")]

def test_user_filter_and_no_false_positive(tmp_path):
    _site(tmp_path, "alice", "a.nl", {"index.html": "hello"})
    _site(tmp_path, "bob", "b.nl", {"wp-includes/version.php": "$wp_version = '6.0';"})
    assert frameworks.scan_directadmin(str(tmp_path), users={"alice"}) == []

def test_platform_detection_without_tools(monkeypatch):
    monkeypatch.setattr(frameworks, "DA_ROOT", Path("/nonexistent-da"))
    monkeypatch.setattr(frameworks.shutil, "which", lambda _: None)
    assert frameworks.detect_platforms() == []

def test_platform_detection_docker_podman(monkeypatch):
    monkeypatch.setattr(frameworks, "DA_ROOT", Path("/nonexistent-da"))
    monkeypatch.setattr(frameworks.shutil, "which", lambda n: f"/usr/bin/{n}" if n in ("docker", "podman", "systemctl") else None)
    monkeypatch.setattr(frameworks, "_run", lambda args, timeout=10: "Docker version 27.3.1, build x" if args[0] == "docker" and "--version" in args else "podman version 5.2.2" if args[0] == "podman" else "active")
    found = {p["source"]: p for p in frameworks.detect_platforms()}
    assert found["docker"]["version"] == "27.3.1" and found["docker"]["status"] == "running"
    assert found["podman"]["version"] == "5.2.2" and found["podman"]["metadata"]["daemonless"]

def test_collect_includes_frameworks_when_enabled(monkeypatch):
    monkeypatch.setattr(frameworks, "platform_inventory", lambda: [{"name": "Docker", "category": "platform"}])
    monkeypatch.setattr(frameworks, "framework_inventory", lambda *a, **k: [{"name": "WordPress @ a/b", "category": "framework"}])
    class C: include_packages=include_services=include_containers=include_kubernetes=False; include_platforms=include_frameworks=True; directadmin="auto"; framework_paths=(); agent_id="t"; proxmox_cluster=proxmox_node=proxmox_vmid=netbox_object_type=netbox_object_id=""; complete_inventory=False
    cats = {i["category"] for i in collectors.collect(C())["software"]}
    assert {"platform", "framework"} <= cats

def test_da_plugin_copy_in_sync():
    root = Path(__file__).resolve().parents[2]
    assert (root / "directadmin-plugin/netbox_discovery/lib/frameworks.py").read_text() == (root / "netbox_software_agent/frameworks.py").read_text()

def test_da_plugin_page_renders_and_escapes(tmp_path, capsys, monkeypatch):
    import sys
    lib = Path(__file__).resolve().parents[2] / "directadmin-plugin/netbox_discovery/lib"
    sys.path.insert(0, str(lib))
    try:
        import page
        monkeypatch.setattr(page.frameworks, "scan_directadmin", lambda *a, **k: [{"version": "1", "metadata": {"framework": "<b>X</b>", "da_user": "u", "domain": "d", "path": "/p"}}])
        page.render("user", "u")
    finally:
        sys.path.remove(str(lib))
    out = capsys.readouterr().out
    assert "&lt;b&gt;X&lt;/b&gt;" in out and "<b>X</b>" not in out
