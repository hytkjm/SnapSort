"""tkinterベースのGUIアプリケーション"""

from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .logger import setup_logging
from .organizer import FileOrganizer, OperationStats


class _QueueLogHandler(logging.Handler):
    """ログメッセージをキューに送るハンドラ（スレッド安全）"""

    def __init__(self, log_queue: queue.Queue) -> None:
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record)
        self.log_queue.put(msg)


class SnapSortGUI:
    """SnapSort GUIメインクラス"""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title('SnapSort - 写真・動画分類ツール')
        self.root.geometry('700x600')
        self.root.minsize(600, 500)

        self._log_queue: queue.Queue[str] = queue.Queue()
        self._running = False

        self._build_widgets()
        self._setup_logging()

    def _build_widgets(self) -> None:
        root = self.root
        pad = {'padx': 10, 'pady': 5}

        # === フォルダ選択 ===
        folder_frame = ttk.LabelFrame(root, text='フォルダ設定', padding=10)
        folder_frame.pack(fill='x', **pad)

        ttk.Label(folder_frame, text='ソースフォルダ:').grid(row=0, column=0, sticky='w')
        self.source_var = tk.StringVar()
        ttk.Entry(folder_frame, textvariable=self.source_var, width=50).grid(
            row=0, column=1, sticky='ew', padx=(5, 5),
        )
        ttk.Button(folder_frame, text='参照', command=self._select_source).grid(row=0, column=2)

        ttk.Label(folder_frame, text='出力フォルダ:').grid(row=1, column=0, sticky='w', pady=(5, 0))
        self.output_var = tk.StringVar(value='output')
        ttk.Entry(folder_frame, textvariable=self.output_var, width=50).grid(
            row=1, column=1, sticky='ew', padx=(5, 5), pady=(5, 0),
        )
        ttk.Button(folder_frame, text='参照', command=self._select_output).grid(
            row=1, column=2, pady=(5, 0),
        )
        folder_frame.columnconfigure(1, weight=1)

        # === オプション ===
        opt_frame = ttk.LabelFrame(root, text='オプション', padding=10)
        opt_frame.pack(fill='x', **pad)

        self.camera_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_frame, text='カメラ別フォルダを作成', variable=self.camera_var).pack(
            anchor='w',
        )

        self.verbose_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt_frame, text='詳細ログを表示', variable=self.verbose_var).pack(
            anchor='w',
        )

        # === 実行ボタン ===
        btn_frame = ttk.Frame(root)
        btn_frame.pack(fill='x', **pad)

        self.preview_btn = ttk.Button(
            btn_frame, text='プレビュー (dry-run)', command=self._run_preview,
        )
        self.preview_btn.pack(side='left', padx=(0, 10))

        self.run_btn = ttk.Button(
            btn_frame, text='実行', command=self._run_organize,
        )
        self.run_btn.pack(side='left')

        # === 進捗 ===
        progress_frame = ttk.LabelFrame(root, text='進捗', padding=10)
        progress_frame.pack(fill='x', **pad)

        self.progress_var = tk.DoubleVar(value=0)
        self.progressbar = ttk.Progressbar(
            progress_frame, variable=self.progress_var, maximum=100,
        )
        self.progressbar.pack(fill='x')

        self.status_var = tk.StringVar(value='待機中')
        ttk.Label(progress_frame, textvariable=self.status_var).pack(anchor='w', pady=(5, 0))

        # === ログ / 結果 ===
        log_frame = ttk.LabelFrame(root, text='ログ / 結果', padding=10)
        log_frame.pack(fill='both', expand=True, **pad)

        self.log_text = tk.Text(log_frame, height=12, state='disabled', wrap='word')
        scrollbar = ttk.Scrollbar(log_frame, orient='vertical', command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

    def _setup_logging(self) -> None:
        """ログをGUIのテキストエリアに流す設定"""
        logger = logging.getLogger('snapsort')
        logger.setLevel(logging.DEBUG)
        logger.handlers.clear()

        handler = _QueueLogHandler(self._log_queue)
        handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%H:%M:%S'))
        logger.addHandler(handler)

    def _select_source(self) -> None:
        path = filedialog.askdirectory(title='ソースフォルダを選択')
        if path:
            self.source_var.set(path)

    def _select_output(self) -> None:
        path = filedialog.askdirectory(title='出力フォルダを選択')
        if path:
            self.output_var.set(path)

    def _validate(self) -> bool:
        source = self.source_var.get().strip()
        if not source:
            messagebox.showwarning('入力エラー', 'ソースフォルダを指定してください。')
            return False
        if not Path(source).is_dir():
            messagebox.showwarning('入力エラー', f'ソースフォルダが見つかりません:\n{source}')
            return False
        output = self.output_var.get().strip()
        if not output:
            messagebox.showwarning('入力エラー', '出力フォルダを指定してください。')
            return False
        return True

    def _set_running(self, running: bool) -> None:
        self._running = running
        state = 'disabled' if running else 'normal'
        self.preview_btn.configure(state=state)
        self.run_btn.configure(state=state)

    def _run_preview(self) -> None:
        self._start_task(dry_run=True)

    def _run_organize(self) -> None:
        if not messagebox.askyesno(
            '確認',
            'ファイルのコピーを実行します。\n'
            '（元ファイルは削除されません）\n\n'
            'よろしいですか？',
        ):
            return
        self._start_task(dry_run=False)

    def _start_task(self, dry_run: bool) -> None:
        if not self._validate():
            return

        self._set_running(True)
        self.progress_var.set(0)
        self._clear_log()

        mode = 'プレビュー (dry-run)' if dry_run else '実行'
        self._append_log(f'--- {mode} 開始 ---\n')

        source = Path(self.source_var.get().strip())
        output = Path(self.output_var.get().strip())

        # ログレベル更新
        logger = logging.getLogger('snapsort')
        for h in logger.handlers:
            h.setLevel(logging.DEBUG if self.verbose_var.get() else logging.INFO)

        def progress_callback(current: int, total: int, filename: str) -> None:
            self.root.after(0, self._update_progress, current, total, filename)

        def task() -> None:
            try:
                organizer = FileOrganizer(
                    source_dir=source,
                    output_dir=output,
                    dry_run=dry_run,
                    skip_camera=not self.camera_var.get(),
                    progress_callback=progress_callback,
                )
                stats = organizer.run()
                self.root.after(0, self._on_complete, stats, dry_run)
            except Exception as e:
                self.root.after(0, self._on_error, str(e))

        thread = threading.Thread(target=task, daemon=True)
        thread.start()

        self._poll_log_queue()

    def _update_progress(self, current: int, total: int, filename: str) -> None:
        if total > 0:
            pct = (current / total) * 100
            self.progress_var.set(pct)
            self.status_var.set(f'処理中: {filename} ({current}/{total})')

    def _on_complete(self, stats: OperationStats, dry_run: bool) -> None:
        self.progress_var.set(100)
        mode = 'プレビュー' if dry_run else '実行'
        self.status_var.set(f'{mode}完了')
        self._set_running(False)

        self._append_log(f'\n=== {mode}結果 ===\n')
        self._append_log(f'スキャン:   {stats.total_scanned} ファイル\n')
        self._append_log(f'分類済み:   {stats.organized}\n')
        self._append_log(f'重複:       {stats.duplicates}\n')
        self._append_log(f'対応外:     {stats.others}\n')
        self._append_log(f'エラー:     {stats.errors}\n')

        if stats.duplicate_details:
            self._append_log('\n--- 重複ファイル一覧 ---\n')
            for dup, orig in stats.duplicate_details:
                self._append_log(f'  {Path(dup).name} == {Path(orig).name}\n')

        if dry_run:
            self._append_log('\n* dry-runのため実際のファイル操作は行われていません。\n')

    def _on_error(self, error_msg: str) -> None:
        self._set_running(False)
        self.status_var.set('エラーが発生しました')
        messagebox.showerror('エラー', f'処理中にエラーが発生しました:\n{error_msg}')

    def _poll_log_queue(self) -> None:
        """ログキューからメッセージを取り出してテキストエリアに表示"""
        try:
            while True:
                msg = self._log_queue.get_nowait()
                self._append_log(msg + '\n')
        except queue.Empty:
            pass

        if self._running:
            self.root.after(100, self._poll_log_queue)

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state='normal')
        self.log_text.insert('end', text)
        self.log_text.see('end')
        self.log_text.configure(state='disabled')

    def _clear_log(self) -> None:
        self.log_text.configure(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.configure(state='disabled')

    def run(self) -> None:
        self.root.mainloop()
