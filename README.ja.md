<h1 align="center">WhisperWriter AMD（日本語ドキュメント）</h1>

<p align="center">
  <b>Windows 向け・ローカル GPU アクセラレーション対応の音声入力ツール</b><br>
  ホットキーを押して話すだけで、フォーカス中のあらゆるウィンドウにテキストを入力します。<br>
  <b>AMD Radeon GPU</b> および <b>Claude Code</b> へのプロンプト音声入力に最適化されています。
</p>

<p align="center">
  <a href="README.md">English</a> | <b>日本語</b> | <a href="INSTALL.ja.md">インストールガイド（日本語）</a> | <a href="https://github.com/HigeMaguro/WhisperWriter-AMD/releases/latest">Releases（ポータブル版）</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-2.0.2--amd-orange" alt="version 2.0.2-amd">
  <img src="https://img.shields.io/badge/python-3.11-blue" alt="Python 3.11">
  <img src="https://img.shields.io/badge/UI-PySide6%20%2F%20Qt%206-41cd52" alt="PySide6 / Qt 6">
  <img src="https://img.shields.io/badge/GPU-AMD%20Vulkan-ed1c24" alt="AMD Vulkan">
  <img src="https://img.shields.io/badge/license-GPL--3.0-lightgrey" alt="GPL-3.0">
</p>

<p align="center">
  <img src="assets/screenshots/ja/main-window.png" alt="WhisperWriter メインウィンドウ: 左側にセッション一覧、中央に選択セッションの音声入力履歴、右側に Claude Code・エンジンパネル" width="900">
</p>

> **注記:** 本ドキュメントはソースコード（`v2.0.2-amd`）の解析結果に基づき、`README.md` の内容に加えて最新実装（ポート競合の自動回避、初回モデル自動ダウンロード、UI の日本語／英語切替、日本語利用時の注意点など）を反映した日本語版です。

---

## 主な特長

- **AMD GPU で高速動作:** [whisper.cpp](https://github.com/ggml-org/whisper.cpp) + Vulkan により、AMD Radeon の外付け GPU / 内蔵 GPU（iGPU）上で Whisper をローカル実行します。Radeon 8060S では `large-v3-turbo` を使って 11 秒の音声を約 0.5 秒（実時間の約 **24 倍速**）で文字起こしできます。
- **どのウィンドウにも入力可能:** ターミナル、エディター、ブラウザー、チャットなど、フォーカス中の入力欄へ直接テキストを出力します。
- **すべての音声入力を自動記録:** すべてのディクテーション（音声入力）をセッション単位で整理し、全文検索可能なローカル履歴として保存します。
- **Claude Code に最適化:** ターミナルやデスクトップアプリ上の Claude Code を自動検出し、誤送信を防ぐため Enter キーを抑止します。ファイル名のバッククォート自動囲み、セッション全体のコンテキスト送信、さらに内蔵 MCP サーバー経由で Claude Code から過去の音声入力履歴を検索・参照する機能も備えています。
- **セッション要約:** ローカル LLM を使い、セッション内容から「決定事項・タスク・未解決の質問」を箇条書きで要約できます。
- **騒音環境にも強い:** ノイズフロア追従＋厳格な音声区間検出（WebRTC VAD）とハルシネーション除去フィルターにより、キーボード打鍵音・ファン騒音・無音区間から架空のテキストが生成されるのを防ぎます。
- **完全ローカル・プライバシー保護:** すべてが自分の PC 内で完結します。クラウド送信・アカウント登録・テレメトリは一切ありません。

## 目次

1. [動作の仕組み](#動作の仕組み)
2. [インストール](#インストール)
3. [初めての音声入力](#初めての音声入力)
4. [アプリ画面ガイド](#アプリ画面ガイド)
5. [Claude Code との連携](#claude-code-との連携)
6. [セッションと履歴検索](#セッションと履歴検索)
7. [ライトテーマとダークテーマ](#ライトテーマとダークテーマ)
8. [固有名詞や専門用語の認識精度を高める](#固有名詞や専門用語の認識精度を高める)
9. [設定リファレンス](#設定リファレンス)
10. [トラブルシューティング](#トラブルシューティング)
11. [開発者向け情報](#開発者向け情報)
12. [クレジットとライセンス](#クレジットとライセンス)

## 動作の仕組み

```mermaid
flowchart LR
    A["ホットキー<br/>Ctrl+Shift+Space"] --> B["マイク入力"]
    B --> C["音声区間検出<br/>ノイズフロア + WebRTC VAD"]
    C -->|発話区間のみ| D["whisper.cpp サーバー<br/>GPU 上で Vulkan 実行"]
    D --> E["後処理・整形<br/>ハルシネーション除去、<br/>単語置換、任意でローカル LLM 補正"]
    E --> F["フォーカス中の<br/>ウィンドウへ入力"]
    E --> G[("セッション履歴<br/>SQLite + FTS5 全文検索")]
    G --> H["MCP サーバー"]
    H --> I["Claude Code"]
```

1. ホットキーを押すと、画面下部に小さなフローティングピル（録音インジケーター）が表示され、録音待機状態になります。
2. 音声区間検出（`SpeechSegmenter`）が背景ノイズフロアと WebRTC VAD の両方を使って実際の発話のみを抽出するため、打鍵音・ファン音・無音は無視されます。発話が途切れると録音区間が終了します。
3. 切り出された音声（16 kHz モノラル WAV）は、GPU 上で常駐しているローカルの **whisper.cpp** サーバー（`whisper-server.exe`）へ HTTP 送信されます。モデルがメモリに常駐しているため、毎回の入力は推論時間のみで完了します。
4. 文字起こし結果に後処理（改行の空白化、ハルシネーション除去、単語置換、任意の LLM 補正、Claude Code 向け整形）を適用し、元のウィンドウへ入力すると同時に現在のセッションへ保存します。
5. Claude Code は内蔵の読み取り専用 MCP サーバー経由で、保存されたセッション履歴を後から検索・参照できます。

## インストール

インストール方法は、Python やビルド不要の **ポータブル版ダウンロード** と、CPU 用 `faster-whisper` を含む全機能が使える **ソースからのインストール** の 2 通りがあります。

<a id="portable-install"></a>
### クイックインストール（ポータブル版）

1. [最新リリース](https://github.com/HigeMaguro/WhisperWriter-AMD/releases/latest) から `WhisperWriter-AMD-<version>-win64.zip`（例: `WhisperWriter-AMD-2.0.2-amd-ja-win64.zip`）をダウンロードし、任意のフォルダー（例: `C:\Programs\WhisperWriter`）に展開します。
2. `WhisperWriter.exe` を起動します。初回起動時に `large-v3-turbo` モデル（1.6 GB）が `models` フォルダーへ自動的にダウンロードされ（プログラムフォルダーが読み取り専用の場合は `%APPDATA%\WhisperWriter\models` へ保存）、進捗がトップバーのステータスピルに表示されます。別のモデルを使いたい場合は、`ggml-*.bin` ファイルを `models` フォルダーに配置してください（候補一覧は `models\README.txt` に記載されています）。同梱の Vulkan 版 `whisper-server.exe` とモデルは自動検出され、設定画面のエンジンカードに使用中の GPU 名が表示されます（Vulkan 対応 GPU がない環境では自動的に CPU へフォールバックします）。

設定ファイル（`config.yaml`）および履歴データベース（`sessions.db`）は `%APPDATA%\WhisperWriter` に保存されるため、新しいリリースのプログラムフォルダーへ置き換えても設定や履歴は失われません。**Settings → Claude Code → Add to Claude Code** をクリックすると、同梱の `whisperwriter-mcp.exe` が登録されます。

> **補足:** ポータブル版には `faster-whisper` エンジンは含まれません（設定が `faster-whisper` になっていても同梱の `whisper.cpp` へ自動切替されます）。`faster-whisper` が必要な場合はソースからインストールしてください。

以下は、ソースからインストールする手順です。

### 動作要件

| 項目 | 要件 |
| --- | --- |
| OS | Windows 10 または Windows 11 |
| Python | **3.11**（固定依存パッケージ `numba`/`llvmlite` の制約により 3.12 以降は非対応。`start.bat` は 3.11 / 3.10 を探索） |
| Git | [git-scm.com](https://git-scm.com/downloads) |
| GPU（推奨） | Vulkan 対応 GPU（AMD Radeon 外付け GPU / iGPU、Intel Arc、NVIDIA） |
| ディスク空き容量 | アプリ本体＋モデルで約 2 GB 以上（`large-v3-turbo` は 1.6 GB） |

> **GPU がない場合:** 内蔵の `faster-whisper` エンジンを使って CPU でも動作します。[ステップ 3](#step-3-build-whispercpp) をスキップし、ステップ 4 で *faster-whisper* を選択してください。

### ステップ 1: ソースコードを取得する

```bash
git clone https://github.com/HigeMaguro/WhisperWriter-AMD
cd WhisperWriter-AMD
```

### ステップ 2: Python 環境を作成し依存パッケージをインストールする

```bash
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt "setuptools<81"
```

CPU エンジンで使用される `ctranslate2` が `pkg_resources` をインポートするため、`setuptools<81` の指定が必要です。

> **ヒント:** 付属の `start.bat` をダブルクリックすると、初回起動時に `.venv` の作成と `requirements.txt`・`setuptools<81` のインストールを自動で実行して起動することもできます。

<a id="step-3-build-whispercpp"></a>
### ステップ 3: Vulkan 対応 whisper.cpp をビルドする（AMD GPU）

オリジナルの `faster-whisper` エンジンは CPU と NVIDIA CUDA のみ対応のため、AMD GPU は活用されません。本フォークでは代わりに、Vulkan 対応でビルドしたローカルの `whisper-server` を使用します。whisper.cpp 公式からは Windows 向け Vulkan ビルド済みバイナリが配布されていないため、初回のみローカルでビルドします（所要時間は約 5 分）。

**3a. ビルドツールをインストールする**（任意のターミナルで実行し、UAC 確認を許可してください）:

```bash
winget install -e --id KhronosGroup.VulkanSDK
winget install -e --id Kitware.CMake
winget install -e --id BrechtSanders.WinLibs.POSIX.UCRT
```

これにより Vulkan SDK（`C:\VulkanSDK`）、CMake、MinGW-w64 C++ コンパイラーがインストールされます。`PATH` を反映させるため、インストール後に**新しいターミナル**を開き直してください。

**3b. サーバーをビルドする:**

```bash
git clone --depth 1 --branch v1.9.5 https://github.com/ggml-org/whisper.cpp C:\tools\whisper.cpp
cd C:\tools\whisper.cpp
cmake -B build -G "MinGW Makefiles" -DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release -DWHISPER_SDL2=OFF
cmake --build build -j --target whisper-server
```

ビルドが完了すると `C:\tools\whisper.cpp\build\bin\whisper-server.exe` が生成されます。Visual Studio（MSVC）でビルドする場合は `-G "MinGW Makefiles"` を省いて実行してください。AMD iGPU を Vulkan 経由で正しく認識させるため、whisper.cpp は **v1.8.1 以降**を使用してください。

**3c. モデルをダウンロードする**（faster-whisper 形式ではなく **ggml 形式**）:

```bash
curl -L -o C:\tools\whisper.cpp\models\ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
```

| モデル | サイズ | 特徴 |
| --- | --- | --- |
| `ggml-large-v3-turbo.bin` | 1.6 GB | **推奨。** 高速かつ高精度。日本語にも対応。 |
| `ggml-large-v3.bin` | 3.1 GB | 最高精度だが速度は turbo の約半分。 |
| `ggml-small.bin` | 466 MB | 非力な iGPU やメモリが少ない環境向け。 |

> **補足:** `model_path` を空欄かつ `auto_start: true` のまま `whispercpp` を起動した場合、アプリが自動的に `ggml-large-v3-turbo.bin` を `models/`（または `%APPDATA%\WhisperWriter\models`）へダウンロードします。

**3d. 任意: GPU が認識されているか確認する**（一度だけ手動起動して確認）:

```bash
C:\tools\whisper.cpp\build\bin\whisper-server.exe -m C:\tools\whisper.cpp\models\ggml-large-v3-turbo.bin
```

ログに `ggml_vulkan: 0 = AMD Radeon ...` および `using Vulkan0 backend` と表示されれば GPU が有効です。確認後は `Ctrl+C` で停止してください。以降は WhisperWriter が自動で起動・停止します。

### ステップ 4: 初回起動とエンジン設定

```bash
python run.py
```

初回起動時は **Settings → Engine & GPU**（設定 → エンジンと GPU）画面が開きます。

<p align="center">
  <img src="assets/screenshots/ja/settings-engine.png" alt="設定ページのエンジンと GPU 画面。whisper.cpp Vulkan エンジンが選択され、AMD Radeon 8060S で準備完了になっている状態" width="820">
</p>

1. **whisper.cpp · Vulkan** をクリックします（GPU がない場合は *faster-whisper* を選択）。
2. **Server binary** に `whisper-server.exe` のパス、**Model file** に `.bin` モデルファイルのパスを設定します。
3. **Language**（言語）: 日本語で主に使う場合は `ja` を指定すると認識が安定します（空欄で自動検出）。
4. **Extra DLL folder**: MinGW ビルドでサーバー起動に失敗する場合は、MinGW の `bin` フォルダー（`%LOCALAPPDATA%\Microsoft\WinGet\Packages\BrechtSanders.WinLibs...\mingw64\bin`）を指定します（MSVC ビルドでは空欄で構いません）。
5. **Save & apply**（保存して適用）をクリックします。

トップバーのステータスピルが **Ready · whisper.cpp · Vulkan · large-v3-turbo** に変わり、エンジンカードに検出された GPU 名（例: `AMD Radeon(TM) 8060S Graphics`）が表示されればセットアップ完了です。*no GPU found* と表示された場合は、whisper.cpp が Vulkan 無効でビルドされている可能性があります。

> **ポート 8080 競合の自動回避（v2.0.2-amd 以降）:** 既定のポート 8080 が Docker や WSL など別アプリで使用されている場合、`whisper-server` 以外からの応答を検知すると自動的に空きポートを選んでサーバーを起動します。

### ステップ 5: Windows 起動時の自動起動とランチャー（任意）

| ファイル | 役割 |
| --- | --- |
| `start.bat` | コンソールウィンドウ付きで WhisperWriter を起動します（ログ確認に便利）。初回起動時は `.venv` 作成と依存パッケージ導入も自動実行します。 |
| `start_hidden.vbs` | コンソールなしで `.venv\Scripts\pythonw.exe` 経由でバックグラウンド起動します（システムトレイ常駐）。 |
| `create_shortcut.ps1` | デスクトップとスタートメニューに WhisperWriter アイコン付きショートカットを作成します（ポータブル版・ソース版両対応）。`-Autostart` を付けて実行するとログイン時自動起動用ショートカット（`--autostart` 引数付き）も作成されます。 |
| `register_startup.bat` / `unregister_startup.bat` | ダブルクリックで Windows スタートアップへの自動起動登録／解除を行います。設定の **ログイン時はトレイに最小化起動（Start in tray at login）** がオンの場合はトレイ最小化状態で起動します。 |

ウィンドウを閉じてもアプリは終了せず、**システムトレイ**に常駐します。完全に終了する場合はトレイアイコンを右クリックし **Quit (stops GPU servers)** を選んでください（GPU サーバーも同時に停止されます）。起動中に再度アプリを起動すると、二重起動せず既存ウィンドウが前面に表示されます。

NVIDIA / CUDA 環境や `pip` まわりの詳細なトラブル対応については [INSTALL.ja.md](INSTALL.ja.md) も参照してください。

## 初めての音声入力

1. メモ帳、ターミナル、チャット欄など、任意のテキスト入力欄をクリックします。
2. **`Ctrl+Shift+Space`** を押して話し始めます。
3. 画面下部にフローティングの録音ピルが表示されます。

| 録音中（Listening） | 文字起こし中（Transcribing） | 入力完了（Done） |
| :---: | :---: | :---: |
| <img src="assets/screenshots/ja/overlay-recording.png" alt="録音中のピル: タイマー、リアルタイム波形、出力先ウィンドウを表示" width="300"> | <img src="assets/screenshots/ja/overlay-transcribing.png" alt="GPU で文字起こし中のピル" width="230"> | <img src="assets/screenshots/ja/overlay-typed.png" alt="入力完了カード: 入力されたテキストと出力先アプリを表示" width="300"> |
| 経過時間、リアルタイム波形、使用マイク、出力先ウィンドウを表示。**■** で停止して文字起こし、**✕** で破棄キャンセル。 | GPU 上で音声を文字起こし中。 | 元のウィンドウにテキストが入力されます。多くのアプリでは `Ctrl+Z` で取り消せます。 |

4. 話し終えて少し間を置くと（既定では 1.2 秒の無音）、カーソル位置にテキストが自動入力されます。

録音ピルはキーボードフォーカスを一切奪わない（`WindowDoesNotAcceptFocus`）ため、常に元のウィンドウへ確実に入力されます。

### 録音モード

メインウィンドウ下部の録音ドックから 4 つのモードを切り替えられます。

| モード（UI 表記） | 動作 | 向いている用途 |
| --- | --- | --- |
| **Continuous**（既定） | 発話の切れ目ごとに入力し、そのまま録音を継続します。文字起こし中もマイクを開いたままにするため、続けて話した内容を取りこぼしません。停止はホットキーまたは **■** ボタン。 | 長時間の連続音声入力 |
| **Voice detect** | 話し終えて無音になるまで録音し、文字起こし・入力後に自動停止します。 | 1 プロンプト・1 メッセージずつの入力 |
| **Toggle** | ホットキーを 1 回押して開始、もう一度押して停止します。 | 考えながら長い間を挟んで話すとき |
| **Hold** | ホットキーを押し続けている間だけ録音します。 | プッシュ・トゥ・トーク運用 |

### キーボードショートカット

| ショートカット | 操作 |
| --- | --- |
| `Ctrl+Shift+Space` | どのアプリからでも音声入力を開始／停止（設定で変更可能。マウスボタンにも対応） |
| `Ctrl+K` | コマンドパレットを開く（セッション全文検索とコマンド実行） |
| `Ctrl+N` | 新しいセッションを作成 |
| `Ctrl+F` | サイドバーの全履歴検索欄へフォーカス |
| `Ctrl+,` | 設定画面を開く |
| `Esc` | コマンドパレット／設定を閉じる、検索語をクリア |

## アプリ画面ガイド

<p align="center">
  <img src="assets/screenshots/ja/main-window-tour.png" alt="番号付き注釈入りのメインウィンドウ全体像" width="900">
</p>

| # | UI 要素 | 説明 |
| :-: | --- | --- |
| 1 | **エンジン状態** | エンジンの状態（起動中 / 準備完了 / エラー）とモデル名を表示。右側に実測処理速度（例: `24× realtime`）を表示。 |
| 2 | **ホットキー表示** | 現在設定されている音声入力ショートカット。 |
| 3 | **コマンドパレット** | `Ctrl+K` で起動。テキスト検索で任意のセッションへ移動、または各種コマンドを実行。 |
| 4 | **New session** | 新規セッションを開始。無操作が 30 分（設定可）続いた場合も自動で新しいセッションが作成されます。 |
| 5 | **セッション一覧** | 日付ごとにグループ化された全セッション。ドット印が付いたセッションに新しい音声入力が追加されます。右クリックでメニュー表示。 |
| 6 | **セッションタイトル** | ダブルクリックで名前変更。直下に開始時刻・入力件数・単語数・合計音声長を表示。 |
| 7 | **Send session / Send last dictation** | **Send session** はセッション全体をコンテキストとして Claude アプリまたは Claude Code ターミナルへ送信、**Send last dictation** は直近の 1 件のみ送信。**⋯** メニューにはコンテキストコピー・名前変更・要約・Markdown エクスポート・削除があります。 |
| 8 | **要約（Summary）** | ローカル LLM で生成したセッション要約（決定事項・タスク・未解決事項）を表示。 |
| 9 | **ディクテーション項目** | 時刻、音声長、出力先ウィンドウ、処理時間、LLM 補正の有無を表示。各アイコンから Claude へ送信・コピー・削除が可能。 |
| 10 | **録音ボタン** | 他アプリへタイピングせず、現在表示中のセッションだけに記録します。再クリックで停止。 |
| 11 | **録音モード切替** | Continuous / Voice detect / Toggle / Hold を切り替え。左横のマイクボタンから使用するマイクも即時変更できます。 |
| 12 | **CLAUDE CODE LINK** | MCP サーバーの登録状態と公開ツール一覧を表示。未登録時は「Set up」ボタンから設定画面へ移動できます。 |
| 13 | **SMART DICTATION** | Claude Code 認識入力、ファイル名のバッククォート囲み、Enter 抑止、ローカル LLM 補正のクイックトグル。 |
| 14 | **PROJECT VOCABULARY** | Whisper に最初から正しく綴らせたい固有名詞・ファイル名・専門用語のチップ一覧。 |
| 15 | **ENGINE 統計** | 使用エンジン、サーバーが稼働中の GPU、モデル名、平均レイテンシ、平均速度を表示。 |

## Claude Code との連携

### プロンプトの音声入力

**Claude Code aware typing**（`claude_code.smart_terminal_mode`、既定でオン）を有効にしておくと、フォーカス中のウィンドウが Claude Code を実行しているターミナル・エディターまたは Claude デスクトップアプリの場合に以下が自動適用されます。

- **Enter キーを自動で押さない**（`suppress_enter`）: 入力内容を自分の目で確認してから送信できます。
- **ファイル名をバッククォートで囲む**（`backtick_filenames`）: 例として *"open auth_guard.py"* が ``open `auth_guard.py` `` に変換されます（`.py`, `.ts`, `.tsx`, `.cs`, `.json`, `.md`, `.yaml` など主要な拡張子に対応）。
- **"cloud code" の自動補正**: Whisper が聞き誤りやすい `cloud code` を自動的に `Claude Code` へ修正します。
- 履歴に出力先として `Windows Terminal · Claude Code` や `Claude app` のようにラベル付けされます。

判定対象は **Claude デスクトップアプリ（`claude.exe`）** および **ターミナル／エディター上の Claude Code**（Windows Terminal、VS Code、Cursor、Windsurf、PowerShell、Command Prompt、WezTerm、Alacritty、Git Bash、JetBrains IDE 等で、ウィンドウタイトルに `✳` やスピナー、`Claude Code`、`claude` を含み、かつ `claude.exe` または `node.exe` プロセスが実行中の場合）です。通常のターミナル操作には干渉しません。

典型的な使い方: Claude Code の入力欄にカーソルを置く → ホットキーを押して指示を話す → 入力されたプロンプトを確認 → 自分で Enter を押して送信。

### セッションや直近の入力を Claude へ送る

セッションヘッダーの 2 つのボタン（コマンドパレットや **⋯** メニューからも実行可能）で素早く送信できます。

| ボタン | 送信内容 |
| --- | --- |
| **Send last dictation** | そのセッションで最後に話した 1 件だけをプレーンテキストで送信します。 |
| **Send session** | 要約を含むセッション全体を `<dictation-session>` コンテキストブロックとして送信します。背景情報ごと渡したいときに便利です。 |

各ディクテーションカードにも個別の送信アイコンがあります。WhisperWriter は直前に使用していた Claude ウィンドウ（デスクトップアプリまたは Claude Code ターミナル）を検出して前面に表示し、テキストを貼り付けて Enter で送信します。貼り付け後に自分で質問を書き足してから送りたい場合は、**Settings → Claude Code → Send buttons submit right away**（`submit_on_send`）をオフにしてください。Claude ウィンドウが開いていない場合は自動的にクリップボードへコピーされます。

### Claude Code から過去の履歴を参照する（MCP サーバー）

内蔵の MCP サーバーを一度登録しておくと、Claude Code が過去の音声入力履歴を検索・閲覧できるようになります。

<p align="center">
  <img src="assets/screenshots/ja/settings-claude-code.png" alt="設定ページの Claude Code 設定画面。MCP 登録コマンドと Claude Code に追加ボタンを表示" width="820">
</p>

1. **Settings → Claude Code** を開きます。
2. **Add to Claude Code** をクリックします（内部で `claude mcp add` を自動実行します）。`claude` CLI が `PATH` にない場合は **Copy command** でコマンドをコピーし、ターミナルから手動実行してください。

   ```bash
   claude mcp add --scope user whisperwriter -- C:\WhisperWriter-AMD\.venv\Scripts\python.exe C:\WhisperWriter-AMD\src\mcp_server.py
   ```

   ※ ポータブル版では自動的に同梱の `whisperwriter-mcp.exe` を使うコマンドが生成されます。別の DB パスを指定したい場合は `--db <パス>`（または環境変数 `WHISPERWRITER_DB`）を使用できます。

3. 新しい Claude Code セッションを開始し、`claude mcp list` で `whisperwriter` が登録されていることを確認します。

登録後、Claude Code から次の 4 つの読み取り専用ツールが利用できます。

| ツール名 | 機能 |
| --- | --- |
| `search_dictations` | すべての音声入力履歴を全文検索（スニペット付き） |
| `list_sessions` | 最近のセッション一覧（ID・タイトル・時刻・件数・単語数・要約有無）を取得 |
| `get_session` | 指定セッションの全文と要約を Markdown 形式で取得（ID 省略時は最新セッション） |
| `recent_dictations` | 直近の音声入力を時系列で取得（`since_minutes` で直近 N 分間に絞り込み可能） |

Claude Code への指示の例:

> *「今朝話した認証リファクタリングの音声メモを確認して、その続きを進めて」*
>
> *「トークン更新フローについて以前音声入力した内容を履歴から探して」*
>
> *「最新の音声入力セッションを読んでタスクリストに整理して」*

この MCP サーバー（`src/mcp_server.py`）は Python 標準ライブラリのみで動作するため起動が瞬時に完了し、SQLite データベースを **読み取り専用（`mode=ro`）** で開きます。本体アプリが WAL モードで書き込み中でも並行して安全に参照できます。

## セッションと履歴検索

| サイドバーでの検索 | コマンドパレット（`Ctrl+K`） |
| :---: | :---: |
| <img src="assets/screenshots/ja/search.png" alt="サイドバー検索で一致したセッションとスニペットを表示" width="440"> | <img src="assets/screenshots/ja/command-palette.png" alt="コマンドパレットで一致箇所をハイライト表示" width="380"> |

- すべての音声入力について、後処理後のテキスト、エンジン生出力（`raw_text`）、出力先アプリ名・ウィンドウタイトル、音声長、推論時間、使用エンジン、LLM 補正有無が保存されます。
- 無操作時間が **30 分**（設定変更可、`0` で自動分割無効）を超えると新しいセッションが自動作成されます。**New session** で手動作成することも、過去セッションを開いて **Continue here** で続きに追記することもできます。
- 検索は SQLite FTS5（`unicode61` トークナイザー）による前方一致の全文検索です（例: `refr tok` で *"refresh flow … bearer tokens"* に一致）。
  > **日本語検索に関する補足:** 現在の実装（`src/sessions.py`）では `unicode61` トークナイザーを使用しているため、空白や記号で区切られた語の前方一致で検索されます（形態素分割や trigram 検索ではありません）。
- セッションの右クリック（または **⋯** メニュー）から、**名前変更（Rename）**、**ローカル LLM による要約（Summarise with local LLM）**、**Claude へ送信**、**コンテキスト／Markdown コピー**、**`.md` ファイル書き出し（Export Markdown…）**、**削除**が行えます。
- **要約機能**を使うには、[固有名詞や専門用語の認識精度を高める](#固有名詞や専門用語の認識精度を高める) に記載のローカル LLM サーバー設定が必要です。生成された要約はセッションに保存され、タイムライン上部に表示されるほか、送信・エクスポート・MCP 出力にも含まれます。
- 履歴データベースは既定で `%APPDATA%\WhisperWriter\sessions.db` の単一 SQLite ファイルに保存されます（ファイルをコピーするだけでバックアップ可能）。履歴保存を無効にしたい場合は **Settings → Sessions & storage → Enabled** をオフにしてください。

## ライトテーマとダークテーマ

<p align="center">
  <img src="assets/screenshots/ja/main-window-light.png" alt="ライトテーマの WhisperWriter メインウィンドウ" width="820">
</p>

**設定 → 外観と表示言語（Settings → Appearance）** で、**表示言語（自動 / 日本語 / English）**、ダーク／ライト／Windows 設定追従（**システム**）テーマ、4 色のアクセントカラー（オレンジ / アンバー / ブルー / バイオレット）を切り替えられます。保存すると再起動なしで即座に反映されます（既定の「自動」は Windows の表示言語に従います）。

<p align="center">
  <img src="assets/screenshots/ja/settings-appearance.png" alt="外観と表示言語設定画面: 表示言語・テーマ・4 色のアクセントカラー" width="820">
</p>

## 固有名詞や専門用語の認識精度を高める

<p align="center">
  <img src="assets/screenshots/ja/settings-correction.png" alt="設定ページの補正と語彙画面" width="820">
</p>

負荷の軽い順に 3 つの仕組みを利用できます。

1. **プロジェクト語彙（Project vocabulary）:** 固有名詞・ファイル名・専門用語をカンマ区切りまたは改行区切りで列挙します（例: `auth_guard.py, FastAPI, pytest`）。Whisper の `initial_prompt` の末尾に付与されるため、速度低下なしで最初から正しく認識されやすくなります。
2. **単語置換（Word replacements）:** モデルが毎回誤認識する語を `誤 = 正` または `誤 -> 正` 形式で 1 行 1 ルールずつ登録します（例: `cloud code = Claude Code`）。速度低下はありません。
   > **補足（実装仕様）:** 置換処理は正規表現の単語境界（`\b`）かつ大文字小文字無視で適用されるため、主にスペース区切りの英数字・技術用語に効果的です。
3. **ローカル LLM 補正および要約（既定ではオフ）:** 毎回の文字起こし結果を同じ GPU 上の小型ローカル LLM（[llama.cpp](https://github.com/ggml-org/llama.cpp) の `llama-server.exe`）に通し、文章を書き換えずに句読点・大文字小文字・明らかな聞き間違いだけを修正します（追加レイテンシは約 0.4〜1 秒）。whisper.cpp と同様に `-DGGML_VULKAN=ON` で llama.cpp をビルドし、GGUF モデルをダウンロードしてパスを設定してください。検証では *Gemma-3-4B-it Q4_K_M* が良好な結果を示しています。LLM サーバーがエラーまたはタイムアウトした場合は、自動的に元の文字起こしテキストがそのまま使われるフェイルオープン設計です。
   > **日本語でローカル LLM 補正を使う場合の重要ポイント:** ソースコード内蔵の既定プロンプト（`src/transcription.py` の `DEFAULT_LLM_SYSTEM_PROMPT`）はオランダ語・英語向けに書かれています。日本語の音声入力を補正したい場合は、**Settings → Correction & vocabulary → System prompt** に日本語用の補正プロンプト（例: 「あなたは音声入力の校正アシスタントです。話された意味や語句を変えず、句読点・漢字変換・明らかな誤認識のみを修正し、修正後のテキストだけを返してください。質問文であっても回答せず校正のみ行ってください。」）を設定することを強く推奨します。

**ハルシネーション除去フィルター（Filter Whisper hallucinations、既定でオン）** は、Whisper が無音や雑音に対して生成しがちなフレーズ（*"Thank you."*、*"Thanks for watching!"*、`[BLANK_AUDIO]`、`(music)`、`♪` など）が発話全体を占める場合に自動で破棄します。

## 設定リファレンス

すべての設定はアプリ内の設定画面から変更できます。**Save & apply** を押すとアプリを再起動せず即座に反映され、設定が変わったエンジン／サーバーだけが再起動されます。

設定ファイルの保存先:
- **ソースから実行時:** `src/config.yaml`
- **ポータブル版実行時:** `%APPDATA%\WhisperWriter\config.yaml`

注釈付きのサンプルは [`config.yaml.example`](config.yaml.example)、全項目の既定値と説明は [`src/config_schema.yaml`](src/config_schema.yaml) を参照してください。

| セクション（UI 表記） | 主な設定項目 |
| --- | --- |
| **Engine & GPU** | エンジン（`whispercpp` / `faster-whisper`）、言語（`language`: ISO-639-1、日本語は `ja`）、Temperature、サーバーバイナリ、モデルファイル、追加 DLL フォルダー、ホスト／ポート、自動起動、CPU スレッド数、faster-whisper 詳細設定 |
| **Hotkeys & recording** | 音声入力ホットキー（既定 `ctrl+shift+space`、マウスボタン可）、Enter なし入力ホットキー（`activation_key_no_enter`）、録音モード（既定 `continuous`）、マイク選択（Windows MME 経由で自動リサンプリング）、停止までの無音時間（既定 1200 ms）、最小発話時間（既定 300 ms）、ノイズ除去強度（`vad_aggressiveness` 0〜3、既定 3）、サンプルレート（既定 16000 Hz）、入力バックエンド |
| **Output & typing** | テキスト挿入方式（`pynput` / `clipboard` / `ydotool` / `dotool`。日本語入力や文字欠け防止には **`clipboard`** 推奨）、入力後の Enter 送信、貼り付け後のクリップボード復元、末尾スペース追加／ピリオド除去／小文字化、完了ビープ音、フローティングピル非表示、ログイン時トレイ起動 |
| **Correction & vocabulary** | プロジェクト語彙、ハルシネーションフィルター、単語置換、初期プロンプト、ローカル LLM 補正・要約（`llama-server.exe` パス、GGUF モデル、ポート 8081、GPU レイヤー数、コンテキスト長、システムプロンプト、タイムアウト） |
| **Claude Code** | Claude Code 認識入力、Claude Code 内での Enter 抑止、ファイル名のバッククォート囲み、送信ボタン即時確定（`submit_on_send`）、MCP 登録 |
| **Sessions & storage** | 履歴保存の有効／無効、セッション自動分割までの無操作分数（既定 30 分）、SQLite データベースファイルの場所 |
| **外観と表示言語（Appearance）** | 表示言語（`ui_language`: 自動 / 日本語 / English）、テーマ（ダーク / ライト / システム）、アクセントカラー（オレンジ / アンバー / ブルー / バイオレット） |

## トラブルシューティング

| 症状 | 対処方法 |
| --- | --- |
| ステータスが **whisper.cpp server not running** になる | **Server binary** と **Model file** のパスを確認してください。MinGW ビルドの場合は **Extra DLL folder** に MinGW の `bin` フォルダーを指定し、**Restart engine** をクリックします。 |
| エンジンカードに **no GPU found** と表示される | whisper.cpp が Vulkan なしでビルドされているか、GPU ドライバーが古い可能性があります。`-DGGML_VULKAN=ON` でリビルドし、AMD ドライバーを更新してください（whisper.cpp は v1.8.1 以降が必要）。詳細なサーバーログは `%APPDATA%\WhisperWriter\whisper-server.log` で確認できます。 |
| **Summary failed: no local LLM server is running** と表示される | **Settings → Correction & vocabulary** で llama.cpp（`llama-server.exe` と GGUF モデル）を設定し、LLM correction を有効にしてください。 |
| **Send session** / **Send last dictation** がクリップボードにコピーされるだけ | 対象の Claude ウィンドウが見つかっていません。Claude デスクトップアプリ、またはタイトルに `✳` や「Claude Code」が表示されているターミナルを開いた状態で実行するか、`Ctrl+V` で貼り付けてください。 |
| 話していない言葉が勝手に文字起こしされる | **Noise rejection (0–3)** を `3` に上げ、**Minimum speech (ms)** を増やし、**Filter Whisper hallucinations** をオンのままにしてください。 |
| Continuous モードで文の途中で切れてしまう | **Silence before stop (ms)** を大きくしてください（例: `1500` ms 以上）。 |
| 日本語が入力されない・文字が抜ける | **Settings → Output & typing → Insert text with** を **`clipboard`** に変更してください（既定の `pynput` は 1 文字ずつキー送信するため、日本語や高負荷アプリでは欠落しやすいです）。 |
| ホットキーを押しても反応しない | 他のアプリとショートカットが競合している可能性があります。別のキー組み合わせ、またはマウスボタン（`mouse_forward`、`mouse_back` 等）に変更してください。 |
| Claude Code に `whisperwriter` ツールが表示されない | MCP 登録後に Claude Code を新しいセッションで起動し直し、`claude mcp list` で登録状況を確認してください。 |
| アプリを再起動しても何も起きないように見える | 多重起動防止の仕様で、すでに起動中のインスタンスを前面に表示します。システムトレイのアイコンを確認してください。クラッシュしている場合は `%APPDATA%\WhisperWriter\crash.log` を確認してください。 |

日本語版フォーク固有の問題は [Issue Tracker](https://github.com/HigeMaguro/WhisperWriter-AMD/issues/new) へ、上流の AMD エンジン／UI に関する問題は [storm-ace/WhisperWriter-AMD](https://github.com/storm-ace/WhisperWriter-AMD/issues) も参照してください。

## 開発者向け情報

### ディレクトリ・ファイル構成

```text
run.py                    エントリーポイント（.env 読み込み、src/main.py を起動）
src/main.py               アプリ全体の配線: ライフサイクル、単一インスタンス制御、トレイ、セッション、設定反映
src/engine.py             whisper.cpp / faster-whisper（＋ローカル LLM）のバックグラウンド起動・GPU 検出
src/whispercpp_server.py  whisper-server.exe サブプロセス管理、ポート競合回避、Vulkan GPU ログ解析
src/llamacpp_server.py    llama-server.exe サブプロセス管理（ローカル LLM 補正・要約用）
src/model_setup.py        ggml モデル自動ダウンロード、ソース実行時の faster-whisper 自動導入
src/recording.py          録音フロー制御（ホットキー / ボタン / ピル）、入力実行、Claude Code 判定連携
src/result_thread.py      マイク録音、SpeechSegmenter（ノイズフロア＋WebRTC VAD）、文字起こしワーカー
src/transcription.py      各エンジン推論、後処理（ハルシネーション除去・単語置換・LLM 補正・要約）
src/sessions.py           SQLite WAL + FTS5 セッションストア（Qt 非依存、MCP サーバーと共有）
src/mcp_server.py         Claude Code 向け stdio MCP サーバー（Python 標準ライブラリのみ）
src/claude_integration.py Claude Code への MCP 登録・検出ヘルパー（~/.claude.json 参照）
src/active_window.py      Windows アクティブウィンドウ検出、Claude Code 判定、フォーカス切替、バッククォート整形
src/input_simulation.py   文字入力シミュレーション（clipboard / pynput / ydotool / dotool）
src/key_listener.py       グローバルホットキー・マウスボタン監視（pynput / evdev）
src/audio_devices.py      Windows マイク検出・MME リサンプリング対応・フルネーム復元
src/utils.py              設定スキーマ読み込み・マージ・保存（ConfigManager、ポータブル／ソース両対応）
src/config_schema.yaml    全設定項目のスキーマ・既定値・説明（設定 UI の自動生成元）
src/ui/                   PySide6 UI（theme, i18n, locales/ja.json, main_window, context_panel, settings_page, overlay, palette 等）
packaging/                PyInstaller によるポータブル配布物ビルドスクリプト（build_release.ps1, .spec）
```

設定画面の項目は `src/config_schema.yaml` と `src/ui/settings_page.py` から生成されるため、スキーマに項目を追加すると UI へ組み込めます。

### ポータブル版のビルド

`.venv` 内に `pip install pyinstaller` を導入し、Vulkan 対応ビルド済みの `whisper-server.exe` を指定して以下を実行します。

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_release.ps1 -WhisperServer C:\tools\whisper.cpp\build\bin\whisper-server.exe
```

完了すると `dist\WhisperWriter-AMD-<version>-win64.zip`（現在のスクリプト既定バージョン: `2.0.2-amd`）が生成されます。MinGW ビルドの場合、ランタイム DLL（`libgcc_s_seh-1.dll`, `libstdc++-6.dll` 等）は `g++.exe` のフォルダーまたは `-MinGWBin` 引数から自動同梱されます。

### MCP サーバーの手動動作確認

`python src/mcp_server.py` を実行し、標準入力から改行区切りの JSON-RPC 2.0 メッセージ（`initialize`, `tools/list`, `tools/call`）を送ることで単体テストできます。

## クレジットとライセンス

- [savbell/whisper-writer](https://github.com/savbell/whisper-writer): 本プロジェクトのフォーク元であるオリジナル WhisperWriter およびすべての[コントリビューター](https://github.com/savbell/whisper-writer/graphs/contributors)。
- [ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp) および [llama.cpp](https://github.com/ggml-org/llama.cpp): Vulkan 対応ローカル推論エンジン。
- [OpenAI Whisper](https://github.com/openai/whisper) および [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper)。

ライセンスは **GNU General Public License v3.0** です（詳細は [LICENSE](LICENSE) を参照）。本リポジトリは `savbell/whisper-writer` および `storm-ace/WhisperWriter-AMD` の改変版です。`storm-ace/WhisperWriter-AMD` にて whisper.cpp / Vulkan エンジン対応（2026 年 6 月）および PySide6 UI・セッション履歴・Claude Code 連携・ノイズ耐性 VAD（2026 年 10 月）が追加され、`2.0.2-amd-ja`（2026 年 12 月 24 日）にて UI 日本語化（日英即時切替）・日本語ドキュメント・Windows 右 Alt／クリップボード貼り付け改善・スタートアップ登録バッチ・GPL v3 準拠ポータブル配布対応を追加しています（詳細は [CHANGELOG.md](CHANGELOG.md) および [packaging/NOTICE_MODIFICATIONS.txt](packaging/NOTICE_MODIFICATIONS.txt) を参照）。オリジナル部分の著作権は各著作者に帰属します。
