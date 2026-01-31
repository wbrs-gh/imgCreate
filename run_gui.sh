#!/bin/bash
# Gemini画像生成ツール GUI版 起動スクリプト

echo "🚀 Gemini画像生成ツール GUIを起動します..."

# スクリプトのディレクトリに移動
cd "$(dirname "$0")"

# Python3が存在するか確認
if ! command -v python3 &> /dev/null; then
    echo "❌ エラー: Python3がインストールされていません"
    exit 1
fi

# 必要なライブラリがインストールされているか確認
echo "📦 依存関係を確認中..."
python3 -c "import tkinter" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ エラー: tkinterがインストールされていません"
    echo "以下のコマンドでインストールしてください:"
    echo "  brew install python-tk"
    exit 1
fi

# GUIを起動
echo "✨ GUIを起動しています..."
python3 gui_launcher.py

echo "👋 終了しました"
echo ""
echo "ウインドウを閉じるには何かキーを押してください..."
read -n 1 -s -r
