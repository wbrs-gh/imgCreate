# undetected-chromedriver トラブルシューティングガイド

## ⚠️ 重要：setup_browser()の設定について

### 絶対にやってはいけないこと

**最小限の設定に削ぎ落とすこと**

```python
# ❌ これは動かない！
options = uc.ChromeOptions()
options.add_argument('--no-first-run')
options.add_argument('--no-default-browser-check')

self.driver = uc.Chrome(options=options, use_subprocess=True)
```

### なぜ最小限の設定では動かないのか？

1. **プロファイルディレクトリが必要**
   - `--user-data-dir`がないとChromeが不安定になる
   - セッション保持ができない
   - ログイン情報が保存されない

2. **検出回避のための引数が必要**
   - `--disable-blink-features=AutomationControlled` - 自動化検出を回避
   - これがないとGeminiに自動化と判定される可能性が高い

3. **macOS特有の設定が必要**
   - `--disable-software-rasterizer` - macOSでのレンダリング安定化
   - `--disable-dev-shm-usage` - メモリ共有の問題を回避

4. **バージョン検出とリトライロジックが重要**
   - Chromeのバージョンとドライバーのバージョンが一致しない場合がある
   - 1回目の起動が失敗しても、別の方法で再試行する仕組みが必要

## ✅ 正しい設定（動作確認済み）

```python
def setup_browser(self):
    """ブラウザをセットアップ（検出回避機能付き）"""
    print("\n=== Step 1: ブラウザを起動しています... ===")
    print("（undetected-chromedriverを使用 - 自動化検出を完全に回避）")

    # プロファイルディレクトリの確認（重要！）
    if os.path.exists(self.profile_dir):
        print(f"✓ 既存のプロファイルを使用: {self.profile_dir}")
    else:
        print(f"✓ 新しいプロファイルを作成: {self.profile_dir}")
        os.makedirs(self.profile_dir, exist_ok=True)

    # プロファイルのロックファイルを削除（重要！）
    try:
        lock_file = os.path.join(self.profile_dir, "SingletonLock")
        if os.path.exists(lock_file):
            os.remove(lock_file)
    except Exception as e:
        print(f"⚠️ ロックファイルの削除に失敗: {e}")

    try:
        # Chrome引数の設定（すべて重要！）
        options = uc.ChromeOptions()

        # ウィンドウサイズ
        if not self.headless:
            options.add_argument('--window-size=1920,1080')

        # 検出回避のための設定（削除厳禁！）
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--no-sandbox')
        options.add_argument('--lang=ja-JP')

        # macOS特有の設定（削除厳禁！）
        options.add_argument('--disable-software-rasterizer')
        options.add_argument('--ignore-certificate-errors')

        # プロファイルディレクトリを指定（最重要！）
        options.add_argument(f'--user-data-dir={self.profile_dir}')

        # ダウンロード設定
        prefs = {
            "download.default_directory": self.download_dir,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        options.add_experimental_option("prefs", prefs)

        # Chromeバージョンの検出（重要！）
        chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        chrome_version_output = subprocess.check_output(
            [chrome_path, '--version'],
            stderr=subprocess.STDOUT
        ).decode('utf-8')
        version_match = re.search(r'(\d+)\.', chrome_version_output)
        chrome_major_version = int(version_match.group(1)) if version_match else None

        # リトライロジック（重要！）
        try:
            args = {
                "options": options,
                "browser_executable_path": chrome_path,
                "use_subprocess": True,
            }

            if chrome_major_version:
                args["version_main"] = chrome_major_version

            self.driver = uc.Chrome(**args)

        except Exception as first_error:
            # 1回目失敗時の再試行（重要！）
            print(f"⚠️ 初回起動失敗: {first_error}")
            print("🔄 別の方法で再試行しています...")

            try:
                self.driver = uc.Chrome(
                    options=options,
                    browser_executable_path=chrome_path,
                    use_subprocess=False,
                    version_main=chrome_major_version if chrome_major_version else None
                )
            except Exception as second_error:
                # 2回目失敗時の再試行
                print(f"⚠️ 2回目の起動も失敗: {second_error}")
                print("🔄 バージョン指定なしで再試行しています...")

                self.driver = uc.Chrome(
                    options=options,
                    browser_executable_path=chrome_path,
                    use_subprocess=True
                )

        time.sleep(2)
        print("✓ ブラウザを起動しました（検出回避モード有効）")
        return True

    except Exception as e:
        print(f"✗ エラー: ブラウザの起動に失敗しました: {e}")
        return False
```

## 🔧 デバッグ時の注意事項

### ブラウザが起動しない場合

1. **設定を削除しない**
   - 「シンプルにすれば直る」という考えは間違い
   - 必要な設定を削除すると逆に動かなくなる

2. **確認すべき項目**
   - プロファイルディレクトリが存在するか
   - プロファイルのロックファイルが削除されているか
   - Chromeのバージョンが検出されているか
   - リトライロジックが正しく動作しているか

3. **やるべきこと**
   - プロファイルディレクトリをクリーンアップ: `rm -rf ~/.gemini-bot-profile`
   - undetected-chromedriverを再インストール: `pip3 install --upgrade --force-reinstall undetected-chromedriver`
   - エラーログを詳細に確認

### ブラウザが起動直後に終了する場合

**原因：**
- プロファイルディレクトリの設定が不足している
- `--user-data-dir`が指定されていない
- 必要なChrome引数が不足している

**解決方法：**
- 上記の「正しい設定」を使用する
- 設定を削除せず、追加のみ行う

## 📝 過去の失敗事例

### 2026-02-01: 最小限の設定にして動かなくなった

**やったこと：**
- gui_mode、log_callbackパラメータを削除（これは正しい）
- setup_browser()を最小限の設定に削ぎ落とした（これが間違い）

**結果：**
- ブラウザが起動直後に終了
- Seleniumが接続できない

**学んだこと：**
- undetected-chromedriverには適切な設定が必要
- 「シンプル = 良い」ではない
- プロファイルディレクトリ、検出回避設定、リトライロジックはすべて必要

## 🎯 まとめ

1. **setup_browser()の設定は削らない**
2. **プロファイルディレクトリは必須**
3. **検出回避のためのChrome引数は必須**
4. **リトライロジックは必須**
5. **デバッグ時は設定を追加するだけ、削除しない**

この原則を守れば、undetected-chromedriverは安定して動作します。
