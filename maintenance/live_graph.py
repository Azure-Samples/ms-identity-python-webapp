"""Protected browser scenario. Never persist URLs, browser state or Graph payloads."""
import json
import logging
import os
import tempfile
import threading
from urllib.parse import urlparse
from uuid import UUID

from playwright.sync_api import Error, sync_playwright
from werkzeug.serving import make_server


def test_delegated_me():
    tenant = str(UUID(os.environ["LAB_TENANT_ID"]))
    expected_user = UUID(os.environ["LAB_USER_OBJECT_ID"])
    origin = "http://localhost:5000"
    os.environ.update(AUTHORITY=f"https://login.microsoftonline.com/{tenant}",
                      REDIRECT_URI=origin + "/redirect", SCOPE="User.Read",
                      ENDPOINT="https://graph.microsoft.com/v1.0/me")
    # Keep even handled library errors and Werkzeug callback query strings out of CI.
    logging.disable(logging.CRITICAL)
    with tempfile.TemporaryDirectory() as sessions:
        import app_config
        app_config.SESSION_FILE_DIR = sessions
        from app import app
        server = make_server("127.0.0.1", 5000, app)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        phase = "browser startup"
        try:
            with sync_playwright() as driver:
                browser = driver.chromium.launch()
                page = browser.new_page()

                def restrict(route):
                    url = urlparse(route.request.url)
                    if (url.scheme == "http" and url.netloc == "localhost:5000"
                            or url.scheme == "https" and url.hostname in
                            {"login.microsoftonline.com", "aadcdn.msftauth.net", "aadcdn.msauth.net"}
                            and (route.request.method == "GET" or url.hostname == "login.microsoftonline.com")):
                        route.continue_()
                    else:
                        route.abort()

                page.route("**/*", restrict)
                phase = "ordinary user sign-in"
                page.goto(origin)
                page.wait_for_url("https://login.microsoftonline.com/**")
                page.locator('input[name="loginfmt"]').fill(os.environ["LAB_USERNAME"])
                page.locator('input[type="submit"]').click()
                page.locator('input[name="passwd"]').fill(os.environ["LAB_PASSWORD"])
                page.locator('input[type="submit"]').click()
                # The optional stay-signed-in prompt must not persist a lab session.
                home = page.get_by_role("link", name="Call an API")
                no = page.locator("#idBtn_Back")
                home.or_(no).first.wait_for()
                if no.is_visible():
                    no.click()
                phase = "delegated Graph /me"
                home.click()
                page.wait_for_url(origin + "/call_api")
                payload = json.loads(page.locator("pre").inner_text())
                if not isinstance(payload, dict) or UUID(payload.get("id", "")) != expected_user:
                    raise ValueError("Unexpected Graph result")
                phase = "logout"
                page.goto(origin)
                page.get_by_role("link", name="Logout").click()
                page.wait_for_url("https://login.microsoftonline.com/**")
                browser.close()
        except (Error, ValueError, TypeError, AttributeError) as exc:
            # Playwright call logs and JSON errors can contain account data.
            raise RuntimeError(f"Live scenario failed during {phase} ({type(exc).__name__})") from None
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
