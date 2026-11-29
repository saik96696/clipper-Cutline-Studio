import os
import re
import pytest


def test_s1_arbitrary_download_prevention(client, temp_dirs):
    # Create dummy .env in workspace root
    env_file = os.path.join(temp_dirs["root"], ".env")
    with open(env_file, "w") as f:
        f.write("SECRET_KEY=leak\n")

    # Create dummy cookies.txt in uploads
    cookie_file = os.path.join(temp_dirs["uploads"], "cookies.txt")
    with open(cookie_file, "w") as f:
        f.write("# Netscape cookie dummy\n")

    # Create a real rendered mp4 in outputs
    real_mp4 = os.path.join(temp_dirs["outputs"], "rendered_test.mp4")
    with open(real_mp4, "wb") as f:
        f.write(b"\x00\x00\x00\x18ftypmp42")

    # 1. /api/download/.env must be 404
    r1 = client.get("/api/download/.env")
    assert r1.status_code == 404
    assert r1.is_json
    assert r1.get_json()["success"] is False

    # 2. /api/download/cookies.txt must be 404
    r2 = client.get("/api/download/cookies.txt")
    assert r2.status_code == 404
    assert r2.is_json
    assert r2.get_json()["success"] is False

    # 3. /api/media/cookies.txt must be 404
    r3 = client.get("/api/media/cookies.txt")
    assert r3.status_code == 404
    assert r3.is_json
    assert r3.get_json()["success"] is False

    # 4. /api/download/rendered_test.mp4 must be 200
    r4 = client.get("/api/download/rendered_test.mp4")
    assert r4.status_code == 200

    # 5. Unknown /api/anything must return JSON 404
    r5 = client.get("/api/nonexistent/endpoint")
    assert r5.status_code == 404
    assert r5.is_json
    assert r5.get_json()["success"] is False


def test_s2_newline_injection_and_permissions(client, temp_dirs):
    # Test setting with newline injection
    res = client.post("/api/save-settings", json={
        "gemini_api_key": "VALID_KEY\nEVIL=1\r\nANOTHER=2"
    })
    assert res.status_code == 200
    assert res.get_json()["success"] is True

    env_path = os.path.join(temp_dirs["root"], ".env")
    assert os.path.exists(env_path)
    with open(env_path, "r") as f:
        content = f.read()

    # Must produce exactly one GEMINI_API_KEY= line in .env, no separate lines
    lines = [l for l in content.splitlines() if l.strip()]
    assert len(lines) == 1
    assert lines[0].startswith("GEMINI_API_KEY=")
    assert "\n" not in lines[0]
    assert "\r" not in lines[0]

    # File mode check (0600)
    mode = oct(os.stat(env_path).st_mode & 0o777)
    assert mode == "0o600"


def test_s2_cookies_file_permission(client, temp_dirs):
    res = client.post("/api/save-cookies", json={
        "cookies": "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tTEST\tVAL"
    })
    assert res.status_code == 200
    assert res.get_json()["success"] is True

    cookie_path = os.path.join(temp_dirs["uploads"], "cookies.txt")
    assert os.path.exists(cookie_path)
    mode = oct(os.stat(cookie_path).st_mode & 0o777)
    assert mode == "0o600"


def test_s2_token_required_for_non_loopback(client, monkeypatch):
    monkeypatch.setenv("HOST", "0.0.0.0")
    monkeypatch.setenv("CUTLINE_TOKEN", "secret123")

    # POST without token should be 401
    res_no_tok = client.post("/api/save-settings", json={"gemini_api_key": "test"})
    assert res_no_tok.status_code == 401
    assert res_no_tok.get_json()["success"] is False

    # POST with wrong token should be 401
    res_bad_tok = client.post("/api/save-settings", json={"gemini_api_key": "test"}, headers={"X-Cutline-Token": "wrong"})
    assert res_bad_tok.status_code == 401

    # POST with correct token should be 200
    res_good_tok = client.post("/api/save-settings", json={"gemini_api_key": "test"}, headers={"X-Cutline-Token": "secret123"})
    assert res_good_tok.status_code == 200


def test_s4_path_traversal_in_render(client, temp_dirs):
    res = client.post("/api/render-short", json={
        "filename": "../../../etc/passwd",
        "start_time": 0.0,
        "end_time": 10.0
    })
    assert res.status_code == 400
    assert res.is_json
    data = res.get_json()
    assert data["success"] is False
    assert "Invalid video filename" in data["error"] or "could not be resolved" in data["error"]
