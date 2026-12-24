# インストールガイド — WhisperWriter-AMD（Windows）

[English](INSTALL.md) | **日本語** | [README（日本語）](README.ja.md) | [ポータブル版 Releases](https://github.com/HigeMaguro/WhisperWriter-AMD/releases/latest)

Windows 環境でのステップバイステップのインストール手順と、構築時に実際に遭遇したトラブルおよびその解決方法をまとめています。
**AMD GPU エンジン（whisper.cpp + Vulkan）** のビルド・設定手順については、[README.ja.md のステップ 3](README.ja.md#step-3-build-whispercpp) を参照してください。

> **ヒント（ビルド不要で使いたい場合）:** Python 環境の構築や whisper.cpp のビルドを行わずにすぐ使いたい場合は、[README.ja.md のポータブル版クイックインストール](README.ja.md#portable-install) を利用できます。

## 動作要件

- **Windows 10 / 11**
- **Python 3.11**（3.12 以降は非対応。詳細は後述）。公式インストーラー＋`venv` または conda のいずれでも動作します（付属の `start.bat` は Python 3.11 / 3.10 を自動検出します）。
- **Git**
- GPU（任意）:
  - **NVIDIA GPU:** 下記「ステップ 4a」を参照。
  - **AMD GPU / iGPU:** `faster-whisper`（CTranslate2）は AMD GPU に対応していないため、代わりに **whisper.cpp + Vulkan エンジン**を使用します（[README.ja.md](README.ja.md#step-3-build-whispercpp) 参照）。
  - **GPU なし（CPU のみ）:** 下記「ステップ 4b」を参照。

## インストール手順

### 1. リポジトリをクローンする

```bash
git clone https://github.com/HigeMaguro/WhisperWriter-AMD
cd WhisperWriter-AMD
```

> 日本語 UI・Windows 改善版（本フォーク）を取得します。オリジナル AMD 版は [storm-ace/WhisperWriter-AMD](https://github.com/storm-ace/WhisperWriter-AMD) です。

### 2. Python 3.11 環境を作成する

```bash
# 公式 Python 3.11 + venv の場合:
py -3.11 -m venv .venv
.venv\Scripts\activate

# conda を使う場合:
# conda create -n whisper-writer python=3.11 -y && conda activate whisper-writer
```

> `requirements.txt` に固定されている `numba==0.57.0` / `llvmlite==0.40.0` は Python 3.12 以降ではビルド・インストールできません。Python **3.11** が上限です。

### 3. 依存パッケージをインストールする

```bash
pip install -r requirements.txt
pip install "setuptools<81"
```

2 行目が必要な理由（後述の「問題 3」を参照）: `ctranslate2` が `pkg_resources` をインポートしますが、`setuptools` 81 以降では `pkg_resources` が削除されているためです。

> **自動セットアップ:** 上記ステップ 2〜3 の代わりに、`start.bat` を実行すると初回起動時に `.venv` の作成と `pip install -r requirements.txt "setuptools<81"` を自動実行することもできます。

### 4a. NVIDIA GPU 構成（RTX 50 シリーズ / Blackwell など新しい GPU を含む）

`requirements.txt` で固定されている `ctranslate2==4.2.1` は新しい GPU に対して古く、cuDNN 8 も含まれていません。CUDA 12.x + cuDNN 9 対応ビルドへアップグレードします。

```bash
pip install -U ctranslate2 faster-whisper nvidia-cudnn-cu12 nvidia-cublas-cu12
```

その後、`src/config.yaml` に以下を設定します。

```yaml
model_options:
  engine: faster-whisper
  local:
    device: cuda
    compute_type: float16
```

> **ソースコード上の補足:**
> - 本フォークの設定画面 UI（`src/config_schema.yaml`）では `local.device` の選択肢が `cpu` のみに絞られているため、NVIDIA で `cuda` を使う場合は `src/config.yaml` を直接編集してください。
> - `src/transcription.py` の実装上、`compute_type: int8` を指定すると自動的に `device: cpu` へ強制フォールバックされるため、CUDA 利用時は **`compute_type: float16`** を指定してください。

### 4b. CPU 構成（GPU なし）

ステップ 4a はスキップします。`src/config.yaml`（または設定画面の **Settings → Engine & GPU**）で以下を設定します。

```yaml
model_options:
  engine: faster-whisper
  local:
    model: medium        # large-v3 は CPU では重いため medium 等を推奨
    device: cpu
    compute_type: int8
```

### 4c. AMD GPU 構成（Windows）

`faster-whisper` / `ctranslate2` は CUDA 専用のため AMD GPU では動作しません。本フォークで追加された **whisper.cpp Vulkan エンジン**を使用してください。ビルドと設定手順は [README.ja.md のステップ 3](README.ja.md#step-3-build-whispercpp) を参照してください。

### 5. 初回起動

```bash
python run.py
```

初回起動時は `src/config.yaml` が未作成のため、メインウィンドウが **Settings → Engine & GPU** 画面で開きます。設定後にウィンドウを閉じても、アプリはシステムトレイに常駐して動作し続けます。

- **`faster-whisper` エンジン使用時:** 初回実行時にモデル（`large-v3` の場合は約 3 GB）が `~/.cache/huggingface` へ自動ダウンロードされます。また `faster-whisper` 未導入時は `src/model_setup.py` が自動で `pip install` を試行します。
- **`whisper.cpp` エンジン使用時:** `model_path` が未設定かつ `auto_start: true` の場合、初回起動時に `ggml-large-v3-turbo.bin`（約 1.6 GB）が `models/`（または `%APPDATA%\WhisperWriter\models`）へ自動ダウンロードされます。
- **日本語で使う場合の推奨設定:** **Settings → Engine & GPU → Language** に `ja`、**Settings → Output & typing → Insert text with** に `clipboard` を設定すると、日本語の認識精度と入力の安定性が向上します。

### 6. ランチャーと自動起動（任意）

- `start.bat` — コンソールウィンドウ付きで起動（ダブルクリック可。初回起動時は `.venv` 作成と依存導入も自動実行）。
- `start_hidden.vbs` — コンソールウィンドウなしでバックグラウンド起動（`.venv\Scripts\pythonw.exe` を使用）。どちらも自身のフォルダーを自動取得するため、パスの書き換えは不要です。エラー発生時の詳細は `%APPDATA%\WhisperWriter\crash.log` に出力されます。
- **デスクトップ＆スタートメニューのショートカット作成:** 以下のコマンドを実行すると、アプリ専用アイコン付きで非表示起動するショートカットを作成します。

  ```powershell
  powershell -ExecutionPolicy Bypass -File create_shortcut.ps1
  ```

- **Windows ログイン時の自動起動:**
  - **最も簡単な方法（ダブルクリック）:** リポジトリ直下の [register_startup.bat](register_startup.bat) をダブルクリックするだけで登録できます（解除は [unregister_startup.bat](unregister_startup.bat)）。
  - **コマンドで実行する場合:** `-Autostart` オプション付きでスクリプトを実行します（スタートアップフォルダーに `--autostart` 引数付きショートカットが作成され、設定の **ログイン時はトレイに最小化起動（Start in tray at login）** がオンならトレイ最小化状態で起動します）。

    ```powershell
    powershell -ExecutionPolicy Bypass -File create_shortcut.ps1 -Autostart
    ```

  - **手動設定:** `Win + R` で `shell:startup` を開き、`start_hidden.vbs` のショートカットを配置する方法も使えます（※ `start_hidden.vbs` 本体ではなくショートカットを配置してください）。

## GUI なしでエンジン単体の動作確認を行う

```bash
# faster-whisper エンジンの確認（tiny モデルを読み込み、1 秒の無音を推論してクラッシュしなければ OK）:
python -c "import numpy as np; from faster_whisper import WhisperModel; m=WhisperModel('tiny',device='cpu',compute_type='int8'); list(m.transcribe(np.zeros(16000,dtype=np.float32),language='en')[0]); print('OK')"
```

**whisper.cpp Vulkan エンジン** の確認は、`whisper-cli.exe` または `whisper-server.exe` を手動実行し、ログに CPU フォールバックではなく使用中の GPU（`ggml_vulkan: 0 = ...` および `using Vulkan0 backend`）が出力されることを確認してください。

```bash
whisper-cli.exe -m ggml-large-v3-turbo.bin -f samples/jfk.wav
```

（`whisper-server` のみビルドした場合は `whisper-server.exe -m ggml-large-v3-turbo.bin` を実行して同じログ出力を確認し、`Ctrl+C` で停止します。）

## 実際に遭遇した問題と解決策

| # | 症状 | 原因 | 解決策 |
| --- | --- | --- | --- |
| 1 | `pip install` が失敗し wheel が見つからない | システムの Python が新しすぎる（3.12 / 3.13 / 3.14） | 専用の **Python 3.11** 環境（`.venv` または conda）を作成 |
| 2 | `Failed to build av` が発生する | `av==11.0.0` に Windows / Python 3.11 用 wheel がなく、FFmpeg を要するソースビルドになる | 依存指定を **`av>=11,<13`** に緩和（`requirements.txt` に反映済み） |
| 3 | `import ctranslate2` 時に `ModuleNotFoundError: pkg_resources` | `setuptools` 81 以上で `pkg_resources` が削除された | **`pip install "setuptools<81"`** を実行 |
| 4 | `Could not locate cudnn_ops_infer64_8.dll` で強制終了（NVIDIA） | `ctranslate2 4.2.1` が新しい GPU に対して古く、cuDNN 8 も見つからない | **ctranslate2 4.8+ / faster-whisper 1.2+ / cuDNN 9 / cuBLAS cu12** へアップグレード（ステップ 4a） |

共通する背景として、フォーク元リポジトリの依存バージョンが 2024 年初頭で固定されているため、現在の環境（新しい Python・setuptools・GPU）では各レイヤーに小さな調整が必要ですが、いずれも 1 行のコマンドで解消できます。
