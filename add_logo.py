#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
画像にロゴを重ねるスクリプト
logoディレクトリ内の選択されたロゴ画像を、対象画像の右下に重ねて保存します
画像のサイズ変換は行いません
"""

from PIL import Image
import glob
import os
import sys
import urllib.request
from io import BytesIO

def get_logo_selection():
    """logoディレクトリからロゴを選択、またはURL指定させる"""
    logo_dir = "logo"
    
    # 画像ファイルの拡張子
    extensions = ['*.png', '*.jpg', '*.jpeg', '*.PNG', '*.JPG', '*.JPEG']
    logo_files = []
    if os.path.isdir(logo_dir):
        for ext in extensions:
            logo_files.extend(glob.glob(os.path.join(logo_dir, ext)))
        logo_files = sorted(logo_files)
    else:
        print(f"注意: ディレクトリ '{logo_dir}' が見つかりません。")

    print("\n--- ロゴ選択 ---")
    print("0: ロゴなし (終了)")
    for i, file_path in enumerate(logo_files):
        print(f"{i + 1}: {os.path.basename(file_path)}")
    print("u: URLで指定")
    print("----------------")

    while True:
        choice = input("選択してください (qで終了): ").strip()
        
        if choice.lower() == 'q':
            return None
        
        if choice == '0':
            print("ロゴなしが選択されました。終了します。")
            return None

        if choice.lower() == 'u':
            url = input("ロゴ画像のURLを入力してください: ").strip()
            if not url:
                print("URLが入力されませんでした。")
                continue
            return url  # URLを返す

        try:
            index = int(choice) - 1
            if 0 <= index < len(logo_files):
                return logo_files[index]
            else:
                print("無効な番号です。もう一度入力してください。")
        except ValueError:
            print("番号または 'u' を入力してください。")

def add_logo_to_images():
    """選択されたロゴを画像に重ねる"""

    # ロゴを選択
    logo_input = get_logo_selection()
    if not logo_input:
        return

    # URLかファイルパスか判定して画像を読み込む
    try:
        if logo_input.startswith("http://") or logo_input.startswith("https://"):
            print(f"URLから画像をダウンロード中: {logo_input}")
            # User-Agentを設定しないと拒否されるサイトがあるため設定
            req = urllib.request.Request(
                logo_input, 
                data=None, 
                headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36'}
            )
            with urllib.request.urlopen(req) as response:
                image_data = response.read()
                logo = Image.open(BytesIO(image_data))
                print("画像のダウンロードに成功しました。")
        else:
            print(f"\n選択されたロゴ: {os.path.basename(logo_input)}")
            logo = Image.open(logo_input)
    except Exception as e:
        print(f"ロゴ画像の読み込みに失敗しました: {e}")
        return

    # カレントディレクトリのpngファイルを取得 (logoディレクトリの中身は対象外)
    # outputなどで出力された画像を対象とする想定
    all_png_files = glob.glob("*.png")
    
    # 自身のスクリプトで使用するロゴなどがカレントにあった場合の除外用
    # logo_inputがURLの場合は除外判定できない（そもそもファイルじゃない）のでパス
    target_files = []
    for f in all_png_files:
        # 入力がファイルパスの場合は、自分自身を除外
        if not (logo_input.startswith("http") or logo_input.startswith("https")):
             if os.path.basename(f) == os.path.basename(logo_input):
                 continue
        target_files.append(f)
    
    target_files = sorted(target_files)

    if not target_files:
        print("エラー: 処理対象の画像ファイル(*.png)が見つかりません")
        return

    print(f"処理対象: {len(target_files)}個の画像")
    print("機能: ロゴ追加（サイズ5%、マージン2%）※画像リサイズなし\n")

    for image_path in target_files:
        try:
            # 元画像を開く
            base_image = Image.open(image_path)
            base_width, base_height = base_image.size

            # ロゴのサイズを元画像の5%に調整（幅基準）
            # 元画像の短辺の5%くらいが妥当な場合もあるが、要件通り「サイズ5%」を幅基準5%と解釈して実装
            # もし長辺基準や面積比などがよければ調整可能
            logo_target_width = int(base_width * 0.05)
            
            # 幅が1px以下にならないように
            if logo_target_width < 1:
                logo_target_width = 1

            # アスペクト比を維持してリサイズ
            aspect_ratio = logo.height / logo.width
            logo_target_height = int(logo_target_width * aspect_ratio)

            resized_logo = logo.resize((logo_target_width, logo_target_height), Image.Resampling.LANCZOS)

            # 右下の位置を計算（右と下に少しスペースを持たせる）
            margin_right = int(base_width * 0.02)  # 右側に2%のマージン
            margin_bottom = int(base_height * 0.02)  # 下側に2%のマージン

            x_position = base_width - logo_target_width - margin_right
            y_position = base_height - logo_target_height - margin_bottom

            # RGBAモードに変換（透明度対応）して合成
            if base_image.mode != 'RGBA':
                base_image = base_image.convert('RGBA')
            
            # ロゴもRGBAにする
            if resized_logo.mode != 'RGBA':
                resized_logo = resized_logo.convert('RGBA')

            # ロゴを重ねる (maskとして自分自身を指定することで透明部分を考慮)
            base_image.paste(resized_logo, (x_position, y_position), resized_logo)

            # 保存 (元のファイル名で上書き保存、形式はPNG)
            # 元がPNGでない場合も考慮するならファイル名変更が必要だが、今回はglob("*.png")なのでそのまま保存
            base_image.save(image_path, 'PNG')

            print(f"✓ {os.path.basename(image_path)} - ロゴを追加しました")

        except Exception as e:
            print(f"✗ {os.path.basename(image_path)} - エラー: {str(e)}")

    print("\n処理が完了しました！")

if __name__ == "__main__":
    add_logo_to_images()
