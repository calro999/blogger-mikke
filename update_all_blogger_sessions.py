import base64
import json
import os
import subprocess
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


def set_github_secret(repo: str, name: str, value: str) -> bool:
    res = subprocess.run(
        ["gh", "secret", "set", name, "--repo", repo],
        input=value.encode("utf-8"),
        capture_output=True,
    )
    if res.returncode == 0:
        print(f"  [OK] {repo} -> {name}")
        return True
    print(f"  [NG] {repo} -> {name}: {res.stderr.decode('utf-8', errors='ignore').strip()}")
    return False


def main():
    print("=================================================================")
    print("全Blogger & 楽天ROOM セッション一括更新ツール")
    print("=================================================================")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        # 1. Blogger ログイン
        page.goto("https://draft.blogger.com/")
        print("\n【ステップ 1/2】")
        print("開いたブラウザで Googleアカウント（Blogger）にログインしてください。")
        print("Bloggerの管理画面（投稿一覧）が表示されたら Enter を押してください。")
        input("Press Enter after Blogger login...")

        if "/about" in page.url.lower() or "accounts.google.com" in page.url.lower():
            print(f"[WARN] 現在のURLが未ログイン画面に見えます: {page.url}")
            ans = input("このまま続行しますか？ (y/N): ").strip().lower()
            if ans != "y":
                browser.close()
                return

        # 2. 楽天ROOM ログイン
        page.goto("https://room.rakuten.co.jp/")
        print("\n【ステップ 2/2】")
        print("続いて同じブラウザで 楽天ROOM にログインしてください。")
        print("ログイン完了後、Enter を押してください。")
        input("Press Enter after Rakuten ROOM login...")

        state = context.storage_state()
        browser.close()

    session_str = json.dumps(state)
    b64_str = base64.b64encode(session_str.encode("utf-8")).decode("utf-8")

    print("\nローカルの session.json と GitHub Secrets を一括更新します...")
    for repo, local_dir, set_blogger, set_room in REPOS:
        if os.path.isdir(local_dir):
            local_session = os.path.join(local_dir, "session.json")
            with open(local_session, "w", encoding="utf-8") as f:
                f.write(session_str)
        if set_blogger:
            set_github_secret(repo, "BLOGGER_SESSION_B64", b64_str)
        if set_room:
            set_github_secret(repo, "ROOM_SESSION_B64", b64_str)

    print("\n✅ 全リポジトリのセッション更新が完了しました！")


if __name__ == "__main__":
    main()
