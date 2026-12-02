import base64
import json
import os
import subprocess
import time
from playwright.sync_api import sync_playwright

REPOS = [
    ("calro999/blogger-3d", "/Users/calro/Downloads/blogger-3d", True, True),
    ("calro999/blogger-bad", "/Users/calro/Downloads/blogger-bad", True, True),
    ("calro999/blogger-gift", "/Users/calro/Downloads/blogger-gift", True, True),
    ("calro999/blogger-kawaii", "/Users/calro/Downloads/blogger-kawaii", True, True),
    ("calro999/blogger-luxury", "/Users/calro/Downloads/blogger-luxury", True, True),
    ("calro999/blogger-mikke", "/Users/calro/Downloads/blogger-mikke", True, True),
    ("calro999/blogger-kaden", "/Users/calro/Downloads/kaden-blogger", True, True),
    ("calro999/blogger-mens", "/Users/calro/Downloads/mens", True, False),
    ("calro999/hatena-mikke", "/Users/calro/Downloads/hatena-mikke", False, True),
]

SEED_SESSION = "/Users/calro/Downloads/blogger-gift/session.json"


def set_github_secret(repo: str, name: str, value: str) -> bool:
    res = subprocess.run(
        ["gh", "secret", "set", name, "--repo", repo],
        input=value.encode("utf-8"),
        capture_output=True,
    )
    if res.returncode == 0:
        print(f"  [OK] {repo} -> {name}", flush=True)
        return True
    print(f"  [NG] {repo} -> {name}: {res.stderr.decode('utf-8', errors='ignore').strip()}", flush=True)
    return False


def is_blogger_logged_in(url: str, cookies: list) -> bool:
    u = url.lower()
    if "accounts.google.com" in u or "/about" in u or "servicelogin" in u:
        return False
    has_google_sid = any(c.get("name") in ("SID", "__Secure-1PSID", "SAPISID") and "google.com" in c.get("domain", "") for c in cookies)
    return ("blogger.com" in u) and has_google_sid


def is_rakuten_logged_in(url: str, cookies: list) -> bool:
    u = url.lower()
    if "login" in u or "id.rakuten" in u or "account.rakuten" in u or "authorize" in u:
        return False
    has_rakuten_auth = any(c.get("name") in ("Rz", "Rp", "Ra", "OSSO", "OSAT") and "rakuten" in c.get("domain", "") for c in cookies)
    return ("room.rakuten.co.jp" in u) and has_rakuten_auth


def main():
    print("ブラウザを起動しています...", flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx_kwargs = {
            "viewport": {"width": 1280, "height": 850},
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }
        if os.path.exists(SEED_SESSION):
            ctx_kwargs["storage_state"] = SEED_SESSION

        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        # 1. Bloggerログイン画面へ直接遷移
        print("[STEP 1/2] Bloggerへアクセス中...", flush=True)
        page.goto(
            "https://accounts.google.com/ServiceLogin?service=blogger&continue=https://draft.blogger.com/",
            wait_until="domcontentloaded",
            timeout=30000,
        )
        print("WAITING_FOR_BLOGGER_LOGIN: ブラウザでGoogleアカウント（Blogger）にログインしてください。", flush=True)

        last_logged_url = ""
        for _ in range(300):
            cur = page.url
            if cur != last_logged_url:
                print(f"  [URL] {cur}", flush=True)
                last_logged_url = cur
            if is_blogger_logged_in(cur, context.cookies()):
                break
            time.sleep(1.0)
        else:
            print("ERROR: Blogger login timed out.", flush=True)
            browser.close()
            raise SystemExit(1)

        time.sleep(3)
        print(f"[STEP 1/2] Bloggerログイン完了を検知しました！ ({page.url})", flush=True)

        # 2. 楽天ROOMログイン確認（マイページへ遷移してログイン判定）
        print("[STEP 2/2] 楽天ROOMへ移動中...", flush=True)
        try:
            page.goto("https://room.rakuten.co.jp/my", wait_until="domcontentloaded", timeout=30000)
            time.sleep(3)
        except Exception as e:
            print(f"[WARN] ROOM initial load warn: {e}", flush=True)

        # ログインリンクが出ていたらクリックしてログイン画面を開く
        cur = page.url
        print(f"  [ROOM URL] {cur}", flush=True)
        if not is_rakuten_logged_in(cur, context.cookies()):
            print("WAITING_FOR_ROOM_LOGIN: ブラウザで楽天アカウントにログインしてください。", flush=True)
            last_logged_url = cur
            for _ in range(300):
                cur = page.url
                if cur != last_logged_url:
                    print(f"  [ROOM URL] {cur}", flush=True)
                    last_logged_url = cur
                if is_rakuten_logged_in(cur, context.cookies()):
                    break
                time.sleep(1.0)
            else:
                print("WARN: Rakuten ROOM login timed out; saving Blogger session anyway.", flush=True)

        time.sleep(2)
        print(f"[STEP 2/2] 楽天ROOM確認完了！ ({page.url})", flush=True)

        state = context.storage_state()
        browser.close()

    session_str = json.dumps(state)
    b64_str = base64.b64encode(session_str.encode("utf-8")).decode("utf-8")

    print("\n全リポジトリの session.json と GitHub Secrets を一括更新します...", flush=True)
    for repo, local_dir, set_blogger, set_room in REPOS:
        if os.path.isdir(local_dir):
            local_session = os.path.join(local_dir, "session.json")
            with open(local_session, "w", encoding="utf-8") as f:
                f.write(session_str)
        if set_blogger:
            set_github_secret(repo, "BLOGGER_SESSION_B64", b64_str)
        if set_room:
            set_github_secret(repo, "ROOM_SESSION_B64", b64_str)

    print("\nALL_SESSIONS_UPDATED_SUCCESSFULLY", flush=True)


if __name__ == "__main__":
    main()
