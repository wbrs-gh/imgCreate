#!/usr/bin/env python3
"""
Gemini画像生成ツール GUI版（改良版）
タスクリスト管理機能付き
"""

import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
import json
import threading
import sys
import os
import queue
from pathlib import Path
import uuid
from datetime import datetime
import glob

# gemini_image_generatorをインポート
try:
    from gemini_image_generator import GeminiImageGenerator
except ImportError:
    print("エラー: gemini_image_generator.pyが見つかりません")
    sys.exit(1)


class GeminiGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Gemini画像自動生成ツール - タスク管理版")
        self.root.geometry("1200x800")

        # ウィンドウとDockアイコンを設定
        self.set_window_icon()

        # タスクリスト（データ構造）
        self.task_list = []

        # 処理中フラグ
        self.is_running = False

        # 一時停止フラグ（threading.Event）
        self.pause_event = threading.Event()
        self.pause_event.set()  # 初期状態は再開状態（一時停止していない）

        # ブラウザインスタンス（生成処理で使用）
        self.generator = None

        # スレッド間通信用キュー
        self.message_queue = queue.Queue()

        # 現在実行中のタスクID
        self.current_task_id = None

        # UIの構築
        self.create_widgets()

        # ウィンドウ終了時のイベントをバインド
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 定期的にキューをチェック
        self.check_message_queue()

    def set_window_icon(self):
        """ウィンドウとDockアイコンを設定"""
        try:
            # アイコンファイルのパスを取得
            script_dir = Path(__file__).parent
            icon_path = script_dir / "NanoBanana.iconset" / "icon_512x512.png"

            if icon_path.exists():
                # PhotoImageでアイコンを読み込み
                icon_image = tk.PhotoImage(file=str(icon_path))
                self.root.iconphoto(True, icon_image)

                # macOSの場合、Dockアイコンも設定を試みる
                if sys.platform == 'darwin':
                    try:
                        # PyObjCが利用可能な場合
                        from AppKit import NSApplication, NSImage
                        app = NSApplication.sharedApplication()
                        ns_image = NSImage.alloc().initWithContentsOfFile_(str(icon_path))
                        if ns_image:
                            app.setApplicationIconImage_(ns_image)
                    except ImportError:
                        # PyObjCがない場合はスキップ
                        pass
        except Exception as e:
            # アイコン設定に失敗しても処理は続行
            print(f"アイコン設定エラー: {e}")

    def create_widgets(self):
        """UI要素を作成"""
        # メインフレーム
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # タイトル
        title_label = ttk.Label(
            main_frame,
            text="📸 Gemini画像生成ツール - タスク管理版",
            font=("Arial", 16, "bold")
        )
        title_label.grid(row=0, column=0, columnspan=2, pady=10)

        # 説明ラベル
        info_label = ttk.Label(
            main_frame,
            text="JSONを貼り付けて「追加」→ タスクリストで編集・削除が可能 → 「生成開始」で実行",
            wraplength=1000,
            foreground="navy"
        )
        info_label.grid(row=1, column=0, columnspan=2, pady=5)

        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # 左側: JSON入力エリア
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        left_frame = ttk.Frame(main_frame)
        left_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))

        # JSONテキストエリアのラベル
        json_label = ttk.Label(left_frame, text="JSON入力（config.jsonの内容）:")
        json_label.grid(row=0, column=0, sticky=tk.W, pady=(5, 0))

        # JSONテキストエリア
        self.json_text = scrolledtext.ScrolledText(
            left_frame,
            width=50,
            height=20,
            wrap=tk.WORD,
            font=("Courier", 10)
        )
        self.json_text.grid(row=1, column=0, pady=5, sticky=(tk.W, tk.E, tk.N, tk.S))

        # サンプルJSONを挿入
        sample_json = """[
  {
    "保存場所": "/path/to/save/",
    "名前": "sample.png",
    "prompt": "画像生成のプロンプト"
  }
]"""
        self.json_text.insert("1.0", sample_json)

        # JSON操作ボタン
        json_button_frame = ttk.Frame(left_frame)
        json_button_frame.grid(row=2, column=0, pady=5)

        # 追加ボタン
        add_button = ttk.Button(
            json_button_frame,
            text="➕ タスクに追加",
            command=self.add_tasks_from_json,
            width=20
        )
        add_button.grid(row=0, column=0, padx=5)

        # クリアボタン
        clear_json_button = ttk.Button(
            json_button_frame,
            text="🗑️ JSON欄をクリア",
            command=self.clear_json_text,
            width=20
        )
        clear_json_button.grid(row=0, column=1, padx=5)

        # ステータス表示用ラベル
        self.status_label = ttk.Label(json_button_frame, text="", foreground="green")
        self.status_label.grid(row=1, column=0, columnspan=2, pady=5)

        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # 右側: タスクリスト
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=2, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))

        # タスクリストのラベル
        task_label = ttk.Label(right_frame, text="タスクリスト:")
        task_label.grid(row=0, column=0, sticky=tk.W, pady=(5, 0))

        # タスクリスト（Treeview）
        task_list_frame = ttk.Frame(right_frame)
        task_list_frame.grid(row=1, column=0, pady=5, sticky=(tk.W, tk.E, tk.N, tk.S))

        # スクロールバー
        task_scrollbar = ttk.Scrollbar(task_list_frame)
        task_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Treeview
        self.task_tree = ttk.Treeview(
            task_list_frame,
            columns=('status', 'filename', 'prompt'),
            show='tree headings',
            yscrollcommand=task_scrollbar.set,
            height=15
        )
        task_scrollbar.config(command=self.task_tree.yview)

        # 列の設定
        self.task_tree.heading('#0', text='No.')
        self.task_tree.heading('status', text='ステータス')
        self.task_tree.heading('filename', text='ファイル名')
        self.task_tree.heading('prompt', text='プロンプト')

        self.task_tree.column('#0', width=50, minwidth=50)
        self.task_tree.column('status', width=120, minwidth=100)
        self.task_tree.column('filename', width=150, minwidth=100)
        self.task_tree.column('prompt', width=300, minwidth=200)

        self.task_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # タスク操作ボタン
        task_button_frame = ttk.Frame(right_frame)
        task_button_frame.grid(row=2, column=0, pady=5)

        # 編集ボタン
        edit_button = ttk.Button(
            task_button_frame,
            text="✏️ 編集",
            command=self.edit_selected_task,
            width=15
        )
        edit_button.grid(row=0, column=0, padx=5)

        # 削除ボタン
        delete_button = ttk.Button(
            task_button_frame,
            text="🗑️ 削除",
            command=self.delete_selected_task,
            width=15
        )
        delete_button.grid(row=0, column=1, padx=5)

        # 全削除ボタン
        clear_all_button = ttk.Button(
            task_button_frame,
            text="🗑️ 全削除",
            command=self.clear_all_tasks,
            width=15
        )
        clear_all_button.grid(row=0, column=2, padx=5)

        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # 下部: 実行ボタンと進捗表示
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.grid(row=3, column=0, columnspan=2, pady=10, sticky=(tk.W, tk.E))

        # 実行ボタンフレーム
        run_button_frame = ttk.Frame(bottom_frame)
        run_button_frame.grid(row=0, column=0, columnspan=2, pady=5)

        # 実行ボタン
        self.start_button = ttk.Button(
            run_button_frame,
            text="🚀 画像生成を開始",
            command=self.start_generation,
            width=20
        )
        self.start_button.grid(row=0, column=0, padx=5)

        # 一時停止/再開ボタン
        self.pause_button = ttk.Button(
            run_button_frame,
            text="⏸️ 一時停止",
            command=self.toggle_pause,
            width=20,
            state=tk.DISABLED  # 初期状態は無効
        )
        self.pause_button.grid(row=0, column=1, padx=5)

        # 画像保存ボタン（手動）
        self.save_button = ttk.Button(
            run_button_frame,
            text="💾 画像保存",
            command=self.save_images_handler,
            width=20
        )
        self.save_button.grid(row=0, column=2, padx=5)

        # 終了ボタン
        self.exit_button = ttk.Button(
            run_button_frame,
            text="❌ 終了",
            command=self.on_closing,
            width=15
        )
        self.exit_button.grid(row=0, column=3, padx=5)

        # デバッグツールボタン
        self.debug_button = ttk.Button(
            run_button_frame,
            text="🛠️ ツール",
            command=self.open_debug_window,
            width=10
        )
        self.debug_button.grid(row=0, column=4, padx=5)

        # 進捗表示ラベル
        progress_label = ttk.Label(bottom_frame, text="進捗状況:")
        progress_label.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))

        # 進捗表示テキストエリア
        self.progress_text = scrolledtext.ScrolledText(
            bottom_frame,
            width=140,
            height=10,
            wrap=tk.WORD,
            font=("Courier", 9),
            state=tk.DISABLED
        )
        self.progress_text.grid(row=2, column=0, columnspan=2, pady=5, sticky=(tk.W, tk.E))

        # プログレスバー
        self.progress_bar = ttk.Progressbar(
            bottom_frame,
            mode='determinate',
            length=1150
        )
        self.progress_bar.grid(row=3, column=0, columnspan=2, pady=5)

        # グリッドの重み設定
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=2)
        main_frame.rowconfigure(2, weight=1)
        left_frame.rowconfigure(1, weight=1)
        right_frame.rowconfigure(1, weight=1)
        bottom_frame.columnconfigure(0, weight=1)

    def check_message_queue(self):
        """メッセージキューをチェックしてGUIを更新（メインスレッドで実行）"""
        try:
            while True:
                message = self.message_queue.get_nowait()
                if message['type'] == 'log':
                    self._add_progress_log_internal(message['text'])
                elif message['type'] == 'progress':
                    self.progress_bar['value'] = message['value']
                elif message['type'] == 'button_state':
                    self.start_button.configure(state=message['state'])
                elif message['type'] == 'pause_button_state':
                    self.pause_button.configure(state=message['state'])
                elif message['type'] == 'running_flag':
                    self.is_running = message['value']
                elif message['type'] == 'messagebox':
                    if message['style'] == 'info':
                        messagebox.showinfo(message['title'], message['text'])
                    elif message['style'] == 'error':
                        messagebox.showerror(message['title'], message['text'])
                elif message['type'] == 'update_task_status':
                    self._update_task_status_internal(message['task_id'], message['status'])
                elif message['type'] == 'refresh_task_list':
                    self._refresh_task_list_internal()
        except queue.Empty:
            pass

        # 100msごとにチェック
        self.root.after(100, self.check_message_queue)

    def _add_progress_log_internal(self, message):
        """進捗ログに追加（内部メソッド、メインスレッドから呼ばれる）"""
        self.progress_text.configure(state=tk.NORMAL)
        self.progress_text.insert(tk.END, f"{message}\n")
        self.progress_text.see(tk.END)
        self.progress_text.configure(state=tk.DISABLED)

    def add_progress_log(self, message):
        """進捗ログに追加（スレッドセーフ）"""
        self.message_queue.put({'type': 'log', 'text': message})

    def _update_task_status_internal(self, task_id, status):
        """タスクのステータスを更新（内部メソッド、メインスレッドから呼ばれる）"""
        # タスクリストのデータを更新
        for task in self.task_list:
            if task['id'] == task_id:
                task['status'] = status
                break

        # Treeviewを更新
        self._refresh_task_list_internal()

    def update_task_status(self, task_id, status):
        """タスクのステータスを更新（スレッドセーフ）"""
        self.message_queue.put({'type': 'update_task_status', 'task_id': task_id, 'status': status})

    def _refresh_task_list_internal(self):
        """タスクリストを再描画（内部メソッド、メインスレッドから呼ばれる）"""
        # Treeviewをクリア
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)

        # タスクを追加
        for i, task in enumerate(self.task_list, 1):
            status_text = self._get_status_text(task['status'])
            prompt_preview = task['prompt'][:50] + '...' if len(task['prompt']) > 50 else task['prompt']

            # 実行中のタスクはハイライト
            tags = ()
            if task['status'] == 'running':
                tags = ('running',)
            elif task['status'] == 'completed':
                tags = ('completed',)
            elif task['status'] == 'failed':
                tags = ('failed',)

            self.task_tree.insert(
                '',
                tk.END,
                text=f'{i}',
                values=(status_text, task['filename'], prompt_preview),
                tags=tags
            )

        # タグの色設定
        self.task_tree.tag_configure('running', background='#ffffcc')
        self.task_tree.tag_configure('completed', background='#ccffcc')
        self.task_tree.tag_configure('failed', background='#ffcccc')

    def refresh_task_list(self):
        """タスクリストを再描画（スレッドセーフ）"""
        self.message_queue.put({'type': 'refresh_task_list'})

    def _get_status_text(self, status):
        """ステータスのテキスト表示を取得"""
        status_map = {
            'pending': '⏳ 未実行',
            'running': '🎨 実行中',
            'completed': '✅ 完了',
            'failed': '❌ 失敗'
        }
        return status_map.get(status, status)

    def add_tasks_from_json(self):
        """JSONからタスクを追加"""
        # JSONを取得
        json_content = self.json_text.get("1.0", tk.END).strip()

        if not json_content:
            messagebox.showerror("エラー", "JSONデータを入力してください")
            return

        # JSONの検証
        try:
            config_data = json.loads(json_content)
            if not isinstance(config_data, list):
                raise ValueError("JSONは配列形式である必要があります")
        except json.JSONDecodeError as e:
            messagebox.showerror("JSONエラー", f"JSONの解析に失敗しました:\n{e}")
            return
        except ValueError as e:
            messagebox.showerror("エラー", str(e))
            return

        # タスクリストに追加
        added_count = 0
        for item in config_data:
            task = {
                'id': str(uuid.uuid4()),
                'prompt': item.get('prompt', ''),
                'filename': item.get('名前', ''),
                'save_path': item.get('保存場所', ''),
                'status': 'pending',
                'created_at': datetime.now().isoformat()
            }
            self.task_list.append(task)
            added_count += 1

        # タスクリストを更新
        self._refresh_task_list_internal()

        self.add_progress_log(f"📥 {added_count}件のタスクを追加しました")
        
        # ステータスラベルを更新（3秒後に消す）
        self.status_label.config(text=f"✅ {added_count}件追加しました", foreground="green")
        self.root.after(3000, lambda: self.status_label.config(text=""))

    def clear_json_text(self):
        """JSON入力欄をクリア"""
        self.json_text.delete("1.0", tk.END)

    def edit_selected_task(self):
        """選択されたタスクを編集"""
        selected = self.task_tree.selection()
        if not selected:
            messagebox.showwarning("警告", "編集するタスクを選択してください")
            return

        # 選択されたタスクのインデックスを取得
        task_index = self.task_tree.index(selected[0])
        task = self.task_list[task_index]

        # 編集ダイアログを開く
        self.open_edit_dialog(task, task_index)

    def open_edit_dialog(self, task, task_index):
        """タスク編集ダイアログを開く"""
        dialog = tk.Toplevel(self.root)
        dialog.title("タスク編集")
        dialog.geometry("600x400")

        # プロンプトラベル
        ttk.Label(dialog, text="プロンプト:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)

        # プロンプト入力
        prompt_text = scrolledtext.ScrolledText(dialog, width=60, height=10, wrap=tk.WORD)
        prompt_text.grid(row=1, column=0, padx=10, pady=5)
        prompt_text.insert("1.0", task['prompt'])

        # ファイル名ラベル
        ttk.Label(dialog, text="ファイル名:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=5)

        # ファイル名入力
        filename_entry = ttk.Entry(dialog, width=60)
        filename_entry.grid(row=3, column=0, padx=10, pady=5)
        filename_entry.insert(0, task['filename'])

        # 保存場所ラベル
        ttk.Label(dialog, text="保存場所:").grid(row=4, column=0, sticky=tk.W, padx=10, pady=5)

        # 保存場所入力
        save_path_entry = ttk.Entry(dialog, width=60)
        save_path_entry.grid(row=5, column=0, padx=10, pady=5)
        save_path_entry.insert(0, task['save_path'])

        def save_changes():
            """変更を保存"""
            task['prompt'] = prompt_text.get("1.0", tk.END).strip()
            task['filename'] = filename_entry.get().strip()
            task['save_path'] = save_path_entry.get().strip()

            self._refresh_task_list_internal()
            self.add_progress_log(f"✏️ タスク #{task_index + 1} を編集しました")
            dialog.destroy()

        # 保存ボタン
        save_button = ttk.Button(dialog, text="💾 保存", command=save_changes, width=20)
        save_button.grid(row=6, column=0, pady=10)

    def delete_selected_task(self):
        """選択されたタスクを削除"""
        selected = self.task_tree.selection()
        if not selected:
            messagebox.showwarning("警告", "削除するタスクを選択してください")
            return

        if not messagebox.askyesno("確認", "選択されたタスクを削除しますか?"):
            return

        # 選択されたタスクのインデックスを取得
        task_index = self.task_tree.index(selected[0])

        # タスクを削除
        deleted_task = self.task_list.pop(task_index)

        # タスクリストを更新
        self._refresh_task_list_internal()

        self.add_progress_log(f"🗑️ タスク '{deleted_task['filename']}' を削除しました")

    def clear_all_tasks(self):
        """全てのタスクを削除"""
        if not self.task_list:
            messagebox.showinfo("情報", "タスクリストは空です")
            return

        if not messagebox.askyesno("確認", "全てのタスクを削除しますか?"):
            return

        count = len(self.task_list)
        self.task_list.clear()

        # タスクリストを更新
        self._refresh_task_list_internal()

        self.add_progress_log(f"🗑️ 全てのタスク（{count}件）を削除しました")

    def save_images_handler(self):
        """画像保存ボタンのハンドラ"""
        if not self.task_list:
            messagebox.showwarning("警告", "タスクリストが空です")
            return

        if not self.generator or not self.generator.driver:
             messagebox.showwarning("警告", "ブラウザが起動していません。先に画像生成を実行するか、ブラウザを起動してください。")
             return

        # ロゴ選択ダイアログを表示
        self.show_logo_selection_dialog()

    def show_logo_selection_dialog(self):
        """ロゴ選択ダイアログを表示（プレビュー付き）"""
        # ロゴリストを取得
        logo_dir = Path(__file__).parent / "logo"
        logo_list = []

        if logo_dir.exists():
            extensions = ['*.png', '*.jpg', '*.jpeg', '*.PNG', '*.JPG', '*.JPEG']
            for ext in extensions:
                logo_list.extend(glob.glob(str(logo_dir / ext)))
            logo_list = sorted(logo_list)

        # ダイアログを作成
        dialog = tk.Toplevel(self.root)
        dialog.title("ロゴ選択")
        dialog.geometry("700x500")

        # 説明ラベル
        ttk.Label(
            dialog,
            text="画像に重ねるロゴを選択してください",
            font=("Arial", 12)
        ).pack(pady=10)

        # メインフレーム（左右に分割）
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # 左側: ロゴリスト
        left_frame = ttk.Frame(main_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # スクロールバー
        scrollbar = ttk.Scrollbar(left_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # リストボックス
        logo_listbox = tk.Listbox(
            left_frame,
            yscrollcommand=scrollbar.set,
            font=("Courier", 11),
            height=15
        )
        logo_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=logo_listbox.yview)

        # 「ロゴなし」オプションを追加
        logo_listbox.insert(tk.END, "ロゴなし")

        # ロゴファイルを追加
        for logo_path in logo_list:
            logo_listbox.insert(tk.END, os.path.basename(logo_path))

        # デフォルト選択（ロゴなし）
        logo_listbox.selection_set(0)

        # 右側: プレビュー
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(10, 0))

        ttk.Label(right_frame, text="プレビュー:", font=("Arial", 10, "bold")).pack(pady=(0, 5))

        # プレビューキャンバス
        preview_canvas = tk.Canvas(right_frame, width=200, height=200, bg='white', relief=tk.SUNKEN, bd=2)
        preview_canvas.pack()

        # プレビュー用の画像参照を保持（ガベージコレクション防止）
        preview_image_ref = {'current': None}

        def update_preview(event=None):
            """プレビューを更新"""
            selection = logo_listbox.curselection()
            if not selection:
                return

            selected_index = selection[0]

            # キャンバスをクリア
            preview_canvas.delete("all")

            if selected_index == 0:
                # ロゴなしの場合
                preview_canvas.create_text(
                    100, 100,
                    text="ロゴなし",
                    font=("Arial", 14),
                    fill="gray"
                )
                preview_image_ref['current'] = None
            else:
                # ロゴありの場合
                try:
                    logo_path = logo_list[selected_index - 1]
                    print(f"[DEBUG] プレビュー読み込み: {logo_path}")

                    # PIL Imageで読み込み
                    from PIL import Image, ImageTk
                    img = Image.open(logo_path)
                    print(f"[DEBUG] 元サイズ: {img.size}, モード: {img.mode}")

                    # プレビューサイズに収まるようにリサイズ
                    max_size = 180
                    img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
                    print(f"[DEBUG] リサイズ後: {img.size}")

                    # ImageTk.PhotoImageに変換（これが正しい方法）
                    photo = ImageTk.PhotoImage(img)
                    print(f"[DEBUG] PhotoImage変換成功")

                    # 参照を保持
                    preview_image_ref['current'] = photo

                    # キャンバスの中央に配置
                    preview_canvas.create_image(
                        100, 100,
                        image=photo,
                        anchor=tk.CENTER
                    )
                    print(f"[DEBUG] プレビュー表示成功")

                except Exception as e:
                    print(f"[ERROR] プレビュー失敗: {type(e).__name__}: {e}")
                    import traceback
                    traceback.print_exc()

                    preview_canvas.create_text(
                        100, 100,
                        text=f"プレビュー失敗\n{type(e).__name__}",
                        font=("Arial", 10),
                        fill="red",
                        width=180
                    )
                    preview_image_ref['current'] = None

        # リストボックス選択時にプレビューを更新
        logo_listbox.bind('<<ListboxSelect>>', update_preview)

        # 初期プレビューを表示
        update_preview()

        # ボタンフレーム
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)

        def on_ok():
            """OKボタンが押された時の処理"""
            selection = logo_listbox.curselection()
            if not selection:
                messagebox.showwarning("警告", "ロゴを選択してください")
                return

            selected_index = selection[0]

            # ロゴパスを決定（絶対パスに変換）
            if selected_index == 0:
                # ロゴなし
                selected_logo_path = None
                self.add_progress_log("💾 画像の保存処理を開始します（ロゴなし）...")
            else:
                # ロゴあり - 絶対パスに変換
                selected_logo_path = os.path.abspath(logo_list[selected_index - 1])
                logo_name = os.path.basename(selected_logo_path)
                self.add_progress_log(f"💾 画像の保存処理を開始します（ロゴ: {logo_name}）...")
                self.add_progress_log(f"   [DEBUG] ロゴの絶対パス: {selected_logo_path}")

            # ダイアログを閉じる
            dialog.destroy()

            # 保存処理を実行
            threading.Thread(
                target=self._save_images_thread,
                args=(selected_logo_path,),
                daemon=True
            ).start()

        def on_cancel():
            """キャンセルボタンが押された時の処理"""
            dialog.destroy()

        # OKボタン
        ok_button = ttk.Button(
            button_frame,
            text="OK",
            command=on_ok,
            width=15
        )
        ok_button.grid(row=0, column=0, padx=5)

        # キャンセルボタン
        cancel_button = ttk.Button(
            button_frame,
            text="キャンセル",
            command=on_cancel,
            width=15
        )
        cancel_button.grid(row=0, column=1, padx=5)

        # ダイアログをモーダルにする
        dialog.transient(self.root)
        dialog.grab_set()

    def _save_images_thread(self, logo_path=None):
        """画像保存のバックグラウンド処理"""
        try:
             # 現在のタスクリストを渡して保存実行
             # GUI上のタスクリストと同期している self.task_list を使う
             # ログコールバックとして self.add_progress_log を渡すことで、
             # generator側の詳細なログをGUIに表示する

             saved_count = self.generator.save_images_from_history(
                 self.task_list,
                 log_callback=self.add_progress_log,
                 logo_path=logo_path  # 選択されたロゴを渡す
             )
             
             if saved_count > 0:
                 msg = f"{saved_count}枚の画像を保存しました"
                 self.add_progress_log(f"✅ {msg}")
                 self.message_queue.put({'type': 'messagebox', 'style': 'info', 'title': '保存完了', 'text': msg})
             else:
                 msg = "保存対象の画像が見つかりませんでした"
                 self.add_progress_log(f"⚠️ {msg}")
                 self.message_queue.put({'type': 'messagebox', 'style': 'warning', 'title': '保存失敗', 'text': msg + "\nプロンプトが一致していないか、画像がまだ生成されていない可能性があります"})
                 
        except Exception as e:
             error_msg = f"保存処理エラー: {str(e)}"
             self.add_progress_log(f"❌ {error_msg}")
             self.message_queue.put({'type': 'messagebox', 'style': 'error', 'title': 'エラー', 'text': error_msg})

    def on_closing(self):
        """ウィンドウを閉じる際の処理"""
        if self.is_running:
            if not messagebox.askokcancel("確認", "画像生成が進行中です。\n本当に終了しますか？"):
                return

        # ブラウザを閉じる
        if self.generator:
            self.add_progress_log("🔚 ブラウザを閉じています...")
            try:
                self.generator.cleanup()
                self.add_progress_log("✅ ブラウザを閉じました")
            except Exception as e:
                self.add_progress_log(f"❌ ブラウザのクローズエラー: {str(e)}")

        # アプリケーションを終了
        self.root.destroy()

    def toggle_pause(self):
        """一時停止/再開を切り替え"""
        if self.pause_event.is_set():
            # 一時停止する
            self.pause_event.clear()
            self.pause_button.configure(text="▶️ 再開")
            self.add_progress_log("⏸️ 一時停止しました")
        else:
            # 再開する
            self.pause_event.set()
            self.pause_button.configure(text="⏸️ 一時停止")
            self.add_progress_log("▶️ 再開しました")

    def clear_progress(self):
        """進捗表示をクリア"""
        self.progress_text.configure(state=tk.NORMAL)
        self.progress_text.delete("1.0", tk.END)
        self.progress_text.configure(state=tk.DISABLED)
        self.progress_bar['value'] = 0

    def start_generation(self):
        """画像生成を開始"""
        if self.is_running:
            messagebox.showwarning("警告", "既に処理中です")
            return

        # 未実行のタスクがあるか確認
        pending_tasks = [task for task in self.task_list if task['status'] == 'pending']
        if not pending_tasks:
            messagebox.showinfo("情報", "未実行のタスクがありません")
            return

        # 進捗表示をクリア
        self.clear_progress()

        # 一時停止状態をリセット
        self.pause_event.set()

        # ボタンを無効化とフラグ設定
        self.message_queue.put({'type': 'button_state', 'state': tk.DISABLED})
        self.message_queue.put({'type': 'pause_button_state', 'state': tk.NORMAL})  # 一時停止ボタンを有効化
        self.message_queue.put({'type': 'running_flag', 'value': True})

        # 別スレッドで処理を実行
        thread = threading.Thread(
            target=self.run_generation,
            daemon=True
        )
        thread.start()

    def run_generation(self):
        """画像生成処理を実行（別スレッド）"""
        try:
            # 初回のみブラウザを起動
            if self.generator is None:
                self.add_progress_log("🌐 ブラウザを起動しています...")

                # 一時的な設定ファイルを作成（初回用）
                temp_config_path = "/tmp/temp_gemini_config.json"
                with open(temp_config_path, 'w', encoding='utf-8') as f:
                    json.dump([{"保存場所": "/tmp", "名前": "dummy.png", "prompt": "test"}], f, ensure_ascii=False, indent=2)

                self.generator = GeminiImageGenerator(temp_config_path, headless=False)

                # ブラウザのセットアップとログイン
                if not self.generator.setup_browser():
                    self.add_progress_log("❌ ブラウザの起動に失敗しました")
                    self.message_queue.put({'type': 'messagebox', 'style': 'error', 'title': 'エラー', 'text': 'ブラウザの起動に失敗しました'})
                    return

                self.add_progress_log("✅ ブラウザを起動しました")

                if not self.generator.check_login():
                    self.add_progress_log("❌ ログインに失敗しました")
                    self.message_queue.put({'type': 'messagebox', 'style': 'error', 'title': 'エラー', 'text': 'ログインに失敗しました'})
                    return

                self.add_progress_log("✅ ログイン完了\n")

            # 未実行のタスクを取得
            pending_tasks = [task for task in self.task_list if task['status'] == 'pending']
            total = len(pending_tasks)
            self.add_progress_log(f"📋 合計 {total} 件の画像を生成します\n")

            # 各画像を生成
            for i, task in enumerate(pending_tasks, 1):
                # 一時停止チェック
                if not self.pause_event.is_set():
                    self.add_progress_log("⏸️ 一時停止中... 再開ボタンを押してください")
                    self.pause_event.wait()  # 再開されるまで待機
                    self.add_progress_log("▶️ 処理を再開します")

                # ステータスを「実行中」に更新
                self.update_task_status(task['id'], 'running')
                self.current_task_id = task['id']

                # 進捗表示
                self.add_progress_log(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                self.add_progress_log(f"🎨 {i}/{total} 個目の画像を生成中...")
                self.add_progress_log(f"📝 ファイル名: {task['filename']}")
                self.add_progress_log(f"📄 プロンプト: {task['prompt'][:100]}...")

                # プログレスバー更新（キュー経由）
                self.message_queue.put({'type': 'progress', 'value': (i / total) * 100})

                # 画像生成を実行
                try:
                    prompt = task['prompt']
                    filename = task['filename']

                    # ファイル名から拡張子を除去
                    if filename.endswith('.png'):
                        filename = filename[:-4]

                    result = self.generator.generate_image(prompt, "", filename)

                    if result:
                        self.add_progress_log(f"✅ 完了: {task['filename']}")
                        self.update_task_status(task['id'], 'completed')
                    else:
                        self.add_progress_log(f"❌ 失敗: {task['filename']}")
                        self.update_task_status(task['id'], 'failed')

                except Exception as e:
                    self.add_progress_log(f"❌ エラー: {str(e)}")
                    self.update_task_status(task['id'], 'failed')

                self.add_progress_log("")

            # 完了メッセージ
            self.add_progress_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            self.add_progress_log(f"🎉 全ての処理が完了しました！（{total}/{total}）")
            self.add_progress_log("💡 ブラウザで生成された画像を確認してください")
            self.add_progress_log("💡 終了する場合は「❌ 終了」ボタンを押してください\n")

            self.add_progress_log("💡 終了する場合は「❌ 終了」ボタンを押してください\n")

            # デバッグ用: HTMLソースを出力（ユーザー要望により非表示）
            # self.add_progress_log("🔍 デバッグ: ページソースを取得しています...")
            # try:
            #     page_source = self.generator.get_page_source()
            #     self.add_progress_log("\n" + "="*20 + " HTML SOURCE START " + "="*20)
            #     # 省略なしで表示（ユーザー要望）
            #     self.add_progress_log(page_source[:2000] + "\n... (omitted logs for performance) ...") # ログは少し省略しておき、保存処理を優先
            #     self.add_progress_log("="*20 + " HTML SOURCE END " + "="*20 + "\n")
            #     self.add_progress_log("🔍 HTMLソースの取得を完了しました")
            # except Exception as e:
            #     self.add_progress_log(f"❌ HTML取得失敗: {e}")

            # 画像の自動保存は削除（手動ボタンに変更）
            # self.add_progress_log("\n💾 画像の自動保存処理を実行中...")
            # try:
            #     saved_count = self.generator.save_images_from_history(self.current_tasks)
            #     if saved_count > 0:
            #         self.add_progress_log(f"✅ {saved_count}枚の画像を自動保存しました！")
            #         self.message_queue.put({'type': 'messagebox', 'style': 'info', 'title': '保存完了', 'text': f'{saved_count}枚の画像を保存しました'})
            #     else:
            #         self.add_progress_log("⚠️ 自動保存された画像はありませんでした")
            # except Exception as e:
            #     self.add_progress_log(f"❌ 自動保存エラー: {e}")

            # 完了アラートは削除（ログのみ）
            # self.message_queue.put({'type': 'messagebox', 'style': 'info', 'title': '完了', 'text': f'{total}件の画像生成が完了しました\n\nブラウザで画像を確認してください'})

        except Exception as e:
            error_msg = f"予期しないエラーが発生しました:\n{str(e)}"
            self.add_progress_log(f"❌ {error_msg}")
            print(f"THREAD ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.message_queue.put({'type': 'messagebox', 'style': 'error', 'title': 'エラー', 'text': error_msg})

        finally:
            # ボタンを有効化とフラグ解除（キュー経由）
            self.message_queue.put({'type': 'button_state', 'state': tk.NORMAL})
            self.message_queue.put({'type': 'pause_button_state', 'state': tk.DISABLED})  # 一時停止ボタンを無効化
            self.message_queue.put({'type': 'running_flag', 'value': False})
            self.message_queue.put({'type': 'progress', 'value': 100})

            # 一時停止ボタンのテキストを「一時停止」に戻す
            self.pause_event.set()
            # UI更新はメインスレッドで行うため、直接configureせずキューに入れるか、
            # refresh_task_list等で更新されることを期待するが、ボタン状態は上で投げている。
            # pause_buttonのテキスト更新用のメッセージタイプを追加するのがベストだが、
            # ここではシンプルにpause_eventリセットのみにしておく。
            
            self.current_task_id = None


    def open_debug_window(self):
        """デバッグツールウィンドウを開く"""
        if hasattr(self, 'debug_window') and self.debug_window.winfo_exists():
            self.debug_window.lift()
            return

        self.debug_window = tk.Toplevel(self.root)
        self.debug_window.title("デバッグツール")
        self.debug_window.geometry("800x600")

        # 1. URL移動セクション
        nav_frame = ttk.LabelFrame(self.debug_window, text="🌐 ブラウザ移動", padding=10)
        nav_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(nav_frame, text="URL:").pack(side=tk.LEFT, padx=5)

        url_var = tk.StringVar(value="https://gemini.google.com/")
        url_entry = ttk.Entry(nav_frame, textvariable=url_var, width=60)
        url_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        def go_url():
            url = url_var.get()
            if self.generator and self.generator.driver:
                self.generator.goto_url(url)
                self.add_progress_log(f"🔗 移動しました: {url}")
            else:
                messagebox.showwarning("警告", "ブラウザが起動していません")

        ttk.Button(nav_frame, text="移動", command=go_url).pack(side=tk.LEFT, padx=5)

        # 2. HTML取得セクション
        html_frame = ttk.LabelFrame(self.debug_window, text="🔍 HTML解析", padding=10)
        html_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        btn_frame = ttk.Frame(html_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        def get_html():
            if not self.generator or not self.generator.driver:
                messagebox.showwarning("警告", "ブラウザが起動していません")
                return

            try:
                # chat-historyを取得（既存のロジック再利用）
                html = self.generator.get_page_source()
                html_text.config(state=tk.NORMAL)
                html_text.delete("1.0", tk.END)
                html_text.insert("1.0", html)
                html_text.config(state=tk.DISABLED)
                self.add_progress_log("🔍 HTMLを取得しました")
            except Exception as e:
                self.add_progress_log(f"❌ HTML取得エラー: {e}")

        ttk.Button(btn_frame, text="HTML取得 (id=chat-history)", command=get_html).pack(side=tk.LEFT)

        # 3. 画像ダウンロードテストセクション
        dl_frame = ttk.LabelFrame(self.debug_window, text="📥 画像ダウンロードテスト", padding=10)
        dl_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(dl_frame, text="URL:").pack(side=tk.LEFT, padx=5)
        
        dl_url_var = tk.StringVar()
        dl_entry = ttk.Entry(dl_frame, textvariable=dl_url_var, width=60)
        dl_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        def test_download():
            url = dl_url_var.get()
            if not url: return
            
            if not self.generator or not self.generator.driver:
                messagebox.showwarning("警告", "ブラウザが起動していません")
                return
            
            save_path = "/tmp/test_download.png"
            self.add_progress_log(f"🧪 テストダウンロード開始: {url}...")
            
            # ブロッキング回避のためスレッド実行
            def _run():
                try:
                    success = self.generator.download_image_direct(url, save_path)
                    if success:
                         self.add_progress_log(f"✅ ダウンロード成功: {save_path}")
                         # OSで開く
                         try:
                             if sys.platform == 'darwin':
                                 os.system(f"open {save_path}")
                         except: pass
                    else:
                         self.add_progress_log("❌ ダウンロード全戦略失敗")
                except Exception as e:
                    self.add_progress_log(f"❌ テストエラー: {str(e)}")
            
            threading.Thread(target=_run, daemon=True).start()
        
        ttk.Button(dl_frame, text="DLテスト", command=test_download).pack(side=tk.LEFT, padx=5)

        # HTML表示エリア
        html_text = scrolledtext.ScrolledText(html_frame, wrap=tk.NONE, font=("Courier", 10))
        html_text.pack(fill=tk.BOTH, expand=True)

        # 水平スクロールバー
        h_scroll = ttk.Scrollbar(html_text, orient=tk.HORIZONTAL, command=html_text.xview)
        html_text.configure(xscrollcommand=h_scroll.set)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)


def main():
    """メイン関数"""
    root = tk.Tk()
    app = GeminiGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
