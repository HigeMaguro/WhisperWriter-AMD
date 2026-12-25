# WhisperWriter-AMD 日本語化・ビルド・ポータブル ZIP 配布 完全手順書

- **対象ベース:** `storm-ace/WhisperWriter-AMD`（`v2.0.2-amd`）
- **作成・検証版:** `HigeMaguro/WhisperWriter-AMD`（`v2.0.2-amd-ja`）
- **検証環境:** Windows 11 / AMD Ryzen AI Max+ 395 / AMD Radeon 8060S / Python 3.11.9 / PySide6 6.7.3 / PyInstaller 6.22.3 / whisper.cpp `v1.9.5`（Vulkan + MinGW WinLibs）
- **検証日:** 2026-12-24

本書は、英語版の `WhisperWriter-AMD` をソースコード解析から始め、**UI 日本語化 → Windows 環境構築・不具合修正 → Vulkan 版 `whisper-server.exe` ビルド → スタートアップスクリプト作成 → ライセンス整備 → 日本語フォント・スクリーンショット更新 → ポータブル ZIP ビルド＆検証 → GitHub 公開** まで、実際に正常完了した手順を時系列で再現可能な形にまとめた手順書です。

---

## 全体フロー

```mermaid
flowchart TD
    P1["1. ソース解析・日本語ドキュメント作成<br/>README.ja.md / INSTALL.ja.md"] --> P2["2. 軽量 i18n 基盤で UI 全般を日本語化<br/>i18n.py / locales/ja.json / 637 検証合格"]
    P2 --> P3["3. Python 3.11 仮想環境構築・PySide6 検証<br/>.venv 直接指定 + 変数衝突修正"]
    P3 --> P4["4. Windows 操作性修正<br/>右 Alt (Key.alt_gr) / メニューマスク / クリップボード貼り付け"]
    P4 --> P5["5. AMD GPU (Vulkan) 版 whisper-server.exe ビルド<br/>whisper.cpp v1.9.5 + ggml-large-v3-turbo.bin"]
    P5 --> P6["6. スタートアップ登録・解除スクリプト作成<br/>register_startup.bat / unregister_startup.bat / create_shortcut.ps1"]
    P6 --> P7["7. ライセンス監査・改変通知整備<br/>GPL v3.0 / NOTICE / THIRD_PARTY / CHANGELOG"]
    P7 --> P8["8. 日本語フォント改善 (Meiryo UI) と<br/>日本語 UI スクリーンショット 12 枚自動生成"]
    P8 --> P9["9. ポータブル ZIP ビルド・検証<br/>PyInstaller + whisper-server + DLL + source/ (85.5 MB)"]
    P9 --> P10["10. GitHub 公開・Releases 配布<br/>HigeMaguro/WhisperWriter-AMD (v2.0.2-amd-ja)"]
```

---

## Phase 1: ソースコード解析と日本語ドキュメント作成

### 実施内容
1. `src/` 配下（`main.py`, `engine.py`, `recording.py`, `result_thread.py`, `transcription.py`, `whispercpp_server.py`, `llamacpp_server.py`, `model_setup.py`, `sessions.py`, `mcp_server.py`, `claude_integration.py`, `active_window.py`, `input_simulation.py`, `key_listener.py`, `audio_devices.py`, `utils.py`, `config_schema.yaml`, `ui/*.py`）およびランチャー・パッケージングスクリプトを全件解析。
2. 元の英語版（`README.md` / `INSTALL.md`）を保持したまま、最新実装（`v2.0.2-amd` のポート 8080 競合回避、初回モデル自動ダウンロード、`start.bat` の `.venv` 自動構築、日本語利用時の `language: ja` / `input_method: clipboard` / ローカル LLM プロンプト注意点など）を反映した日本語版を作成。
   - `README.ja.md`
   - `INSTALL.ja.md`
3. 英語版 `README.md`・`INSTALL.md` の冒頭に `English | 日本語` の相互切替リンクを追加。

---

## Phase 2: アプリ UI 全般の日本語化（操作コード非改変・日英即時切替）

### 設計方針
- **コア操作コードには一切手を入れない**（録音・VAD・SQLite/FTS5・MCP サーバー・GPU サーバー制御および `config.yaml` のキー／内部値は 100% 互換維持）。
- 外部依存ゼロの軽量 i18n モジュールで日本語／英語を切り替え、既存の `WhisperWriterApp._rebuild_ui()` を再利用して **再起動なし（GPU サーバー停止なし）で即時切替** を実現。

### 追加・変更ファイル
| ファイル | 役割 |
| --- | --- |
| `src/ui/i18n.py`（新規） | `auto`（Windows `GetUserDefaultUILanguage()` による日本語自動判定）/ `ja` / `en` 切替、`t()`・`t_schema()`・`t_option()` |
| `src/ui/locales/ja.json`（新規） | 全 345 エントリー（UI 文字列 261 件・設定説明文 64 件・選択肢表示名 20 件） |
| `src/config_schema.yaml` / `config.yaml.example` | `appearance.ui_language`（`auto` / `ja` / `en`）を追加。日本語 PC 向けに `post_processing.input_method` 既定値を `clipboard` に変更 |
| `src/ui/settings_page.py` | 7 セクション・約 50 設定項目・エンジンカード・MCP ボックス・各種ダイアログを多言語化（`QComboBox` の表示名と内部保存値を `userData` で分離） |
| `src/ui/main_window.py` / `context_panel.py` / `session_widgets.py` / `palette.py` / `overlay.py` / `formatting.py` | メイン画面、右パネル、タイムライン、コマンドパレット（日英両対応検索）、録音ピル、日付・時間・件数表記を多言語化 |
| `src/main.py` / `engine.py` / `recording.py` / `audio_devices.py` / `claude_integration.py` / `transcription.py` | トレイメニュー、トースト、エンジン状態・ダウンロード進捗・エラー通知を多言語化。`EngineManager.refresh_status()` で言語切替時にステータスピルも即時再描画 |
| `packaging/whisperwriter.spec` | `datas` に `src/ui/locales` を追加し、PyInstaller ビルドへ日本語辞書を同梱 |

### 自動検証結果
- `py_compile` 構文チェック: **27 / 27 ファイル合格**
- 翻訳辞書 JSON・プレースホルダー整合: **345 エントリー（フォーマット文字列 261 件すべて一致）**
- UI キー網羅性（AST 解析）: **261 / 261 キー（欠落 0・未使用 0）**
- `config_schema.yaml` 説明文網羅性: **64 / 64 キー（欠落 0）**
- `i18n.py` / `formatting.py` 単体テスト: **24 / 24 合格**（合計 637 アサーション合格）

---

## Phase 3: Python 3.11 仮想環境構築と PySide6 スモークテスト

### つまずきポイントと解決手順
- **症状:** Python 3.12 共存環境や PowerShell 実行ポリシー下では、`pip install -r requirements.txt` や `.venv\Scripts\activate` が失敗しやすい。
- **正常に実行できたコマンド（`activate` 不要・`.venv` の Python 3.11 を直接指定）:**

```powershell
# Python 3.11 で仮想環境を作成（3.12 以降は numba/llvmlite が非対応）
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv

# 依存パッケージと setuptools<81 を一括導入
.\.venv\Scripts\python.exe -m pip install -r requirements.txt "setuptools<81"
```

### PySide6 オフスクリーン起動テストで発見・修正した不具合
- `QT_QPA_PLATFORM=offscreen` で `MainWindow` / `SettingsPage` / `CommandPalette` / `RecorderOverlay` の生成テストを実施したところ、`src/ui/settings_page.py` の `_build_engine_picker()` 内でローカル変数 `t` が翻訳関数 `t()` をシャドーイングする `UnboundLocalError` を検出。
- 変数名を `title_lbl` / `desc_lbl` へ修正し、日本語・英語の両モードでオフスクリーン UI スモークテスト合格を確認。

### アプリの起動コマンド
```powershell
.\.venv\Scripts\python.exe run.py
```

---

## Phase 4: Windows 固有の操作性修正（右 Alt・クリップボード貼り付け）

実機テストで判明した 3 つの Windows 固有問題を修正しました。

1. **右 Alt キー（`alt_right`）が反応しない問題**
   - **原因:** Windows 版 `pynput 1.7.6` は仮想キー `VK_RMENU (165)` を `Key.alt_r` ではなく **`Key.alt_gr`** として通知し、`Key.alt_r != Key.alt_gr` のため `key_listener.py` で無視されていた。
   - **修正（`src/key_listener.py`）:** `Key.alt_gr -> KeyCode.ALT_RIGHT` および `Key.alt -> KeyCode.ALT_LEFT` をマッピング追加。
2. **Alt 単体キー解放時にエディターのメニューバーへフォーカスが奪われる問題**
   - **原因:** Windows では Alt 単独押下・解放で `DefWindowProc` がメニューバーを起動するため、直後の自動 `Ctrl+V` が本文に届かない。
   - **修正（`src/key_listener.py`）:** Alt 単体ホットキー発火時に未割当仮想キー **`VK 0xE8`**（AutoHotkey の `#MenuMaskKey` と同じ手法）を送出してメニューバー起動を抑止。
3. **貼り付け時に旧クリップボード（コンソール全文等）が貼り付く問題**
   - **原因:** `src/input_simulation.py` のクリップボード復元待機（`0.15 秒`）がエディターの貼り付け完了より早く、かつ `'v'` 送信が IME 状態に依存する恐れがあった。
   - **修正（`src/input_simulation.py`）:** 明示的な仮想キー **`VK_V (0x56)`**＋20 ms 間隔での `Ctrl+V` 送信に変更し、クリップボード復元を **0.5 秒後の非同期タイマー（内容未変更時のみ復元）** へ改善。

---

## Phase 5: AMD GPU（Vulkan）対応 `whisper-server.exe` のビルド

### 1. ビルドツールの導入（PowerShell）
```powershell
winget install -e --id KhronosGroup.VulkanSDK
winget install -e --id Kitware.CMake
winget install -e --id BrechtSanders.WinLibs.POSIX.UCRT
```
※ インストール完了後、**PowerShell を開き直して** `PATH` と `VULKAN_SDK` を反映させる。

### 2. `whisper.cpp v1.9.5` を Vulkan 有効・ポータブル汎用 CPU 対応でビルド
```powershell
git clone --depth 1 --branch v1.9.5 https://github.com/ggml-org/whisper.cpp C:\tools\whisper.cpp
cd C:\tools\whisper.cpp
# 別 PC 配布用は必ず -DGGML_NATIVE=OFF と動的バックエンドを指定する
# （GGML_NATIVE=ON のままだと Zen 5 ビルド時に AVX-512 命令が混入し、Zen 2 等の別 PC で即終了する）
cmake -B build-portable -G "MinGW Makefiles" `
  -DGGML_VULKAN=ON -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=ON `
  -DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON `
  -DCMAKE_BUILD_TYPE=Release -DWHISPER_SDL2=OFF
cmake --build build-portable -j --target whisper-server
```
- 生成バイナリ: `C:\tools\whisper.cpp\build-portable\bin\whisper-server.exe`＋`ggml-vulkan.dll`＋`ggml-cpu-*.dll`（`x64` / `sse42` / `haswell` / `zen4` 等を実行時 CPUID で自動選択）

### 3. ggml モデルのダウンロード（PowerShell では必ず `curl.exe` を使用）
```powershell
curl.exe -L -o C:\tools\whisper.cpp\models\ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
```

### 4. WhisperWriter の設定
- **設定 → エンジンと GPU:**
  - エンジン: `whisper.cpp · Vulkan`
  - 認識言語: `ja`
  - サーバー実行ファイル: `C:\tools\whisper.cpp\build\bin\whisper-server.exe`
  - モデルファイル: `C:\tools\whisper.cpp\models\ggml-large-v3-turbo.bin`
  - 追加 DLL フォルダー: WinLibs の `mingw64\bin`（例: `%LOCALAPPDATA%\Microsoft\WinGet\Packages\BrechtSanders.WinLibs...\mingw64\bin`）
- **AMD 以外の PC（Intel / NVIDIA / GPU なし）との互換性:** Vulkan 版 `whisper-server.exe` は AMD・Intel・NVIDIA の各 GPU ドライバー同梱 `C:\Windows\System32\vulkan-1.dll` を利用し、非対応 GPU 環境では自動的に CPU 推論へフォールバックする。

---

## Phase 6: スタートアップ登録・解除スクリプトの作成

- `register_startup.bat`（新規・UTF-8 / CRLF）: ダブルクリックで `create_shortcut.ps1 -Autostart` を実行し、スタートアップ（`--autostart` 付き）・デスクトップ・スタートメニューにショートカットを作成。
- `unregister_startup.bat`（新規・UTF-8 / CRLF）: スタートアップフォルダーの `WhisperWriter.lnk` のみを削除。
- `create_shortcut.ps1`（改修）: 同フォルダーに `WhisperWriter.exe` があればポータブル版として直接起動ショートカットを作成し、なければソース版として `wscript.exe start_hidden.vbs` を指すよう自動判定化。
- **注意点:** `start_hidden.vbs` は同一フォルダー内の `.venv` を相対参照するため、スタートアップフォルダーへ直接コピーせず必ずショートカット経由で登録する。

---

## Phase 7: ライセンス監査と改変履歴の整備（GPL v3.0 準拠）

外部配布および GitHub 公開に向けて同梱コンポーネントのライセンスを全件確認。

| コンポーネント | ライセンス | 実施した対応 |
| --- | --- | --- |
| WhisperWriter-AMD 本体・改変部 | **GNU GPL v3.0** | `LICENSE` 保持、改変通知（第 5 条 a）、`source/` 同梱＋公開リポジトリ（第 6 条） |
| `whisper.cpp`（`whisper-server.exe`） | **MIT** | `THIRD_PARTY_LICENSES.txt` に著作権表示と MIT 全文を記載 |
| PySide6 / Qt 6 | **LGPL v3.0** | PyInstaller `--onedir` 動的リンク構成を維持＋ライセンス表記 |
| MinGW-w64 / GCC ランタイム DLL 5 本 | **GPL v3 + GCC Runtime Exception 3.1 / MIT** | 例外条項により再配布可。出典・ライセンスを明記 |
| Python 3.11 / 同梱 Python ライブラリ群 | **PSF-2.0 / MIT / BSD / Apache-2.0 / LGPL-3.0** | 全パッケージのライセンス一覧を `THIRD_PARTY_LICENSES.txt` へ集約 |

- 作成・更新した文書: `packaging/NOTICE_MODIFICATIONS.txt`、`packaging/THIRD_PARTY_LICENSES.txt`、`CHANGELOG.md`（`[2.0.2-amd-ja] - 2026-12-24`）、`README.md`、`README.ja.md`

---

## Phase 8: 日本語フォント改善（`Meiryo UI`）と日本語スクリーンショット 12 枚生成

### フォント文字化け対策（`src/ui/theme.py`）
- **原因:** Windows + Qt 6 環境では `Yu Gothic UI` と `font-weight: 500/600` の組み合わせでウェイト崩れや文字化けが発生することがあり、また等幅フォント（`Cascadia Mono` / `Consolas`）に日本語フォールバックがなかったため `chip` / `value` / `QPlainTextEdit` 内の日本語が崩れる可能性があった。
- **修正:**
  - UI フォントスタック: `Meiryo UI` → `Meiryo` → `BIZ UDPGothic` → `Noto Sans JP` → `MS UI Gothic` → `Yu Gothic UI` → `Segoe UI`
  - 等幅フォントスタック: `Cascadia Mono` → `Consolas` → `BIZ UDGothic` → `Meiryo UI` → `MS Gothic` → `Noto Sans JP`
  - `QFont.setFamilies()` と QSS の両方にフォールバックスタックを適用。

### 日本語 UI スクリーンショット全 12 枚の自動生成
- PySide6 の `QT_QPA_PLATFORM=offscreen` + `QT_SCALE_FACTOR=2`（2× HiDPI）+ `QT_QPA_FONTDIR=C:\Windows\Fonts` + `QFontDatabase.addApplicationFont`（`meiryo.ttc` 等）で、個人データや実環境パスを一切含まないダミー DB から 12 枚を自動生成し `assets/screenshots/ja/` に配置。
- `README.ja.md` の画像リンク全 12 件を `assets/screenshots/ja/*.png` へ差し替え、`INSTALL.ja.md` / `README.ja.md` のリポジトリ・Releases リンクを `HigeMaguro/WhisperWriter-AMD` へ更新（ローカルリンク切れ 0 件を確認）。

---

## Phase 9: ポータブル配布 ZIP のビルドと総合検証

### 1. PyInstaller の導入
```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

### 2. DLL 依存チェックと `build_release.ps1` の改善
- `pefile` で `whisper-server.exe` および MinGW ランタイム DLL 5 本（`libgcc_s_seh-1.dll`, `libstdc++-6.dll`, `libgomp-1.dll`, `libwinpthread-1.dll`, `libdl.dll`）のインポートテーブルを検査し、未同梱外部 DLL 0 件・`vulkan-1.dll` リンクを確認。
- `packaging/build_release.ps1` を以下へ改修:
  - バージョン既定値を `2.0.2-amd-ja` に設定
  - `register_startup.bat` / `unregister_startup.bat` / `create_shortcut.ps1` / 日英ドキュメント / `NOTICE_MODIFICATIONS.txt` / `THIRD_PARTY_LICENSES.txt` を同梱
  - GPL v3.0 対応ソース（`source/`）を同梱（`src/config.yaml`・`.db`・`__pycache__`・`.pyc` を厳格除外）
  - 非対話環境で失敗しやすい `Compress-Archive` を Python 標準 `zipfile` 方式へ変更

### 3. ビルド実行コマンド
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build_release.ps1 `
    -WhisperServer C:\tools\whisper.cpp\build\bin\whisper-server.exe `
    -MinGWBin "C:\Users\<ユーザー名>\AppData\Local\Microsoft\WinGet\Packages\BrechtSanders.WinLibs.POSIX.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe\mingw64\bin"
```

### 4. 生成物と検証結果
- **生成 ZIP:** `dist\WhisperWriter-AMD-2.0.2-amd-ja-win64.zip`（**85.5 MB** / 312 ファイル）
- **検証項目:**
  1. PyInstaller 6.22.3 ビルド（`WhisperWriter.exe` + `whisperwriter-mcp.exe`）: 終了コード 0（約 55 秒）
  2. `zipfile.testzip()` CRC 破損チェック: **0 件**
  3. 禁止ファイル検査（`config.yaml` / `.db` / `__pycache__` / `.venv` / 個人ユーザー名）: **0 件**
  4. `whisper-server.exe --help` をクリーン `PATH`（`whisper.cpp\` + `C:\Windows\System32` のみ）で実行: **終了コード 0**
  5. `whisperwriter-mcp.exe` の JSON-RPC 2.0 疎通（`initialize` / `tools/list` 4 ツール）: **正常応答**

---

## Phase 10: GitHub 公開と Releases 配布

### 1. `.gitignore` の保護追記（重要）
モデルファイル（1.62 GB）や Visual Studio キャッシュを誤コミットしないよう、`.gitignore` 末尾へ追加:
```gitignore
.vs/
models/
```

### 2. コミット＆Fork（`HigeMaguro/WhisperWriter-AMD`）へのプッシュ
```powershell
git status
git add -A
git commit -m "feat: add Japanese UI/docs, Windows Alt/clipboard fixes, startup scripts, and GPL-compliant portable build"

git remote add higemaguro https://github.com/HigeMaguro/WhisperWriter-AMD.git
git push -u higemaguro HEAD:main
```
※ 追加工数（`Meiryo UI` 修正・日本語スクリーンショット 12 枚・リンク更新）も同様にコミット＆プッシュ済み。

### 3. タグ付けと GitHub Releases への ZIP アップロード
```powershell
# タグを最新コミットへ付与してプッシュ
git tag -fa v2.0.2-amd-ja -m "v2.0.2-amd-ja: Japanese UI (Meiryo UI), Japanese docs/screenshots, Windows Alt/clipboard fixes, startup scripts"
git push --force higemaguro v2.0.2-amd-ja

# GitHub CLI (gh) でリリース作成＆ZIP 添付
gh release create v2.0.2-amd-ja "dist\WhisperWriter-AMD-2.0.2-amd-ja-win64.zip" `
  --repo HigeMaguro/WhisperWriter-AMD `
  --title "WhisperWriter AMD v2.0.2-amd-ja (日本語 UI・ポータブル版)" `
  --notes "日本語 UI（Meiryo UI・日英即時切替）、日本語ドキュメント・スクリーンショット、Windows 右 Alt / クリップボード貼り付け改善、スタートアップ登録バッチ、GPL v3.0 準拠ソース同梱の Windows ポータブル版です。"
```

### 4. 別 PC での導入手順
1. `https://github.com/HigeMaguro/WhisperWriter-AMD/releases/latest` から `WhisperWriter-AMD-2.0.2-amd-ja-win64.zip` をダウンロードして任意のフォルダー（例: `C:\Programs\WhisperWriter`）に展開。
2. `WhisperWriter.exe` を起動（初回起動時に `ggml-large-v3-turbo.bin` 約 1.6 GB を自動ダウンロード）。
3. **「設定 → エンジンと GPU」** で認識言語を `ja` にして **「保存して適用」**。
4. 自動起動したい場合は同フォルダー内の `register_startup.bat` をダブルクリック（解除は `unregister_startup.bat`）。
