import runpy
import time
from unittest.mock import Mock

import pytest

import app_config


@pytest.fixture
def sample(monkeypatch, tmp_path):
    for key in ("OIDC_AUTHORITY", "B2C_TENANT_NAME", "SIGNUPSIGNIN_USER_FLOW",
                "EDITPROFILE_USER_FLOW", "RESETPASSWORD_USER_FLOW"):
        monkeypatch.delenv(key, raising=False)
    for key, value in {
        "AUTHORITY": "https://issuer.invalid/tenant", "CLIENT_ID": "fixture",
        "CLIENT_SECRET": "not-a-credential", "REDIRECT_URI": "http://localhost/redirect",
        "ENDPOINT": "https://graph.invalid/me", "SCOPE": "User.Read",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(app_config, "SESSION_FILE_DIR", str(tmp_path), raising=False)
    module = runpy.run_module("app")
    app = module["app"]
    app.testing = True
    msal = Mock()
    msal.initiate_auth_code_flow.side_effect = lambda *a, **kw: {
        "auth_uri": "https://issuer.invalid/authorize", "state": "fixture"}
    msal.acquire_token_by_auth_code_flow.return_value = {"id_token_claims": {
        "name": "Fixture", "iat": int(time.time()), "exp": int(time.time()) + 3600}}
    msal.acquire_token_silent_with_error.return_value = {"access_token": "fixture-token"}
    msal.get_accounts.return_value = [{"username": "fixture"}]
    core = module["auth"]._auth
    monkeypatch.setattr(core, "_build_msal_app", lambda *a, **kw: msal)
    monkeypatch.setattr(core, "_get_oidc_config", lambda: {
        "end_session_endpoint": "https://issuer.invalid/logout"})
    graph = Mock()
    graph.return_value.json.return_value = {"id": "fixture-object"}
    monkeypatch.setattr(module["requests"], "get", graph)
    return app.test_client(), msal, graph


def test_login_attempt_should_render_its_template(sample):
    client, _, graph = sample
    for route in ("/", "/call_api"):
        response = client.get(route)
        assert response.status_code == 200
        assert b"https://issuer.invalid/authorize" in response.data
    graph.assert_not_called()


def test_callback_session_api_and_logout(sample):
    client, msal, graph = sample
    client.get("/")
    response = client.get("/redirect?code=example&state=fixture", follow_redirects=True)
    assert response.status_code == 200 and b"Welcome Fixture!" in response.data
    flow, query = msal.acquire_token_by_auth_code_flow.call_args[0]
    assert flow["state"] == query["state"] == "fixture"
    response = client.get("/call_api")
    assert response.status_code == 200 and b"fixture-object" in response.data
    graph.assert_called_once_with("https://graph.invalid/me", timeout=30,
                                  headers={"Authorization": "Bearer fixture-token"})
    assert msal.acquire_token_silent_with_error.call_args[0][0] == ["User.Read"]
    response = client.get("/logout")
    assert response.status_code == 302 and response.location.startswith("https://issuer.invalid/logout?")
    assert b"https://issuer.invalid/authorize" in client.get("/").data
