"""The HTML pages: reachable, protected where they should be, and 404 for unknown events."""
import pytest

from tests.helpers import new_event


@pytest.mark.parametrize("path", ["/", "/events", "/login", "/register"])
def test_public_pages_are_reachable(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert b"SeatWise" in r.data


@pytest.mark.parametrize("path", ["/events/new", "/my-bookings", "/bookings/BK-0123456789"])
def test_private_pages_redirect_logged_out_visitors_to_login(client, path):
    r = client.get(path)
    assert r.status_code == 302
    assert r.headers["Location"].startswith("/login?next=")


def test_logged_in_user_sees_private_pages_and_nav(alice):
    for path in ("/events/new", "/my-bookings", "/bookings/BK-0123456789"):
        assert alice.get(path).status_code == 200
    page = alice.get("/events").data
    assert b"My bookings" in page and b"Log out" in page
    assert b"alice_1" in page


def test_login_page_redirects_when_already_signed_in(alice):
    assert alice.get("/login").status_code == 302
    assert alice.get("/register").status_code == 302


def test_event_page_exists_for_real_events_and_404s_for_others(alice, client):
    ev = new_event(alice)
    assert client.get(f"/events/{ev}").status_code == 200
    r = client.get("/events/99999")
    assert r.status_code == 404
    assert r.mimetype == "text/html"           # a friendly page, not raw JSON
    assert client.get("/events/99999999999999999999").status_code == 404


def test_static_assets_are_served(client):
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/static/css/styles.css").status_code == 200


def test_page_does_not_leak_event_text_into_server_html(alice, client):
    """Event names are loaded by JavaScript with textContent, so the server HTML never embeds them."""
    r = alice.post("/api/events", json={
        "name": "<script>alert(1)</script>", "description": "d", "location": "Nowhere",
        "capacity": 5, "starts_at": "2099-01-01T10:00:00+00:00"})
    assert r.status_code == 201
    ev_id = r.get_json()["event"]["id"]
    assert b"<script>alert(1)</script>" not in client.get(f"/events/{ev_id}").data
    assert b"<script>alert(1)</script>" not in client.get("/events").data
