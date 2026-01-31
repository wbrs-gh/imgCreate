# Gemini画像自動生成ツール

JSONファイルで指定したプロンプトを使用して、Gemini（nanobanana-pro）で画像を自動生成し、フルサイズで指定の場所に保存するツールです。

[![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)](https://github.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## 🌍 どこでも動作します

**このツールは、Python 3.7以上とGoogle Chromeがあれば、どんな環境でも動作します。**

- 💻 macOS、Linux、Windows対応
- 📦 Python以外の追加インストール不要
- 🚀 簡単セットアップ（3分で完了）

### 📚 OS別セットアップガイド

- **Windows**: [WINDOWS_SETUP.md](WINDOWS_SETUP.md) - Windows専用の詳細ガイド
- **macOS/Linux**: このREADMEの「事前準備」セクションを参照

## ✨ 特徴

- ✅ **Googleの自動化検出を完全に回避**（undetected-chromedriver使用）
- ✅ **「このブラウザは安全でない」エラーが出ない**
- ✅ **セッション保存で2回目以降はログイン不要**
- ✅ **フルサイズ画像のダウンロード対応**
- ✅ **複数画像の連続生成に対応**
- ✅ **より安定した動作**

## 機能

- JSONファイルから複数の画像生成タスクを読み込み
- Chromeブラウザを自動操作してGeminiにアクセス
- ログイン状態の確認（未ログインの場合は手動ログインを促す）
- 画像生成モードの自動選択
- 各プロンプトで画像を自動生成（60秒固定待機）
- 生成された画像をフルサイズでダウンロード
- 指定の場所に指定の名前で保存（PNG形式）
- 成功/失敗の判定と結果レポート
- 処理完了後もブラウザを開いたまま（セッション保持）

## システム要件

### 対応環境

✅ **このツールは、Python 3.7以上とGoogle Chromeがインストールされていれば、どの環境でも動作します。**

| 項目 | 要件 | 備考 |
|------|------|------|
| **Python** | Python 3.7以上（推奨: 3.8以上） | `python3 --version`で確認 |
| **Google Chrome** | 最新版を推奨 | 必須（自動でドライバーをダウンロード） |
| **OS** | macOS, Linux, Windows | クロスプラットフォーム対応 |
| **インターネット** | 安定したインターネット接続 | Gemini APIアクセスに必要 |
| **Googleアカウント** | Geminiにアクセス可能なアカウント | 無料アカウントでOK |
| **追加インストール** | なし | Python以外の追加インストール不要 |

### Pythonライブラリ

以下のライブラリが自動的にインストールされます：
- `undetected-chromedriver` >= 3.5.5（自動化検出回避）
- `selenium` >= 4.16.0（ブラウザ自動操作）
- `Pillow` >= 11.0.0（画像処理）
- `webdriver-manager` >= 4.0.1（ドライバー管理）

## 事前準備

### 1. Pythonのインストール

#### macOS
```bash
# Homebrewでインストール
brew install python3

# バージョン確認
python3 --version
```

#### Linux（Ubuntu/Debian）
```bash
sudo apt update
sudo apt install python3 python3-pip

# バージョン確認
python3 --version
```

#### Windows
[Python公式サイト](https://www.python.org/downloads/)からインストーラーをダウンロードしてインストール

### 2. Google Chromeのインストール

#### macOS/Windows
[Google Chrome公式サイト](https://www.google.com/chrome/)からダウンロードしてインストール

#### Linux（Ubuntu/Debian）
```bash
wget https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
sudo dpkg -i google-chrome-stable_current_amd64.deb
sudo apt-get install -f
```

### 3. このツールのセットアップ

```bash
# プロジェクトディレクトリに移動
cd /path/to/nanobanana_auto

# Pythonライブラリをインストール
pip3 install -r requirements.txt
```

**注意**:
- `pip3`が見つからない場合は`pip`を使用してください
- 仮想環境の使用を推奨します（`python3 -m venv venv`）

## 使い方

### 1. 設定ファイル（JSON）を作成

```json
[
    {
        "保存場所": "/Users/webteko/Dropbox/PJ/",
        "名前": "image01",
        "prompt": "美しい夕日の海の風景"
    },
    {
        "保存場所": "/Users/webteko/Dropbox/PJ/",
        "名前": "image02",
        "prompt": "かわいい猫のイラスト"
    },
    {
        "保存場所": "/Users/webteko/Dropbox/PJ/images/",
        "名前": "image03",
        "prompt": "未来的な都市の風景"
    }
]
```

### 2. スクリプトを実行

**方法A: シェルスクリプトで実行（推奨）**
```bash
./run.sh
```

**方法B: コマンドラインで直接実行**
```bash
# 基本実行
python3 gemini_image_generator.py config.json

# ヘッドレスモード
python3 gemini_image_generator.py config.json --headless

# カスタムプロファイル使用
python3 gemini_image_generator.py config.json --profile-dir ~/my-profile
```

### 3. ログイン確認

初回実行時、Geminiにログインしていない場合は、ブラウザウィンドウでログインするよう促されます。

**ログイン手順:**
1. 自動的にChromeブラウザが起動します
2. Geminiのページが開きます
3. ログインダイアログが表示されます（macOSの場合）
4. ブラウザでGoogleアカウントにログイン
5. ログイン完了後、ダイアログの「OK」をクリック
6. 処理が自動的に続行されます

**2回目以降:**
- セッションが保存されているため、ログインは不要です
- すぐに画像生成が開始されます

### 4. 画像生成と保存

スクリプトが自動的に以下を実行します：

1. **画像生成モードを選択**（自動）
   - 「画像を作成」ボタンを自動クリック
   - ページ更新を待機（10秒）

2. **プロンプトを入力**
   - 人間らしい速度で1文字ずつ入力

3. **送信して待機**
   - プロンプトを送信
   - 60秒固定待機（残り10秒、5秒でカウントダウン表示）
   - さらに最大120秒、画像生成完了を確認

4. **フルサイズでダウンロード**
   - ダウンロードボタンを自動クリック
   - フルサイズ画像をダウンロード

5. **保存**
   - 指定の場所に指定の名前で保存（PNG形式）

6. **次のタスクへ**
   - 5秒待機後、次の画像生成を開始

### 5. 処理完了

全タスク完了後：
- **ブラウザは開いたまま**になります（セッション保持のため）
- 成功/失敗の件数が表示されます
- 手動でブラウザを閉じることができます

## JSONファイルの形式

```json
[
    {
        "保存場所": "画像を保存するディレクトリの絶対パス",
        "名前": "ファイル名（拡張子なし）",
        "prompt": "Geminiに送信する画像生成プロンプト"
    }
]
```

- **保存場所**: 画像を保存するディレクトリ（存在しない場合は自動作成）
- **名前**: ファイル名（拡張子は不要、自動的に.pngが付きます）
- **prompt**: 画像生成のためのプロンプト

## 注意事項

1. **インターネット接続**: Geminiへのアクセスにはインターネット接続が必要です
2. **Googleアカウント**: Geminiを使用するにはGoogleアカウントでのログインが必要です
3. **画像生成時間**: 画像生成には時間がかかる場合があります（通常10〜60秒）
4. **エラー処理**: 画像生成に失敗した場合でも、次のタスクに進みます
5. **保存形式**: 画像はPNG形式で保存されます

### 💡 初回実行時

初回実行時のみ、ブラウザでGeminiにログインする必要があります。
ログイン完了後、ターミナルで `y` と入力すれば、次回からは自動的にログイン済みになります。

## コマンドラインオプション

```bash
python3 gemini_image_generator.py <config.json> [オプション]
```

| オプション | 説明 |
|-----------|------|
| `--headless` | ヘッドレスモードで実行（画面非表示） |
| `--profile-dir <パス>` | カスタムプロファイルディレクトリを指定 |

**例:**
```bash
# ヘッドレスモードで実行
python3 gemini_image_generator.py config.json --headless

# カスタムプロファイルを使用
python3 gemini_image_generator.py config.json --profile-dir ~/my-gemini-profile
```

## トラブルシューティング

### Pythonが見つからない

```bash
# Python 3がインストールされているか確認
python3 --version

# pip3がインストールされているか確認
pip3 --version
```

インストールされていない場合は「事前準備」セクションを参照してください。

### Google Chromeが見つからない

**macOS:**
- アプリケーションフォルダにChromeがインストールされているか確認
- [Google Chrome](https://www.google.com/chrome/)からダウンロード

**Linux:**
```bash
# Chromeがインストールされているか確認
google-chrome --version

# インストールされていない場合
wget https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
sudo dpkg -i google-chrome-stable_current_amd64.deb
```

**Windows:**
- [Google Chrome](https://www.google.com/chrome/)からダウンロードしてインストール

### ライブラリのインストールエラー

```bash
# pipを最新版にアップデート
pip3 install --upgrade pip

# requirements.txtを再インストール
pip3 install -r requirements.txt --upgrade
```

### ログインできない

1. ブラウザウィンドウで手動ログイン
2. ログイン完了後、ダイアログの「OK」をクリック
3. それでも失敗する場合は、プロファイルをクリア:
   ```bash
   rm -rf ~/.gemini-bot-profile
   ```
4. 再実行してログインし直す

### 画像が保存されない

**原因1: 保存先ディレクトリの権限**
```bash
# 書き込み権限を確認
ls -la /path/to/save/directory

# 権限がない場合は付与
chmod 755 /path/to/save/directory
```

**原因2: ダウンロードボタンが見つからない**
- ダウンロードボタンが見つからない場合は、スクリーンショット方式にフォールバックします
- スクリーンショット方式は表示サイズで保存されます（フルサイズではない）

**原因3: パスが間違っている**
- JSONファイルのパスを確認
- 絶対パスを使用することを推奨

### タイムアウトエラー

**原因:**
- 画像生成に180秒以上（60秒固定待機 + 120秒完成確認）かかる場合

**対処法:**
1. プロンプトを簡潔にする
2. インターネット接続を確認
3. もう一度実行する

### stale element referenceエラー

このエラーは修正済みです。画像生成ボタンクリック後、10秒待機してから入力欄を再取得します。

### Permission Denied エラー

```bash
# 実行権限を付与
chmod +x run.sh
chmod +x gemini_image_generator.py
```

## よくある質問（FAQ）

### Q1. どのOSで動作しますか？

A. macOS、Linux、Windowsで動作します。Python 3.7以上とGoogle Chromeがインストールされていれば動作します。

### Q2. ヘッドレスモード（画面非表示）で実行できますか？

A. はい、`--headless`オプションを使用できます：
```bash
python3 gemini_image_generator.py config.json --headless
```

### Q3. 複数のGoogleアカウントを使い分けられますか？

A. はい、`--profile-dir`オプションで異なるプロファイルを指定できます：
```bash
# アカウントA用
python3 gemini_image_generator.py config.json --profile-dir ~/profile-a

# アカウントB用
python3 gemini_image_generator.py config.json --profile-dir ~/profile-b
```

### Q4. 画像生成に失敗した場合はどうなりますか？

A. 失敗したタスクをスキップして次のタスクに進みます。最後に成功/失敗の件数が表示されます。

### Q5. 処理完了後、ブラウザは自動で閉じますか？

A. いいえ、セッション保持のため開いたままです。手動で閉じることができます。

### Q6. 画像のサイズは指定できますか？

A. 現在、サイズ指定には対応していません。Geminiのデフォルトサイズ（プロンプトに「横長」「縦長」などを含めることで調整可能）で保存されます。

### Q7. 何枚まで連続生成できますか？

A. JSONファイルに記載したタスク数だけ生成できます。制限はありません。

### Q8. エラーが出た場合のデバッグ方法は？

A. `/tmp/gemini_*.png`にデバッグ用のスクリーンショットが保存されます。このファイルで状況を確認できます。

## 実行例

### 基本的な使い方

```bash
# run.shで実行（対話式）
./run.sh

# config.jsonを直接指定
python3 gemini_image_generator.py config.json

# test_config.jsonでテスト
python3 gemini_image_generator.py test_config.json
```

### 出力例

```
=========================================
  Gemini画像自動生成ツール
  （検出回避 + セッション保存）
=========================================

=== Step 1: ブラウザを起動しています... ===
✓ 既存のプロファイルを使用: /Users/user/.gemini-bot-profile
✓ ブラウザを起動しました（検出回避モード有効）

=== Step 2: Geminiにアクセスしています... ===
✓ Geminiを開きました

=== Step 3: ログイン状態を確認しています... ===
✓ ログイン済みです

============================================================
タスク 1/3
============================================================

--- 画像生成開始 ---
プロンプト: 美しい夕日の海の風景
保存先: /Users/user/images/sunset

✓ 入力欄を見つけました
画像生成モードを選択しています...
✓ 画像生成モードを選択しました
送信前の既存画像を記録しています...
  既存画像: 0個
プロンプトを入力しています...
✓ プロンプトを入力: 美しい夕日の海の風景...
送信しています...
画像生成を待っています（最低60秒待機）...
残り10秒...
残り5秒...
✓ 60秒経過しました。画像の完成を確認します...
新しい画像検出: 1枚

✓ 画像生成完了を確認しました（新しい画像: 1枚）
画像をフルサイズでダウンロードしています...
  保存対象の画像を特定: 1024x768px
  ダウンロードボタンを発見しました
  ダウンロードボタンをクリック...
  ✓ ダウンロード完了: image_12345.png
✓ フルサイズ画像を保存しました: /Users/user/images/sunset.png (2456789 bytes)
✓ タスク 1 完了

============================================================
=== 処理完了 ===
============================================================
成功: 3件
失敗: 0件
合計: 3件

✓ 処理完了（ブラウザは開いたままです）
```

## サンプル設定ファイル

`config.json`と`test_config.json`にサンプルが含まれています。

## 技術仕様

- **言語**: Python 3.7+
- **自動化**: Selenium + undetected-chromedriver
- **ブラウザ**: Google Chrome（最新版）
- **画像形式**: PNG
- **セッション保存**: Chrome User Data Directory方式
- **待機時間**: 60秒固定 + 最大120秒動的待機

## 更新履歴

- **2026-01-23**: 初版リリース
  - undetected-chromedriver採用
  - セッション保存機能
  - フルサイズダウンロード対応
  - 60秒固定待機
  - stale element referenceエラー修正
  - ブラウザを開いたまま維持

## ライセンス

MIT License

## 作成者

Claude Code

## サポート

問題が発生した場合は、以下を確認してください：
1. Python 3.7以上がインストールされているか
2. Google Chromeがインストールされているか
3. `requirements.txt`のライブラリがインストールされているか
4. インターネット接続が安定しているか
5. Googleアカウントでログインできるか
