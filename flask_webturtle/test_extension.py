import pytest
from flask import Flask

from Capstone.flask_webturtle import WebTurtle

REAL = b"real-content"
DECOY = b"decoy-content"


@pytest.fixture
def site(tmp_path):
    (tmp_path / "carapace" / "images").mkdir(parents=True)
    (tmp_path / "carapace" / "text").mkdir(parents=True)
    (tmp_path / "incubation").mkdir()
    (tmp_path / "carapace" / "images" / "photo.jpg").write_bytes(REAL)
    (tmp_path / "carapace" / "text" / "p1.txt").write_bytes(REAL)
    (tmp_path / "carapace" / "text" / "notes.md").write_bytes(REAL)
    (tmp_path / "incubation" / "decoy.jpg").write_bytes(DECOY)
    (tmp_path / "incubation" / "decoy.txt").write_bytes(DECOY)
    return tmp_path


def make_app(root, **overrides):
    app = Flask(__name__, root_path=str(root))
    app.secret_key = "test"
    app.config["WEBTURTLE_PROTECTED"] = {
        "/ai-images/": {"folder": "carapace/images", "decoy": "incubation/decoy.jpg"},
        # No trailing slash on purpose: init_app should normalize it.
        "/carapaced-text": {
            "folder": "carapace/text",
            "decoy": "incubation/decoy.txt",
            "patterns": ["*.txt"],
        },
    }
    app.config.update(overrides)

    @app.route("/")
    def index():
        return "<html><body>hello</body></html>"

    WebTurtle(app)
    return app


def visit_page(client):
    assert client.get("/").status_code == 200


def test_visitor_who_loaded_a_page_gets_the_real_file(site):
    client = make_app(site).test_client()
    visit_page(client)
    assert client.get("/ai-images/photo.jpg").data == REAL


def test_fresh_client_with_no_session_gets_the_decoy(site):
    client = make_app(site).test_client()
    assert client.get("/ai-images/photo.jpg").data == DECOY


def test_honeypot_flags_the_session(site):
    client = make_app(site).test_client()
    visit_page(client)
    assert client.get("/archive-private/").status_code == 404
    assert client.get("/ai-images/photo.jpg").data == DECOY


def test_bot_user_agent_gets_the_decoy_even_after_a_page_load(site):
    client = make_app(site).test_client()
    visit_page(client)
    response = client.get("/ai-images/photo.jpg", headers={"User-Agent": "GPTBot/1.0"})
    assert response.data == DECOY


def test_extra_user_agents_extend_the_defaults(site):
    client = make_app(site, WEBTURTLE_EXTRA_USER_AGENTS=["MyScraper"]).test_client()
    visit_page(client)
    response = client.get("/ai-images/photo.jpg", headers={"User-Agent": "myscraper 2"})
    assert response.data == DECOY


def test_rate_limit_allows_20_then_serves_decoy(site):
    client = make_app(site).test_client()
    visit_page(client)
    results = [client.get("/ai-images/photo.jpg").data for _ in range(21)]
    assert results[:20] == [REAL] * 20
    assert results[20] == DECOY


def test_patterns_reject_other_files_with_404(site):
    client = make_app(site).test_client()
    visit_page(client)
    assert client.get("/carapaced-text/p1.txt").data == REAL
    assert client.get("/carapaced-text/notes.md").status_code == 404


def test_missing_file_is_404_for_real_visitors(site):
    client = make_app(site).test_client()
    visit_page(client)
    assert client.get("/ai-images/nope.jpg").status_code == 404


def test_path_traversal_is_blocked(site):
    client = make_app(site).test_client()
    visit_page(client)
    assert client.get("/ai-images/../text/p1.txt").status_code in (301, 404)
    assert client.get("/ai-images/%2e%2e/text/p1.txt").status_code == 404


def test_disabled_never_serves_decoys(site):
    client = make_app(site, WEBTURTLE_ENABLED=False).test_client()
    assert client.get("/ai-images/photo.jpg").data == REAL


def test_protected_requests_do_not_stamp_the_session(site):
    client = make_app(site).test_client()
    # Asking only for protected files never counts as loading a page.
    client.get("/ai-images/photo.jpg")
    assert client.get("/ai-images/photo.jpg").data == DECOY


# --- startup validation --------------------------------------------------


def test_misspelled_entry_key_is_rejected(site):
    with pytest.raises(ValueError, match="patters"):
        make_app(
            site,
            WEBTURTLE_PROTECTED={
                "/x/": {"folder": "carapace/text", "decoy": "incubation/decoy.txt", "patters": []}
            },
        )


def test_missing_folder_is_rejected_and_not_created(site):
    with pytest.raises(FileNotFoundError, match="folder"):
        make_app(
            site,
            WEBTURTLE_PROTECTED={"/x/": {"folder": "nope", "decoy": "incubation/decoy.txt"}},
        )
    assert not (site / "nope").exists()


def test_missing_decoy_is_rejected(site):
    with pytest.raises(FileNotFoundError, match="decoy"):
        make_app(
            site,
            WEBTURTLE_PROTECTED={"/x/": {"folder": "carapace/text", "decoy": "incubation/none.txt"}},
        )


def test_threshold_must_be_a_number(site):
    with pytest.raises(TypeError, match="WEBTURTLE_SCORE_THRESHOLD"):
        make_app(site, WEBTURTLE_SCORE_THRESHOLD="45")


def test_unknown_weight_name_is_rejected(site):
    with pytest.raises(ValueError, match="rate_limt"):
        make_app(site, WEBTURTLE_WEIGHTS={"rate_limt": 10})


def test_missing_secret_key_is_rejected(site):
    app = Flask(__name__, root_path=str(site))
    with pytest.raises(RuntimeError, match="secret_key"):
        WebTurtle(app)


def test_custom_signal_can_push_a_visitor_over_the_threshold(site):
    app = Flask(__name__, root_path=str(site))
    app.secret_key = "test"
    app.config["WEBTURTLE_PROTECTED"] = {
        "/ai-images/": {"folder": "carapace/images", "decoy": "incubation/decoy.jpg"}
    }

    @app.route("/")
    def index():
        return "<html></html>"

    guard = WebTurtle(app)

    @guard.signal
    def no_accept_language(ctx):
        return 0 if "Accept-Language" in ctx.request.headers else 60

    client = app.test_client()
    visit_page(client)
    assert client.get("/ai-images/photo.jpg").data == DECOY
    assert (
        client.get("/ai-images/photo.jpg", headers={"Accept-Language": "en"}).data == REAL
    )
