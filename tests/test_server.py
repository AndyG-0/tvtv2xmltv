"""
Tests for the HTTP server
"""

import os
import time
from datetime import datetime, timedelta, timezone

import pytest
from tvtv2xmltv.server import XMLTVServer
from tvtv2xmltv.config import Config


@pytest.fixture
def test_config():
    """Create a test configuration"""
    config = Config()
    config.lineup_id = "USA-TEST12345"
    config.lineups = ["USA-TEST12345"]
    config.days = 1
    config.output_file = "/tmp/test_server_xmltv.xml"
    config.port = 8888
    config.update_interval = 10
    config.default_lineup = None
    return config


@pytest.fixture
def multi_lineup_config(tmp_path):
    """Create a test configuration with multiple lineups"""
    config = Config()
    config.lineup_id = "USA-ONE"
    config.lineups = ["USA-ONE", "USA-TWO"]
    config.days = 1
    config.output_file = str(tmp_path / "xmltv.xml")
    config.port = 8888
    config.update_interval = 10
    config.default_lineup = None
    return config


def test_server_initialization(test_config):
    """Test server initialization"""
    server = XMLTVServer(test_config)
    assert server.config == test_config
    assert server.app is not None
    assert server.last_update is None


def test_server_routes(test_config):
    """Test server routes are registered"""
    server = XMLTVServer(test_config)

    # Get the Flask app's URL map
    rules = [rule.rule for rule in server.app.url_map.iter_rules()]

    assert "/" in rules
    assert "/xmltv.xml" in rules
    assert "/health" in rules
    assert "/stats" in rules
    assert "/update" in rules
    assert "/list" in rules
    assert "/dashboard" in rules
    assert "/set-default/<lineup_id>" in rules


def test_health_endpoint_no_file(test_config):
    """Test health endpoint when file doesn't exist"""
    if os.path.exists(test_config.output_file):
        os.remove(test_config.output_file)

    server = XMLTVServer(test_config)
    client = server.app.test_client()

    response = client.get("/health")
    assert response.status_code == 200

    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["files_exist"] is False
    assert "lineups" in data
    assert "stats" in data


def test_health_endpoint_single_lineup_existing_file_before_update(test_config, tmp_path):
    """Single-lineup /health should check output_file before the first update"""
    xml_path = tmp_path / "custom_guide.xml"
    xml_path.write_text("<?xml version='1.0'?><tv></tv>", encoding="utf-8")

    test_config.output_file = str(xml_path)
    server = XMLTVServer(test_config)
    client = server.app.test_client()

    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["files_exist"] is True


def test_stats_endpoint(multi_lineup_config):
    """Test /stats endpoint returns feed statistics"""
    server = XMLTVServer(multi_lineup_config)
    server.converter.stats = {
        "USA-ONE": {
            "channels": 5,
            "days": 7,
            "programs": 150,
            "lineup_id": "USA-ONE",
        }
    }
    client = server.app.test_client()

    response = client.get("/stats")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert "USA-ONE" in data["stats"]
    assert data["stats"]["USA-ONE"]["channels"] == 5
    assert data["stats"]["USA-ONE"]["days"] == 7
    assert data["stats"]["USA-ONE"]["programs"] == 150


def test_index_serves_xml_inline(test_config, tmp_path):
    """Index should serve XML inline with application/xml and inline disposition"""
    # Create a fake XML file
    xml_path = tmp_path / "test_epg.xml"
    xml_content = "<?xml version='1.0' encoding='UTF-8'?>\n<tv></tv>\n"
    xml_path.write_text(xml_content, encoding="utf-8")

    test_config.output_file = str(xml_path)
    server = XMLTVServer(test_config)

    # Map the lineup to the test file
    server.lineup_files[test_config.lineups[0]] = str(xml_path)

    client = server.app.test_client()

    response = client.get("/")
    assert response.status_code == 200
    # Content type should be application/xml with utf-8 charset
    assert response.headers.get("Content-Type", "").startswith("application/xml")
    # Content disposition should be inline (not attachment)
    cd = response.headers.get("Content-Disposition", "")
    assert "inline" in cd
    # Body should contain the XML declaration and content
    assert response.get_data(as_text=True).startswith("<?xml")


def test_root_lists_lineups_when_no_default(multi_lineup_config):
    """With no default set, '/' should show the listing (today's behavior)"""
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "USA-ONE.xml" in body
    assert "USA-TWO.xml" in body


def test_list_endpoint_always_shows_listing(multi_lineup_config, tmp_path):
    """'/list' should show the listing even when a default is set"""
    xml_path = tmp_path / "one.xml"
    xml_path.write_text("<?xml version='1.0'?><tv></tv>", encoding="utf-8")

    multi_lineup_config.default_lineup = "USA-ONE"
    server = XMLTVServer(multi_lineup_config)
    server.lineup_files["USA-ONE"] = str(xml_path)
    client = server.app.test_client()

    response = client.get("/list")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "USA-ONE.xml" in body
    assert "USA-TWO.xml" in body


def test_root_serves_env_default_lineup(multi_lineup_config, tmp_path):
    """With TVTV_DEFAULT_LINEUP-equivalent config set, '/' serves that file"""
    xml_path = tmp_path / "one.xml"
    xml_path.write_text("<?xml version='1.0'?><tv></tv>", encoding="utf-8")

    multi_lineup_config.default_lineup = "USA-ONE"
    server = XMLTVServer(multi_lineup_config)
    server.lineup_files["USA-ONE"] = str(xml_path)
    client = server.app.test_client()

    response = client.get("/")
    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith("application/xml")


def test_set_default_persists_and_serves(multi_lineup_config, tmp_path):
    """Picking a default via /set-default should persist and affect '/'"""
    xml_path = tmp_path / "two.xml"
    xml_path.write_text("<?xml version='1.0'?><tv></tv>", encoding="utf-8")

    server = XMLTVServer(multi_lineup_config)
    server.lineup_files["USA-TWO"] = str(xml_path)
    client = server.app.test_client()

    response = client.post("/set-default/USA-TWO")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    assert os.path.exists(server._default_lineup_state_path())

    response = client.get("/")
    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith("application/xml")

    # A fresh server instance should pick up the persisted default
    server2 = XMLTVServer(multi_lineup_config)
    assert server2.runtime_default_lineup == "USA-TWO"


def test_set_default_get_method_not_allowed(multi_lineup_config):
    """GET /set-default/<id> must return 405 Method Not Allowed"""
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    response = client.get("/set-default/USA-TWO")
    assert response.status_code == 405
    assert not os.path.exists(server._default_lineup_state_path())


def test_set_default_invalid_lineup_404(multi_lineup_config):
    """Picking an unconfigured lineup as default should 404"""
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    response = client.post("/set-default/NOT-A-LINEUP")
    assert response.status_code == 404


def test_update_loop_has_no_initial_call(test_config, monkeypatch):
    """_update_loop should not call _update_xmltv before its first sleep

    (the initial fetch now happens once, synchronously, in run())
    """
    server = XMLTVServer(test_config)
    server.config.update_interval = 0
    calls = []
    monkeypatch.setattr(server, "_update_xmltv", lambda: calls.append(True))

    server.running = True
    sleep_calls = []

    def fake_sleep(_seconds):
        sleep_calls.append(True)
        if len(sleep_calls) >= 2:
            server.running = False

    monkeypatch.setattr(time, "sleep", fake_sleep)
    server._update_loop()

    assert calls == [True]


def test_list_endpoint_shows_feed_stats(multi_lineup_config):
    """'/list' should render feed statistics and reload button when available"""
    server = XMLTVServer(multi_lineup_config)
    server.converter.stats = {
        "USA-ONE": {
            "channels": 6,
            "days": 8,
            "programs": 120,
            "lineup_id": "USA-ONE",
            "start_date": "2026-08-22",
            "end_date": "2026-08-29",
            "date_range": "2026-08-22 to 2026-08-29",
            "file_size_human": "1.2 MB",
            "last_refreshed": "2026-08-22T10:00:00+00:00",
        },
        "USA-TWO": {
            "channels": 1,
            "days": 1,
            "programs": 1,
            "lineup_id": "USA-TWO",
            "start_date": "2026-08-22",
            "end_date": "2026-08-22",
            "date_range": "2026-08-22",
            "file_size_human": "50 KB",
            "last_refreshed": "2026-08-22T10:00:00+00:00",
        },
    }
    client = server.app.test_client()

    response = client.get("/list")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "6 channels, 8 days of guide (120 programs)" in body
    assert "1 channel, 1 day of guide (1 program)" in body
    assert "2026-08-22 to 2026-08-29" in body
    assert "Reload Feeds" in body
    assert 'id="reload-btn"' in body
    assert "Last Refreshed" in body
    assert 'method="POST" action="/set-default/USA-ONE"' in body
    assert 'href="/set-default/USA-ONE"' not in body


def test_list_endpoint_status_banners(multi_lineup_config):
    """'/list' should render status banners for cooldown, updating, and error states"""
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    cooldown_resp = client.get("/list?cooldown=1")
    assert cooldown_resp.status_code == 200
    assert "refresh was attempted recently" in cooldown_resp.get_data(as_text=True)

    updating_resp = client.get("/list?updating=1")
    assert updating_resp.status_code == 200
    assert "already in progress" in updating_resp.get_data(as_text=True)

    error_resp = client.get("/list?error=1")
    assert error_resp.status_code == 200
    assert "refresh failed" in error_resp.get_data(as_text=True)


def test_list_endpoint_refreshed_banner(multi_lineup_config):
    """'/list?refreshed=1' should render the success banner"""
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    response = client.get("/list?refreshed=1")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Feeds refreshed successfully!" in body


def test_dashboard_alias(multi_lineup_config):
    """'/dashboard' should render the same listing as '/list'"""
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    response = client.get("/dashboard")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Available XMLTV Lineups" in body
    assert "Reload Feeds" in body


def test_update_endpoint_get_method_not_allowed(test_config, monkeypatch):
    """GET /update must return 405 and not trigger a refresh"""
    server = XMLTVServer(test_config)
    calls = []

    def fake_save():
        calls.append(True)
        return [test_config.output_file]

    monkeypatch.setattr(server.converter, "save_to_file", fake_save)
    client = server.app.test_client()

    response = client.get("/update")
    assert response.status_code == 405
    assert calls == []


def test_update_endpoint_cooldown_skips_second_post(test_config, monkeypatch):
    """A second POST /update inside cooldown returns 429 and does not call save_to_file again"""
    test_config.update_cooldown = 300
    server = XMLTVServer(test_config)
    calls = []

    def fake_save():
        calls.append(True)
        return [test_config.output_file]

    monkeypatch.setattr(server.converter, "save_to_file", fake_save)
    client = server.app.test_client()

    first = client.post("/update", headers={"Accept": "application/json"})
    assert first.status_code == 200
    first_data = first.get_json()
    assert first_data["status"] == "updated"
    assert len(calls) == 1

    second = client.post("/update", headers={"Accept": "application/json"})
    assert second.status_code == 429
    assert int(second.headers["Retry-After"]) >= 1
    second_data = second.get_json()
    assert second_data["status"] == "cooldown"
    assert second_data["last_update"] == first_data["last_update"]
    assert second_data["retry_after"] >= 1
    assert len(calls) == 1

    # Browser form POST inside cooldown redirects to cooldown banner
    form_resp = client.post("/update", headers={"Accept": "text/html"})
    assert form_resp.status_code == 302
    assert form_resp.headers["Location"] == "/list?cooldown=1"
    assert len(calls) == 1

    # Once cooldown expires, POST /update runs save_to_file again
    server.last_update = datetime.now(timezone.utc) - timedelta(seconds=301)
    third = client.post("/update", headers={"Accept": "application/json"})
    assert third.status_code == 200
    assert len(calls) == 2


def test_update_endpoint_returns_202_when_already_running(test_config, monkeypatch):
    """POST /update returns 202 without blocking when update_lock is already held"""
    server = XMLTVServer(test_config)
    server.last_update = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    calls = []
    monkeypatch.setattr(server.converter, "save_to_file", lambda: calls.append(True))
    client = server.app.test_client()

    assert server.update_lock.acquire(blocking=False)
    try:
        response = client.post("/update", headers={"Accept": "application/json"})
        assert response.status_code == 202
        data = response.get_json()
        assert data["status"] == "in_progress"
        assert data["last_update"] == server.last_update.isoformat()
        assert calls == []

        form_resp = client.post("/update", headers={"Accept": "text/html"})
        assert form_resp.status_code == 302
        assert form_resp.headers["Location"] == "/list?updating=1"
    finally:
        server.update_lock.release()


def test_update_endpoint_error_returns_500_and_triggers_cooldown(test_config, monkeypatch):
    """A failed refresh returns 500, preserves last_update, and activates cooldown"""
    test_config.update_cooldown = 300
    server = XMLTVServer(test_config)
    calls = []

    def fail_save():
        calls.append(True)
        raise RuntimeError("upstream 403")

    monkeypatch.setattr(server.converter, "save_to_file", fail_save)
    client = server.app.test_client()

    first = client.post("/update", headers={"Accept": "application/json"})
    assert first.status_code == 500
    assert first.get_json()["status"] == "error"
    assert server.last_update is None
    assert server.last_update_attempt is not None
    assert len(calls) == 1

    second = client.post("/update", headers={"Accept": "application/json"})
    assert second.status_code == 429
    second_data = second.get_json()
    assert second_data["status"] == "cooldown"
    assert second_data["message"] == "Update skipped; a refresh was attempted too recently"
    assert len(calls) == 1

    # Browser form POST inside cooldown redirects to neutral cooldown banner
    form_resp = client.post("/update", headers={"Accept": "text/html"})
    assert form_resp.status_code == 302
    assert form_resp.headers["Location"] == "/list?cooldown=1"
    banner_resp = client.get("/list?cooldown=1")
    assert banner_resp.status_code == 200
    banner_body = banner_resp.get_data(as_text=True)
    assert "refresh was attempted recently" in banner_body
    assert "updated recently" not in banner_body


def test_admin_token_protects_update_and_set_default(multi_lineup_config, monkeypatch):
    """When admin_token is set, /update and /set-default require a matching token header"""
    multi_lineup_config.admin_token = "s3cr3t-token"
    multi_lineup_config.update_cooldown = 0
    server = XMLTVServer(multi_lineup_config)
    calls = []

    def fake_save():
        calls.append(True)
        return [f"{lid}.xml" for lid in multi_lineup_config.lineups]

    monkeypatch.setattr(server.converter, "save_to_file", fake_save)
    client = server.app.test_client()

    # Missing token
    assert client.post("/update", headers={"Accept": "application/json"}).status_code == 401
    assert client.post("/set-default/USA-TWO").status_code == 401
    assert calls == []
    assert not os.path.exists(server._default_lineup_state_path())

    # Wrong token
    bad_headers = {"Accept": "application/json", "X-Admin-Token": "wrong"}
    assert client.post("/update", headers=bad_headers).status_code == 401
    assert client.post("/set-default/USA-TWO", headers=bad_headers).status_code == 401
    assert calls == []

    # Valid X-Admin-Token
    token_headers = {"Accept": "application/json", "X-Admin-Token": "s3cr3t-token"}
    assert client.post("/update", headers=token_headers).status_code == 200
    assert len(calls) == 1
    assert client.post("/set-default/USA-TWO", headers=token_headers).status_code == 302
    assert server.runtime_default_lineup == "USA-TWO"

    # Valid Authorization: Bearer <token>
    bearer_headers = {"Accept": "application/json", "Authorization": "Bearer s3cr3t-token"}
    assert client.post("/update", headers=bearer_headers).status_code == 200
    assert len(calls) == 2
    assert client.post("/set-default/USA-ONE", headers=bearer_headers).status_code == 302
    assert server.runtime_default_lineup == "USA-ONE"


def test_update_endpoint_post_json(test_config, monkeypatch):
    """POST /update with JSON accept should return JSON"""
    server = XMLTVServer(test_config)
    monkeypatch.setattr(server.converter, "save_to_file", lambda: [test_config.output_file])
    client = server.app.test_client()

    response = client.post("/update", headers={"Accept": "application/json"})
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "updated"


def test_update_endpoint_post_form_redirects(test_config, monkeypatch):
    """POST /update from standard form should redirect to /list?refreshed=1"""
    server = XMLTVServer(test_config)
    monkeypatch.setattr(server.converter, "save_to_file", lambda: [test_config.output_file])
    client = server.app.test_client()

    response = client.post("/update", headers={"Accept": "text/html"})
    assert response.status_code == 302
    assert response.headers["Location"] == "/list?refreshed=1"


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Origin": "http://evil.example"},
        {"Origin": "http://localhost:9999"},
        {"Origin": "null"},
    ],
)
def test_cross_site_post_rejected(multi_lineup_config, monkeypatch, headers):
    """Cross-site POSTs to /update and /set-default get 403 and change nothing"""
    server = XMLTVServer(multi_lineup_config)
    calls = []
    monkeypatch.setattr(server.converter, "save_to_file", lambda: calls.append(True))
    client = server.app.test_client()

    response = client.post("/update", headers=headers)
    assert response.status_code == 403
    assert calls == []
    assert server.last_update_attempt is None

    response = client.post("/set-default/USA-TWO", headers=headers)
    assert response.status_code == 403
    assert not os.path.exists(server._default_lineup_state_path())
    assert server.runtime_default_lineup is None


def test_same_origin_post_allowed(multi_lineup_config, monkeypatch):
    """The dashboard's own same-origin POSTs (Origin matches Host) still work"""
    server = XMLTVServer(multi_lineup_config)
    monkeypatch.setattr(server.converter, "save_to_file", lambda: ["one.xml", "two.xml"])
    client = server.app.test_client()
    headers = {"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"}

    response = client.post("/set-default/USA-TWO", headers=headers)
    assert response.status_code == 302
    assert server.runtime_default_lineup == "USA-TWO"

    response = client.post("/update", headers={**headers, "Accept": "application/json"})
    assert response.status_code == 200


def test_update_xmltv_logging_with_stats(test_config, monkeypatch, capsys):
    """_update_xmltv should log feed stats for generated files"""
    server = XMLTVServer(test_config)
    monkeypatch.setattr(server.converter, "save_to_file", lambda: [test_config.output_file])
    server.converter.stats[test_config.lineups[0]] = {
        "channels": 10,
        "days": 5,
        "programs": 200,
        "lineup_id": test_config.lineups[0],
    }

    server._update_xmltv()
    captured = capsys.readouterr()
    assert "10 channels" in captured.out
    assert "5 days of guide" in captured.out
    assert "200 programs" in captured.out
    assert server.converter.stats[test_config.lineups[0]]["last_refreshed"] is not None


def test_health_and_serve_single_lineup_use_output_file(test_config, monkeypatch, tmp_path):
    """Before first update, /health and / use config.output_file, not <lineup>.xml in cwd"""
    out_file = tmp_path / "data" / "xmltv.xml"
    out_file.parent.mkdir()
    cwd_dir = tmp_path / "cwd"
    cwd_dir.mkdir()
    monkeypatch.chdir(cwd_dir)

    test_config.output_file = str(out_file)
    server = XMLTVServer(test_config)
    client = server.app.test_client()

    # A stray <lineup>.xml in cwd must not satisfy /health
    (cwd_dir / f"{test_config.lineups[0]}.xml").write_text("<tv/>", encoding="utf-8")
    assert client.get("/health").get_json()["files_exist"] is False

    out_file.write_text("<?xml version='1.0'?><tv></tv>", encoding="utf-8")
    assert client.get("/health").get_json()["files_exist"] is True
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith("application/xml")


def test_health_and_serve_multi_lineup_use_output_dir(multi_lineup_config, monkeypatch, tmp_path):
    """Before first update, /health and /<id>.xml check output_file's directory, not cwd"""
    out_dir = tmp_path / "data"
    out_dir.mkdir()
    cwd_dir = tmp_path / "cwd"
    cwd_dir.mkdir()
    monkeypatch.chdir(cwd_dir)

    multi_lineup_config.output_file = str(out_dir / "xmltv.xml")
    server = XMLTVServer(multi_lineup_config)
    client = server.app.test_client()

    # Files only in cwd must not satisfy /health or /<id>.xml
    for lid in multi_lineup_config.lineups:
        (cwd_dir / f"{lid}.xml").write_text("<tv/>", encoding="utf-8")
    assert client.get("/health").get_json()["files_exist"] is False
    assert client.get("/USA-ONE.xml").status_code == 503

    # Files in output_dir satisfy both /health and /<id>.xml
    for lid in multi_lineup_config.lineups:
        (out_dir / f"{lid}.xml").write_text("<?xml version='1.0'?><tv></tv>", encoding="utf-8")
    assert client.get("/health").get_json()["files_exist"] is True
    response = client.get("/USA-ONE.xml")
    assert response.status_code == 200
    assert response.headers.get("Content-Type", "").startswith("application/xml")
