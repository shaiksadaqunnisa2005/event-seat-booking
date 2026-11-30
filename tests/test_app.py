"""Basic reachability checks for the deployed entry points."""


def test_root_page_is_reachable(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Event Seat Booking" in r.data


def test_health_endpoint_reaches_the_database(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}
