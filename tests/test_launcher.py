import httpx
from launcher import Bridge, start_server

def test_launcher_server_and_bridge(tmp_path):
    server, port, token = start_server(str(tmp_path / "u.db"), token="tok")
    try:
        base = f"http://127.0.0.1:{port}"
        assert httpx.get(base + "/accounts").status_code == 401
        assert httpx.get(base + "/accounts", headers={"X-Token": "tok"}).status_code == 200
        assert 'id="root"' in httpx.get(base + "/").text
        assert Bridge(token).get_token() == "tok" and not hasattr(Bridge(token), "token")
    finally:
        server.should_exit = True
