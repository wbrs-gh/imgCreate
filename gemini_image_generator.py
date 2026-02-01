#!/usr/bin/env python3
"""
Gemini画像自動生成ツール
undetected-chromedriverを使用してGoogleの自動化検出を完全に回避
"""

import json
import os
import sys
import time
import random
import shutil
import base64
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from PIL import Image

try:
    import undetected_chromedriver as uc
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.common.keys import Keys
    from selenium.common.exceptions import TimeoutException, NoSuchElementException
except ImportError:
    print("必要なライブラリがインストールされていません。")
    print("以下のコマンドを実行してください:")
    print("  pip3 install -r requirements.txt")
    sys.exit(1)

class GeminiImageGenerator:
    def __init__(self, config_path: str, headless: bool = False, profile_dir: str = None):
        """
        初期化

        Args:
            config_path: 設定JSONファイルのパス
            headless: ヘッドレスモードで実行するか（デフォルト: False）
            profile_dir: プロファイルディレクトリ（セッション保存用）
        """
        self.config_path = config_path
        self.headless = headless
        self.profile_dir = profile_dir or os.path.expanduser("~/.gemini-bot-profile")
        self.driver = None
        # ダウンロード用の一時ディレクトリ
        self.download_dir = os.path.expanduser("~/.gemini-bot-downloads")
        os.makedirs(self.download_dir, exist_ok=True)

    def __del__(self):
        """デストラクタ：念のためクリーンアップ"""
        try:
            # GUIから明示的にcleanupが呼ばれていない場合のバックアップ
            if hasattr(self, 'driver') and self.driver:
                # プロセス終了時に長時間ブロックしないよう、簡単なチェックのみ
                pass
        except:
            pass

    def human_delay(self, min_seconds: float = 0.5, max_seconds: float = 2.0):
        """人間らしいランダムな遅延"""
        delay = random.uniform(min_seconds, max_seconds)
        time.sleep(delay)

    def wait_for_download(self, timeout: int = 30) -> str:
        """
        ダウンロード完了を待つ

        Args:
            timeout: タイムアウト時間（秒）

        Returns:
            ダウンロードされたファイルのパス（失敗時はNone）
        """
        print("  ダウンロード完了を待機中...")
        start_time = time.time()

        # ダウンロードディレクトリ内の最新ファイルを監視
        while time.time() - start_time < timeout:
            files = [
                os.path.join(self.download_dir, f)
                for f in os.listdir(self.download_dir)
                if not f.endswith('.crdownload') and not f.endswith('.tmp')
            ]

            if files:
                # 最新のファイルを取得
                latest_file = max(files, key=os.path.getctime)
                # ファイルサイズが安定しているか確認
                size1 = os.path.getsize(latest_file)
                time.sleep(0.5)
                size2 = os.path.getsize(latest_file)

                if size1 == size2 and size1 > 0:
                    print(f"  ✓ ダウンロード完了: {os.path.basename(latest_file)}")
                    return latest_file

            time.sleep(0.5)

        print("  ✗ ダウンロードのタイムアウト")
        return None

    def load_config(self):
        """設定ファイルを読み込む"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            print(f"✓ 設定ファイルを読み込みました: {len(config)}件のタスク")
            return config
        except FileNotFoundError:
            print(f"✗ エラー: 設定ファイルが見つかりません: {self.config_path}")
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"✗ エラー: JSONの解析に失敗しました: {e}")
            sys.exit(1)

    def setup_browser(self):
        """ブラウザをセットアップ（検出回避機能付き）"""
        print("\n=== Step 1: ブラウザを起動しています... ===")
        print("（undetected-chromedriverを使用 - 自動化検出を完全に回避）")

        # プロファイルディレクトリの確認
        if os.path.exists(self.profile_dir):
            print(f"✓ 既存のプロファイルを使用: {self.profile_dir}")
            print("（ログイン済みの場合、ログインをスキップできます）")
        else:
            print(f"✓ 新しいプロファイルを作成: {self.profile_dir}")
            print("（初回はログインが必要です）")
            os.makedirs(self.profile_dir, exist_ok=True)

        # プロファイルのロックファイルを削除（クラッシュ後の再起動対策）
        try:
            lock_file = os.path.join(self.profile_dir, "SingletonLock")
            if os.path.exists(lock_file):
                os.remove(lock_file)
                print("✓ プロファイルのロックファイルを削除しました")
        except Exception as e:
            print(f"⚠️ ロックファイルの削除に失敗: {e}")

        try:
            # Chromeブラウザのパスを確認
            chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            if not os.path.exists(chrome_path):
                print(f"✗ エラー: Chromeブラウザが見つかりません: {chrome_path}")
                print("Google Chromeをインストールしてください")
                return False

            print(f"✓ Chromeブラウザを検出: {chrome_path}")

            # undetected-chromedriverのオプション
            options = uc.ChromeOptions()

            if self.headless:
                # macOSではheadlessモードが問題を起こすことがあるため、new syntaxを使用
                options.add_argument('--headless=new')
                # ヘッドレスモードでのGPU無効化
                options.add_argument('--disable-gpu')

            # より人間らしい設定
            if not self.headless:
                # ヘッドレスでない場合はウィンドウサイズを指定
                options.add_argument('--window-size=1920,1080')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--no-sandbox')
            options.add_argument('--lang=ja-JP')

            # macOS特有の設定
            options.add_argument('--disable-software-rasterizer')
            options.add_argument('--ignore-certificate-errors')

            # プロファイルディレクトリを指定（セッション保持）
            options.add_argument(f'--user-data-dir={self.profile_dir}')

            # ダウンロード設定
            prefs = {
                "download.default_directory": self.download_dir,
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "safebrowsing.enabled": True
            }
            options.add_experimental_option("prefs", prefs)

            # ログレベルを設定（エラー詳細を表示）
            options.add_argument('--log-level=1')

            print("ブラウザを初期化中...")

            # Chromeのメジャーバージョンを取得
            import subprocess
            import re
            try:
                chrome_version_output = subprocess.check_output(
                    [chrome_path, '--version'],
                    stderr=subprocess.STDOUT
                ).decode('utf-8')
                version_match = re.search(r'(\d+)\.', chrome_version_output)
                chrome_major_version = int(version_match.group(1)) if version_match else None
                print(f"✓ Chromeバージョン: {chrome_version_output.strip()}")
                if chrome_major_version:
                    print(f"✓ メジャーバージョン: {chrome_major_version}")
            except Exception as e:
                print(f"⚠️ バージョン検出失敗: {e}")
                chrome_major_version = None

            # undetected-chromedriverを使用（自動的に検出回避パッチを適用）
            # macOSでは明示的にChromeのパスを指定
            # version_mainを指定しないことで、既存のドライバーを使用（ネットワークエラー回避）
            try:
                # バージョンを指定して起動（推奨）
                args = {
                    "options": options,
                    "browser_executable_path": chrome_path,
                    "use_subprocess": True,  # macOSではTrueの方が安定する場合もあるためデフォルトに戻す
                }
                
                if chrome_major_version:
                    args["version_main"] = chrome_major_version
                
                print(f"ブラウザ起動パラメータ: version_main={chrome_major_version}, path={chrome_path}")
                self.driver = uc.Chrome(**args)
                
            except Exception as first_error:
                # 最初の試行が失敗した場合、設定を変えて再試行
                print(f"⚠️ 初回起動失敗: {first_error}")
                print("🔄 別の方法で再試行しています...")
                
                try:
                    # サブプロセスを使用しない設定で再試行
                    self.driver = uc.Chrome(
                        options=options,
                        browser_executable_path=chrome_path,
                        use_subprocess=False,
                        version_main=chrome_major_version if chrome_major_version else None
                    )
                except Exception as second_error:
                    print(f"⚠️ 2回目の起動も失敗: {second_error}")
                    print("🔄 バージョン指定なしで再試行しています...")
                    
                    # バージョン指定なしで再試行
                    self.driver = uc.Chrome(
                        options=options,
                        browser_executable_path=chrome_path,
                        use_subprocess=True
                    )

            # ブラウザの初期化を待つ
            import time
            time.sleep(2)

            # ウィンドウサイズを設定（失敗しても続行）
            if not self.headless:
                try:
                    self.driver.set_window_size(1920, 1080)
                except Exception as e:
                    print(f"⚠️ ウィンドウサイズの設定に失敗しましたが続行します: {e}")

            print("✓ ブラウザを起動しました（検出回避モード有効）")
            return True

        except Exception as e:
            print(f"✗ エラー: ブラウザの起動に失敗しました: {e}")
            print("\n詳細なエラー情報:")
            import traceback
            traceback.print_exc()

            print("\n【トラブルシューティング】")
            print("1. Google Chromeが最新版か確認してください")
            print("2. 以下のコマンドでパッケージを再インストール:")
            print("   pip3 install --upgrade --force-reinstall undetected-chromedriver")
            print("3. ターミナルに「開発元を検証できないため開けません」と出た場合:")
            print("   システム設定 > プライバシーとセキュリティ > 「このまま許可」")

            # ドライバーのクリーンアップ試行
            if self.driver:
                try:
                    self.driver.quit()
                except:
                    pass
                self.driver = None

            return False

    def show_login_popup(self):
        """macOSのポップアップでログインを促す"""
        try:
            import subprocess
            subprocess.run([
                'osascript', '-e',
                'display dialog "Geminiにログインしてください\\n\\nブラウザウィンドウでログインを完了してから、\\nこのダイアログを閉じてください。" buttons {"OK"} default button "OK" with icon note with title "Gemini画像生成ツール"'
            ], check=False)
        except:
            pass

    def check_login(self) -> bool:
        """
        Geminiにアクセスしてログイン状態を確認

        Returns:
            bool: ログイン済みならTrue
        """
        print("\n=== Step 2: Geminiにアクセスしています... ===")
        print("URL: https://gemini.google.com/")

        try:
            self.driver.get("https://gemini.google.com/")

            # ページが完全に読み込まれるまで十分に待つ
            print("ページの読み込みを待っています...")
            self.human_delay(8, 10)

            # ログイン状態を確認する方法を改善
            # 入力欄が存在する = ログイン済み
            print("ログイン状態を確認しています...")

            # 入力欄のセレクタ（ログイン済みの場合に表示される）
            input_field_selectors = [
                "//div[@contenteditable='true'][@role='textbox']",
                "//textarea[@placeholder]",
                "//div[@contenteditable='true']",
            ]

            has_input_field = False
            for selector in input_field_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if len(elements) > 0:
                        has_input_field = True
                        print(f"✓ 入力欄を検出（ログイン済み）")
                        break
                except:
                    pass

            # 入力欄がない場合はログインボタンをチェック
            has_login_button = False
            if not has_input_field:
                login_indicators = [
                    "//button[contains(text(), 'Sign in')]",
                    "//a[contains(text(), 'Sign in')]",
                    "//button[contains(text(), 'ログイン')]",
                    "//a[contains(text(), 'ログイン')]",
                ]

                for xpath in login_indicators:
                    try:
                        elements = self.driver.find_elements(By.XPATH, xpath)
                        if len(elements) > 0 and elements[0].is_displayed():
                            has_login_button = True
                            break
                    except:
                        pass

            # ログイン済みと判定
            if has_input_field and not has_login_button:
                print("✓ ログイン済みを自動検出しました")
                print("✓ セッションが保存されました（次回からログイン不要）")
                return True

            # ログインが必要な場合
            print("\n" + "="*60)
            print("⚠️  ログインが必要です（または検出できませんでした）")
            print("="*60)
            print("")

            # ポップアップを表示
            print("📢 ポップアップを表示しています...")
            self.show_login_popup()

            print("")
            print("【重要】ログイン確認:")
            print("1. ブラウザウィンドウでログインを完了してください")
            print("2. Geminiのチャット画面（入力欄）が表示されることを確認")
            print("3. ログインが完了したら 'y' を入力してください")
            print("")
            print("💡 ヒント:")
            print("・ 既にログイン済みの場合も 'y' と入力してください")
            print("・ 次回からはログイン不要になります！")
            print("・ プロファイル: " + self.profile_dir)
            print("")

            while True:
                answer = input("ログインが完了しましたか？ (y/n): ").strip().lower()

                if answer == 'y':
                    print("\n✓ ログイン完了を確認しました")
                    print("✓ セッションが保存されました（次回からログイン不要）")
                    # ページを再読み込みして確認
                    self.driver.refresh()
                    self.human_delay(3, 5)
                    return True
                elif answer == 'n':
                    print("\nもう少し待ってください...")
                    print("ログインが完了したら 'y' と入力してください")
                    self.human_delay(5, 7)
                else:
                    print("'y' または 'n' を入力してください")

        except Exception as e:
            print(f"✗ エラー: Geminiへのアクセスに失敗しました: {e}")
            import traceback
            traceback.print_exc()
            return False

    def wait_for_input_field(self, timeout: int = 10) -> bool:
        """入力欄が表示されるまで待機"""
        print("入力欄を探しています...")

        for _ in range(timeout):
            try:
                # 様々なセレクタを試す
                selectors = [
                    "//div[@contenteditable='true'][@role='textbox']",
                    "//textarea[@placeholder]",
                    "//div[@contenteditable='true']",
                ]

                for selector in selectors:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if len(elements) > 0:
                        print(f"✓ 入力欄を見つけました")
                        return True
            except:
                pass

            time.sleep(1)

        return False

    def _get_chat_area_image_urls(self) -> set:
        """
        メインチャットエリアの画像URLを取得（サイドバーを除外）

        Returns:
            set: 画像URLのセット
        """
        image_urls = set()

        try:
            # サイドバー（bard-sidenav）を除外した画像を取得
            # メインチャットエリアにある画像のみ
            image_selectors = [
                # サイドバー以外の画像
                "//img[starts-with(@src, 'data:image') and not(ancestor::bard-sidenav)]",
                "//img[starts-with(@src, 'https://lh3.googleusercontent.com') and not(ancestor::bard-sidenav)]",
                "//img[starts-with(@src, 'blob:') and not(ancestor::bard-sidenav)]",
            ]

            for selector in image_selectors:
                try:
                    imgs = self.driver.find_elements(By.XPATH, selector)
                    for img in imgs:
                        try:
                            src = img.get_attribute('src')
                            if src:
                                image_urls.add(src)
                        except:
                            pass
                except:
                    pass

        except Exception as e:
            pass

        return image_urls

    def _get_new_image_elements(self, new_image_urls: set) -> list:
        """
        新しい画像URLに対応する画像要素を取得

        Args:
            new_image_urls: 新しい画像URLのセット

        Returns:
            list: 画像要素のリスト
        """
        new_images = []

        try:
            # サイドバーを除外した全画像を取得
            image_selectors = [
                "//img[starts-with(@src, 'data:image') and not(ancestor::bard-sidenav)]",
                "//img[starts-with(@src, 'https://lh3.googleusercontent.com') and not(ancestor::bard-sidenav)]",
                "//img[starts-with(@src, 'blob:') and not(ancestor::bard-sidenav)]",
            ]

            for selector in image_selectors:
                try:
                    imgs = self.driver.find_elements(By.XPATH, selector)
                    for img in imgs:
                        try:
                            src = img.get_attribute('src')
                            if src and src in new_image_urls:
                                new_images.append(img)
                        except:
                            pass
                except:
                    pass

        except:
            pass

        return new_images

    def generate_image(self, prompt: str, save_path: str, filename: str) -> bool:
        """
        画像を生成して保存

        Args:
            prompt: 画像生成プロンプト
            save_path: 保存先ディレクトリ
            filename: ファイル名（拡張子なし）

        Returns:
            bool: 成功したらTrue
        """
        print(f"\n--- 画像生成開始 ---")
        print(f"プロンプト: {prompt}")
        print(f"保存先: {save_path}/{filename}")

        try:
            # 入力欄が表示されるまで待機
            if not self.wait_for_input_field():
                print("✗ エラー: 入力欄が見つかりません")
                # デバッグ用スクリーンショット
                debug_path = "/tmp/gemini_no_input.png"
                self.driver.save_screenshot(debug_path)
                print(f"デバッグ: スクリーンショットを保存しました: {debug_path}")
                return False

            # 【重要】画像生成ボタンをクリック（入力欄取得の前に実行）
            print("画像生成モードを選択しています...")
            image_creation_button_clicked = False

            # 画像生成ボタンのセレクター（カードタイプとツールバータイプの両方）
            button_selectors = [
                # カードタイプ（🍌 画像の作成）
                "//button[contains(@aria-label, '画像の作成')]",
                "//button[contains(@aria-label, '🍌')]",
                "//button[contains(@class, 'card-zero-state') and contains(., '画像の作成')]",
                "//div[contains(@class, 'card-label') and contains(., '画像の作成')]/parent::button",
                # ツールバータイプ（mat-action-list内のボタン）
                "//div[contains(@class, 'label') and contains(@class, 'gds-label-l') and text()=' 画像を作成 ']/ancestor::button",
                "//button[contains(@class, 'toolbox-drawer-item-list-button')]//div[contains(., '画像を作成')]",
                "//button[@mat-list-item]//div[contains(text(), '画像を作成')]",
            ]

            for selector in button_selectors:
                try:
                    buttons = self.driver.find_elements(By.XPATH, selector)
                    if len(buttons) > 0:
                        for button in buttons:
                            if button.is_displayed():
                                print(f"  画像生成ボタンを発見しました")
                                button.click()
                                self.human_delay(1, 2)
                                print("✓ 画像生成モードを選択しました")
                                image_creation_button_clicked = True
                                break
                        if image_creation_button_clicked:
                            break
                except Exception as e:
                    pass

            if not image_creation_button_clicked:
                print("  （画像生成ボタンが見つかりませんでした。既に画像生成モードかもしれません）")
            else:
                # 画像生成ボタンをクリックした場合は、ページが更新されるので待機
                print("  ページ更新を待っています（10秒）...")
                time.sleep(10)
                print("  ✓ 待機完了")

            # 入力欄を再取得（ボタンクリックでページが更新された可能性があるため）
            print("入力欄を再取得しています...")
            input_element = None
            selectors = [
                "//div[@contenteditable='true'][@role='textbox']",
                "//textarea[@placeholder]",
                "//div[@contenteditable='true']",
            ]

            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if len(elements) > 0:
                        input_element = elements[0]
                        print(f"✓ 入力欄を再取得しました")
                        break
                except:
                    pass

            if not input_element:
                print("✗ エラー: 入力欄の再取得に失敗しました")
                return False

            # 【重要】送信前に既存の画像URLリストを取得
            print("送信前の既存画像を記録しています...")
            existing_image_urls = self._get_chat_area_image_urls()
            print(f"  既存画像: {len(existing_image_urls)}個")
            if len(existing_image_urls) > 0:
                print(f"  （サイドバーの画像は除外しています）")

            # プロンプトを入力
            print("プロンプトを入力しています...")
            input_element.click()
            self.human_delay(0.5, 1)

            # クリアしてから入力
            try:
                input_element.send_keys(Keys.CONTROL + "a")
                self.human_delay(0.2, 0.3)
                input_element.send_keys(Keys.BACKSPACE)
                self.human_delay(0.2, 0.3)
            except:
                pass

            # プロンプトを一気に入力（コピペ風）
            input_element.send_keys(prompt)
            self.human_delay(0.5, 1)
            print(f"✓ プロンプトを入力: {prompt[:50]}...")

            # 送信（Enterキー）
            print("送信しています...")
            input_element.send_keys(Keys.RETURN)

            # まず10秒固定で待機（カウントダウン表示付き）
            print("画像生成を待っています（最低10秒待機）...")
            print("（10秒後に完成確認を開始します）")

            wait_duration = 10
            for remaining in range(wait_duration, 0, -1):
                if remaining == 5:
                    print("残り5秒...")
                time.sleep(1)

            print("✓ 10秒経過しました。画像の完成を確認します...")

            # 画像生成完了を確認（さらに最大120秒待機、5秒ごとにチェック）
            print("画像生成完了を確認しています...")
            print("（5秒ごとにチェックします。最大120秒待機）")

            max_wait_time = 120  # 10秒固定待機後、さらに最大120秒
            start_time = time.time()
            image_found = False
            new_image_count = 0

            while time.time() - start_time < max_wait_time:
                try:
                    # 現在のチャットエリアの画像URLを取得（サイドバーを除外）
                    current_image_urls = self._get_chat_area_image_urls()

                    # 新しく追加された画像を特定
                    new_image_urls = current_image_urls - existing_image_urls

                    if len(new_image_urls) > new_image_count:
                        new_image_count = len(new_image_urls)
                        print(f"新しい画像検出: {new_image_count}枚", end='\r')

                    # 新しい画像が見つかったら、生成完了を確認
                    if len(new_image_urls) > 0:
                        # さらに待機して完全に読み込まれるのを待つ
                        self.human_delay(2, 3)

                        print("\n画像生成完了を確認しています...")

                        # 新しい画像要素を取得（サイドバーを除外）
                        new_image_elements = self._get_new_image_elements(new_image_urls)

                        # 判定1: 送信ボタンがアクティブか確認
                        send_button_ready = False
                        try:
                            send_button_selectors = [
                                "//button[@aria-label='Send message']",
                                "//button[contains(@aria-label, 'Send')]",
                                "//button[contains(@aria-label, '送信')]",
                                "//button[@type='submit']",
                            ]

                            for selector in send_button_selectors:
                                try:
                                    buttons = self.driver.find_elements(By.XPATH, selector)
                                    if len(buttons) > 0:
                                        button = buttons[0]
                                        is_disabled = button.get_attribute('disabled')
                                        aria_disabled = button.get_attribute('aria-disabled')
                                        if not is_disabled and aria_disabled != 'true':
                                            send_button_ready = True
                                            print("  ✓ 判定1: 送信ボタンがアクティブ")
                                            break
                                except:
                                    pass
                        except:
                            pass

                        # 判定2: 新しい画像のサイズが0でないか確認
                        image_size_ok = False
                        try:
                            for img in new_image_elements:
                                width = img.size.get('width', 0)
                                height = img.size.get('height', 0)
                                if width > 0 and height > 0:
                                    image_size_ok = True
                                    print(f"  ✓ 判定2: 新しい画像のサイズ確認 (width={width}, height={height})")
                                    break
                        except:
                            pass

                        # 判定3: 新しい画像が完全に表示されているか確認
                        image_displayed = False
                        try:
                            for img in new_image_elements:
                                if img.is_displayed():
                                    src = img.get_attribute('src')
                                    if src and len(src) > 50:
                                        image_displayed = True
                                        print(f"  ✓ 判定3: 新しい画像が完全に表示")
                                        break
                        except:
                            pass

                        # 2つ以上の判定がOKなら完了
                        checks_passed = sum([send_button_ready, image_size_ok, image_displayed])
                        print(f"  生成完了判定: {checks_passed}/3 項目クリア")

                        if checks_passed >= 2:
                            print(f"\n✓ 画像生成完了を確認しました（新しい画像: {len(new_image_urls)}枚）")
                            image_found = True
                            break
                        else:
                            print("  まだ生成中です。5秒後に再チェックします...")
                            time.sleep(5)

                except Exception as e:
                    pass

                # 5秒ごとにチェック
                time.sleep(5)
                elapsed = int(time.time() - start_time)
                if elapsed % 10 == 0:
                    print(f"待機中... ({elapsed}秒経過)")

            if not image_found:
                print("\n✗ エラー: タイムアウト - 画像が生成されませんでした")
                debug_path = f"/tmp/gemini_timeout_{filename}.png"
                self.driver.save_screenshot(debug_path)
                print(f"デバッグ: スクリーンショットを保存しました: {debug_path}")
                return False

            # 画像保存機能は削除 - 生成完了したらTrueを返す
            print(f"✓ 画像生成完了: {filename}")
            print("  （画像は保存されません - ブラウザで確認してください）")
            return True

        except Exception as e:
            print(f"✗ エラー: 画像生成に失敗しました: {e}")
            import traceback
            traceback.print_exc()
            return False

    def get_page_source(self) -> str:
        """
        現在のページのHTMLソースを取得
        id="chat-history" または主要なコンテンツエリアを取得する
        """
        if self.driver:
            try:
                # ターゲットとなる要素の候補（優先順位順）
                selectors = [
                    "id('chat-history')",
                    "//div[contains(@class, 'chat-history')]",
                    "//main",
                    "//body"
                ]

                target_element = None
                found_selector = ""

                for selector in selectors:
                    try:
                        if selector.startswith("id") or selector.startswith("//"):
                             elements = self.driver.find_elements(By.XPATH, selector)
                        else:
                             elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        
                        if elements:
                            target_element = elements[0]
                            found_selector = selector
                            print(f"HTML取得ターゲット: {selector}")
                            break
                    except:
                        pass
                
                if target_element:
                    # JavaScriptを使用してHTMLを取得（Seleniumのtext取得より確実）
                    html_content = self.driver.execute_script("return arguments[0].outerHTML;", target_element)
                    return f"<!-- Target: {found_selector} -->\n{html_content}"
                else:
                    return self.driver.page_source

            except Exception as e:
                return f"HTML取得エラー: {str(e)}"
        return "ブラウザが起動していません"

    def save_images_from_history(self, tasks: list, log_callback=None, logo_path: str = None) -> int:
        """
        チャット履歴から画像を自動保存する

        Args:
            tasks: タスクリスト [{'prompt': '...', '保存場所': '...', '名前': '...'}, ...]
            log_callback: ログ出力用コールバック関数 (optional)
            logo_path: ロゴ画像のパス（オプション）。指定すると画像にロゴを重ねる

        Returns:
            保存した画像の数
        """
        def log(msg):
            print(msg)
            if log_callback:
                log_callback(msg)

        if not self.driver:
            return 0
            
        log("🔍 画像の保存処理を開始します...")
        saved_count = 0
        
        try:
            # 最新のHTMLを取得
            html_content = self.get_page_source()
            
            # BeautifulSoupでパース
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # 会話コンテナを取得
            containers = soup.select('div.conversation-container')
            log(f"🔍 解析対象の会話ブロック数 (conversation-container): {len(containers)}")
            
            if len(containers) == 0:
                log("⚠️ 会話ブロックが見つかりませんでした。HTML構造が変わった可能性があります。")
                # デバッグ用にHTMLの一部を出力
                log(f"HTML Preview (first 500 chars): {html_content[:500]}")
            
            # タスクをプロンプトで検索しやすいように整理
            task_map = {}
            for task in tasks:
                p = task.get('prompt', '').strip()
                if p:
                    if p not in task_map:
                        task_map[p] = []
                    task_map[p].append(task)
            
            log(f"📋 待機中のタスク数: {len(tasks)} (ユニークなプロンプト数: {len(task_map)})")

            # 会話履歴を走査
            for i, container in enumerate(containers):
                log(f"--- Block {i+1} ---")
                
                # プロンプトの取得
                query_elem = container.select_one('p.query-text-line')
                if not query_elem:
                    # 代替セレクタを試す
                    user_query_content = container.select_one('user-query-content')
                    if user_query_content:
                        prompt_text = user_query_content.get_text().strip()
                        log(f"  (user-query-contentから取得): {prompt_text[:30]}...")
                    else:
                        log("  ⚠️ プロンプト要素が見つかりませんでした (p.query-text-line)")
                        continue
                else:
                    prompt_text = query_elem.get_text().strip()
                
                log(f"  🗣️ プロンプト: {prompt_text[:50]}{'...' if len(prompt_text)>50 else ''}")
                
                # 画像URLの取得
                img_elem = container.select_one('button.image-button img')
                img_url = None
                
                if img_elem:
                    img_url = img_elem.get('src')
                    log(f"  🖼️ 画像URL: Found ({img_url})") # Full URL logging
                else:
                    log("  ⚠️ 画像要素が見つかりませんでした (button.image-button img)")
                    # コンテナ内のimgタグを全てリストアップしてみる（デバッグ用）
                    all_imgs = container.select('img')
                    if all_imgs:
                        log(f"    (参考) ブロック内の他のimgタグ数: {len(all_imgs)}")
                        for idx, img in enumerate(all_imgs):
                            log(f"      img[{idx}] src: {img.get('src', '')[:30]}... class: {img.get('class')}")
                
                # プロンプト照合
                matched_tasks = task_map.get(prompt_text)
                
                if matched_tasks:
                    log(f"  ✅ プロンプト一致！ (残タスク: {len(matched_tasks)})")
                    
                    if img_url:
                        # タスクを消費して保存
                        task = matched_tasks.pop(0)
                        if not matched_tasks:
                            del task_map[prompt_text]
                            
                        save_dir = task.get('保存場所') or task.get('save_path', '')
                        filename = task.get('名前') or task.get('filename', '')
                        
                        if not filename.endswith('.png'):
                            filename += '.png'
                            
                        full_path = os.path.join(save_dir, filename)
                        
                        # ディレクトリ作成
                        os.makedirs(save_dir, exist_ok=True)
                        
                        # ダウンロード (ブラウザ経由で実行することで403回避)
                        try:
                            log(f"  📥 ダウンロード中: {filename}")
                            if self._download_image_via_browser(img_url, full_path):
                                log(f"  ✅ 保存完了: {full_path}")

                                # ロゴを適用（絶対パス使用）
                                if logo_path:
                                    # 絶対パスに変換
                                    abs_logo_path = os.path.abspath(logo_path)
                                    abs_image_path = os.path.abspath(full_path)

                                    log(f"  [DEBUG] logo_path = {abs_logo_path}")
                                    log(f"  [DEBUG] image_path = {abs_image_path}")

                                    if os.path.exists(abs_logo_path):
                                        log(f"  🎨 ロゴを適用中: {os.path.basename(abs_logo_path)}")

                                        # log_callbackを渡してadd_logo_to_imageを呼ぶ
                                        result = self.add_logo_to_image(abs_image_path, abs_logo_path, log_callback=log_callback)

                                        if result:
                                            log(f"  ✅ ロゴ適用完了")
                                        else:
                                            log(f"  ⚠️ ロゴ適用失敗（詳細は上記ログ参照）")
                                    else:
                                        log(f"  ⚠️ ロゴファイルが存在しません: {abs_logo_path}")
                                else:
                                    log(f"  [DEBUG] ロゴなし - スキップ")

                                saved_count += 1
                            else:
                                log(f"  ❌ ダウンロード失敗: ブラウザからのデータ取得に失敗")
                        except Exception as e:
                            log(f"  ❌ 保存エラー: {e}")
                    else:
                        log("  ⚠️ プロンプトは一致しましたが、画像URLがありません")
                else:
                    # 不一致の理由を簡易チェック
                    found_partial = False
                    for t_prompt in task_map.keys():
                        if prompt_text in t_prompt or t_prompt in prompt_text:
                            log(f"  ⚠️ 完全一致しませんでしたが、似ているプロンプトがあります: {t_prompt[:30]}...")
                            found_partial = True
                            break
                    if not found_partial:
                        log("  ⚠️ 一致するタスクはありません")

            if saved_count == 0:
                log("⚠️ 保存対象の画像が見つかりませんでした")
                
        except Exception as e:
            log(f"❌ 自動保存処理中にエラー: {e}")
            import traceback
            traceback.print_exc()
            
        return saved_count

    def cleanup(self):
        """ブラウザを閉じる"""
        if self.driver:
            try:
                print("\nブラウザを閉じています...")
                self.driver.quit()
                print("✓ ブラウザを閉じました")
            except Exception as e:
                print(f"ブラウザのクローズ中にエラー: {e}")

    def add_logo_to_image(self, image_path: str, logo_path: str, log_callback=None) -> bool:
        """
        画像にロゴを重ねる

        Args:
            image_path: 元画像のパス（絶対パス推奨）
            logo_path: ロゴ画像のパス（絶対パス推奨）
            log_callback: ログ出力用コールバック関数

        Returns:
            成功したらTrue
        """
        def log(msg):
            """ログ出力（log_callbackがあればそれを使い、なければprint）"""
            if log_callback:
                log_callback(msg)
            else:
                print(msg)

        try:
            # 絶対パスに変換
            image_path = os.path.abspath(image_path)
            logo_path = os.path.abspath(logo_path)

            log(f"  [DEBUG] ロゴ適用開始")
            log(f"  [DEBUG] 元画像パス: {image_path}")
            log(f"  [DEBUG] ロゴパス: {logo_path}")

            # ファイルの存在確認
            if not os.path.exists(image_path):
                log(f"  [ERROR] 元画像が存在しません: {image_path}")
                return False

            if not os.path.exists(logo_path):
                log(f"  [ERROR] ロゴ画像が存在しません: {logo_path}")
                return False

            log(f"  [DEBUG] ファイル存在確認OK")

            # 元画像を開く
            log(f"  [DEBUG] 元画像を読み込み中...")
            base_image = Image.open(image_path)
            base_width, base_height = base_image.size
            log(f"  [DEBUG] 元画像サイズ: {base_width}x{base_height}")

            # ロゴを開く
            log(f"  [DEBUG] ロゴ画像を読み込み中...")
            logo = Image.open(logo_path)
            log(f"  [DEBUG] ロゴサイズ: {logo.width}x{logo.height}")

            # ロゴのサイズを元画像の5%に調整（幅基準）
            logo_target_width = int(base_width * 0.05)

            # 幅が1px以下にならないように
            if logo_target_width < 1:
                logo_target_width = 1

            # アスペクト比を維持してリサイズ
            aspect_ratio = logo.height / logo.width
            logo_target_height = int(logo_target_width * aspect_ratio)
            log(f"  [DEBUG] リサイズ後のロゴサイズ: {logo_target_width}x{logo_target_height}")

            log(f"  [DEBUG] ロゴをリサイズ中...")
            resized_logo = logo.resize((logo_target_width, logo_target_height), Image.Resampling.LANCZOS)

            # 右下の位置を計算（右と下に2%のマージン）
            margin_right = int(base_width * 0.02)
            margin_bottom = int(base_height * 0.02)

            x_position = base_width - logo_target_width - margin_right
            y_position = base_height - logo_target_height - margin_bottom
            log(f"  [DEBUG] 配置位置: ({x_position}, {y_position})")

            # RGBAモードに変換（透明度対応）して合成
            log(f"  [DEBUG] 画像モード変換中...")
            if base_image.mode != 'RGBA':
                base_image = base_image.convert('RGBA')
                log(f"  [DEBUG] 元画像をRGBAに変換しました")

            # ロゴもRGBAにする
            if resized_logo.mode != 'RGBA':
                resized_logo = resized_logo.convert('RGBA')
                log(f"  [DEBUG] ロゴをRGBAに変換しました")

            # ロゴを重ねる (maskとして自分自身を指定することで透明部分を考慮)
            log(f"  [DEBUG] ロゴを合成中...")
            base_image.paste(resized_logo, (x_position, y_position), resized_logo)

            # 保存 (元のファイルを上書き)
            log(f"  [DEBUG] 画像を保存中: {image_path}")
            base_image.save(image_path, 'PNG')

            log(f"  [DEBUG] ロゴ適用完了！")
            return True

        except Exception as e:
            log(f"  [ERROR] ロゴ追加エラー: {type(e).__name__}: {e}")
            import traceback
            error_details = traceback.format_exc()
            log(f"  [ERROR] トレースバック:")
            for line in error_details.split('\n'):
                if line.strip():
                    log(f"  {line}")
            return False

    def _download_image_via_browser(self, url: str, save_path: str) -> bool:
        """
        堅牢な画像ダウンロード処理 (Multi-Strategy)
        
        戦略順序:
        1. Requests with Cookies: 
           SeleniumのCookieとUAを使ってPythonのrequestsでDL。最も確実。
        2. New Tab + Base64:
           新しいタブで画像を開き、JSでBase64化して取得。ブラウザのレンダリングを使用。
        3. Canvas Capture (Fallback):
           現在のページ内でCanvas描画を試みる（CORS制限を受けやすい）。
        """
        if not self.driver:
            return False
            
        print(f"📥 ダウンロード開始: {url[:30]}... -> {save_path}")
        
        # --- Strategy 1: Requests with Cookies ---
        try:
            print("  👉 Strategy 1: Python requests with Selenium cookies")
            session = requests.Session()
            
            # クッキーのコピー
            cookies = self.driver.get_cookies()
            for cookie in cookies:
                session.cookies.set(cookie['name'], cookie['value'])
                
            # ヘッダーの設定 (User-Agentは必須)
            headers = {
                "User-Agent": self.driver.execute_script("return navigator.userAgent;"),
                "Referer": "https://gemini.google.com/",
            }
            
            response = session.get(url, headers=headers, stream=True, timeout=30)
            if response.status_code == 200:
                with open(save_path, 'wb') as f:
                    for chunk in response.iter_content(1024):
                        f.write(chunk)
                print("  ✅ Strategy 1 Success!")
                return True
            else:
                print(f"  ❌ Strategy 1 Failed: Status {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ Strategy 1 Error: {e}")


        # --- Strategy 2: New Tab + Base64 ---
        try:
            print("  👉 Strategy 2: Open in New Tab & Capture")
            # 新しいタブを開く
            self.driver.execute_script("window.open('');")
            # タブ切り替え
            self.driver.switch_to.window(self.driver.window_handles[-1])
            
            try:
                # 画像URLに移動
                self.driver.get(url)
                # 画像が表示されるのを少し待つ
                time.sleep(2)
                
                # JSでBase64取得
                script = """
                var callback = arguments[0];
                var img = document.querySelector('img');
                if (!img) {
                    callback("ERROR: No img tag found (maybe redirected?)");
                    return;
                }
                
                try {
                    var canvas = document.createElement('canvas');
                    canvas.width = img.naturalWidth;
                    canvas.height = img.naturalHeight;
                    
                    var ctx = canvas.getContext('2d');
                    ctx.drawImage(img, 0, 0);
                    
                    var dataURL = canvas.toDataURL('image/png');
                    callback(dataURL);
                } catch(e) {
                    callback("ERROR: " + e.toString());
                }
                """
                result = self.driver.execute_async_script(script)
                
                if isinstance(result, str) and result.startswith('data:image'):
                    if 'base64,' in result:
                        _, encoded = result.split('base64,', 1)
                    else:
                        _, encoded = result.split(',', 1)
                    data = base64.b64decode(encoded)
                    with open(save_path, 'wb') as f:
                        f.write(data)
                    print("  ✅ Strategy 2 Success!")
                    result_bool = True
                else:
                    print(f"  ❌ Strategy 2 Failed: {result}")
                    result_bool = False
                    
            finally:
                # タブを閉じて元のタブに戻る
                self.driver.close()
                self.driver.switch_to.window(self.driver.window_handles[0])
                
            if result_bool:
                return True

        except Exception as e:
            print(f"  ❌ Strategy 2 Error: {e}")
            # エラー時も確実に元のタブに戻す
            try:
                if len(self.driver.window_handles) > 1:
                    self.driver.switch_to.window(self.driver.window_handles[0])
            except:
                pass


        # --- Strategy 3: Previous Canvas/Fetch (Fallback) ---
        print("  👉 Strategy 3: Existing DOM Canvas/Fetch Fallback")
        # 以前の実装とほぼ同じ（省略せず再実装）
        try:
             # JavaScriptで画像データを取得
            script = """
            var targetUrl = arguments[0];
            var callback = arguments[1];
            
            async function toBase64(blob) {
                return new Promise((resolve, reject) => {
                    var reader = new FileReader();
                    reader.onload = () => resolve(reader.result);
                    reader.onerror = reject;
                    reader.readAsDataURL(blob);
                });
            }
            
            async function captureImage() {
                try {
                    // fetch API で取得 (no-cors等を追加して悪あがき)
                    // Googleの画像はno-corsだとopaque responseになり中身が読めない可能性大だが一応
                    const response = await fetch(targetUrl, {credentials: 'include'}); 
                    
                    if (!response.ok) throw new Error("Fetch failed: " + response.status);
                    
                    const blob = await response.blob();
                    const base64 = await toBase64(blob);
                    callback(base64);
                    
                } catch (err) {
                    callback("ERROR: " + err.toString());
                }
            }
            captureImage();
            """
            result = self.driver.execute_async_script(script, url)
            
            if isinstance(result, str) and result.startswith('data:image'):
                if 'base64,' in result:
                    _, encoded = result.split('base64,', 1)
                else:
                    _, encoded = result.split(',', 1)
                data = base64.b64decode(encoded)
                with open(save_path, 'wb') as f:
                    f.write(data)
                print("  ✅ Strategy 3 Success!")
                return True
            else:
                print(f"  ❌ Strategy 3 Failed: {result}")
                
        except Exception as e:
            print(f"  ❌ Strategy 3 Error: {e}")

        return False

    def download_image_direct(self, url: str, save_path: str) -> bool:
        """外部から呼び出し可能なダウンロードメソッド（テスト用）"""
        return self._download_image_via_browser(url, save_path)

    def goto_url(self, url: str) -> bool:
        """指定したURLに移動する"""
        if self.driver:
            try:
                print(f"🔗 URL移動: {url}")
                self.driver.get(url)
                return True
            except Exception as e:
                print(f"❌ URL移動エラー: {e}")
        return False

    def run(self):
        """メイン処理"""
        try:
            # 設定を読み込む
            config = self.load_config()

            # ブラウザをセットアップ
            if not self.setup_browser():
                print("✗ ブラウザの起動に失敗しました")
                return

            # ログイン確認
            if not self.check_login():
                print("✗ ログインに失敗しました")
                return

            # 各タスクを実行
            print(f"\n=== Step 3: 画像生成を開始します ({len(config)}件) ===")

            success_count = 0
            fail_count = 0

            for i, task in enumerate(config, 1):
                print(f"\n{'='*60}")
                print(f"タスク {i}/{len(config)}")
                print(f"{'='*60}")

                prompt = task.get('prompt', '')
                save_path = task.get('保存場所', '')
                filename = task.get('名前', '')

                # ファイル名から拡張子を除去
                if filename.endswith('.png'):
                    filename = filename[:-4]

                if not prompt or not save_path or not filename:
                    print("✗ エラー: 必須項目が不足しています")
                    print(f"  prompt: {prompt}")
                    print(f"  保存場所: {save_path}")
                    print(f"  名前: {filename}")
                    fail_count += 1
                    continue

                # 画像を生成
                if self.generate_image(prompt, save_path, filename):
                    success_count += 1
                    print(f"✓ タスク {i} 完了")
                else:
                    fail_count += 1
                    print(f"✗ タスク {i} 失敗")

                # 次のタスクまで少し待機
                if i < len(config):
                    print("\n次のタスクまで5秒待機します...")
                    time.sleep(5)

            # 結果サマリー
            print(f"\n{'='*60}")
            print("=== 処理完了 ===")
            print(f"{'='*60}")
            print(f"成功: {success_count}件")
            print(f"失敗: {fail_count}件")
            print(f"合計: {len(config)}件")

        except KeyboardInterrupt:
            print("\n\n中断されました")
        except Exception as e:
            print(f"\n✗ エラー: {e}")
            import traceback
            traceback.print_exc()
        finally:
            # ブラウザは開いたままにする（セッション保持のため）
            if self.driver:
                print("\n✓ 処理完了（ブラウザは開いたままです）")
                # ブラウザを閉じない（コメントアウト）
                # try:
                #     self.driver.quit()
                # except:
                #     pass

def main():
    """メイン関数"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Gemini画像自動生成ツール（検出回避 + セッション保存）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # 基本的な使用方法（セッション保存有効）
  python3 gemini_image_generator.py config.json

  # ヘッドレスモード
  python3 gemini_image_generator.py config.json --headless

  # カスタムプロファイルディレクトリを指定
  python3 gemini_image_generator.py config.json --profile-dir ~/my-gemini-profile

特徴:
  - undetected-chromedriverを使用し、自動化検出を完全に回避
  - セッション/クッキーを保存し、次回からログイン不要
  - Googleのログイン制限をバイパス
  - より安定した動作
        """
    )

    parser.add_argument('config', help='設定JSONファイルのパス')
    parser.add_argument('--headless', action='store_true', help='ヘッドレスモードで実行')
    parser.add_argument('--profile-dir', type=str, help='プロファイルディレクトリ（デフォルト: ~/.gemini-bot-profile）')

    args = parser.parse_args()

    # プロファイルディレクトリの確認
    if args.profile_dir:
        profile_dir = os.path.expanduser(args.profile_dir)
        print(f"📁 カスタムプロファイルを使用: {profile_dir}")
    else:
        profile_dir = None  # デフォルトを使用

    # ジェネレーターを実行
    generator = GeminiImageGenerator(
        args.config,
        headless=args.headless,
        profile_dir=profile_dir
    )
    generator.run()

if __name__ == '__main__':
    main()
