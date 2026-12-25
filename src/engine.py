"""
Starts and stops the transcription engine (and the optional LLM correction server) off
the UI thread, and reports what it is running on.
"""

import re
import threading
from dataclasses import dataclass, field
from enum import Enum

from PySide6.QtCore import QObject, Signal

import model_setup
from llamacpp_server import LlamaCppServer
from transcription import EngineKind, create_local_model, model_label, resolve_engine
from ui.i18n import t
from utils import ConfigManager
from whispercpp_server import WhisperCppServer, bundled_model


class EngineState(str, Enum):
    STARTING = 'starting'
    READY = 'ready'
    ERROR = 'error'


@dataclass
class EngineStatus:
    state: EngineState
    title: str                    # one line for the status pill
    detail: str = ''              # server address, GPU, LLM state or the error
    kind: EngineKind = None
    backend: str = ''             # 'Vulkan', 'CUDA', 'CPU' or '' when unknown
    device: str = ''              # GPU name as reported by the driver
    model: str = ''

    @property
    def device_short(self):
        """'AMD Radeon(TM) 8060S Graphics' -> 'AMD Radeon 8060S'."""
        name = re.sub(r'\((TM|R)\)', '', self.device or '', flags=re.IGNORECASE)
        return re.sub(r'\s+Graphics$', '', ' '.join(name.split()))

    @property
    def compute_label(self):
        """Short label for where transcription runs, e.g. 'AMD Radeon 8060S · Vulkan'."""
        parts = [p for p in (self.device_short, self.backend) if p]
        return ' · '.join(parts) or (self.kind.label if self.kind else '')


@dataclass
class _Run:
    """One start attempt. A newer start makes older runs stale; stale runs clean up."""
    generation: int
    servers: list = field(default_factory=list)


class EngineManager(QObject):
    statusChanged = Signal(object)   # EngineStatus

    def __init__(self):
        super().__init__()
        self.local_model = None
        self._status_builder = lambda: EngineStatus(EngineState.STARTING, t('Starting engine…'))
        self.status = self._status_builder()
        self._run = None
        self._generation = 0
        self._lock = threading.Lock()

    def refresh_status(self):
        """Re-render the current EngineStatus (e.g. after switching UI language)."""
        if self._status_builder:
            self.status = self._status_builder()
            self.statusChanged.emit(self.status)

    @property
    def ready(self):
        return self.status.state is EngineState.READY

    @property
    def kind(self):
        return self.status.kind

    def start(self):
        """(Re)start the engine in the background; the previous one is stopped first."""
        with self._lock:
            old = self._run
            self._generation += 1
            run = _Run(self._generation)
            self._run = run
            self.local_model = None
        self._emit(run, lambda: EngineStatus(EngineState.STARTING, t('Starting engine…')))
        threading.Thread(target=self._start_blocking, args=(old, run), daemon=True).start()

    def stop(self):
        with self._lock:
            run, self._run = self._run, None
            self.local_model = None
        if run:
            self._stop_servers(run)

    # ------------------------------------------------------------------ internals
    @staticmethod
    def _stop_servers(run):
        for server in run.servers:
            server.stop()
        run.servers.clear()

    def _is_current(self, run):
        with self._lock:
            return self._run is run

    def _emit(self, run, status_or_builder):
        if self._is_current(run):
            if callable(status_or_builder):
                self._status_builder = status_or_builder
                self.status = status_or_builder()
            else:
                self._status_builder = None
                self.status = status_or_builder
            self.statusChanged.emit(self.status)

    def _start_blocking(self, old, run):
        if old:
            self._stop_servers(old)
        kind = resolve_engine()
        if kind is EngineKind.FASTER_WHISPER and not model_setup.faster_whisper_available()                 and not model_setup.can_install_packages():
            # The portable release does not ship faster-whisper; it ships whisper.cpp
            # (Vulkan, with CPU fallback) instead. Switch so the app works out of the box.
            ConfigManager.console_print('faster-whisper is not part of this build; using whisper.cpp.')
            ConfigManager.set_config_value(EngineKind.WHISPERCPP.value, 'model_options', 'engine')
            ConfigManager.save_config()
            kind = EngineKind.WHISPERCPP
        try:
            builder = (self._start_whispercpp(run) if kind is EngineKind.WHISPERCPP
                       else self._start_faster_whisper(run))
            status = builder()
            if status.state is EngineState.READY:
                llm_note_key = self._start_llm(run)
                if llm_note_key:
                    base_builder = builder
                    def builder(b=base_builder, key=llm_note_key):
                        st = b()
                        note = t(key)
                        st.detail = f'{st.detail} · {note}' if st.detail else note
                        return st
        except Exception as e:
            err = str(e)
            builder = lambda e=err, k=kind: EngineStatus(EngineState.ERROR, t('Engine failed to start'), e, k)
        if self._is_current(run):
            self._emit(run, builder)
        else:
            self._stop_servers(run)   # superseded while loading

    def _start_whispercpp(self, run):
        opts = ConfigManager.get_config_section('model_options').get('whispercpp', {})
        if not opts.get('model_path') and not bundled_model() and opts.get('auto_start', True):
            self._download_ggml_model(run)
        model = model_label(opts.get('model_path') or bundled_model())
        compute_device = (opts.get('compute_device') or 'auto').strip().lower()
        target_label = 'CPU' if compute_device == 'cpu' else 'GPU'
        self._emit(run, lambda m=model, d=target_label: EngineStatus(
            EngineState.STARTING, t('Loading {model} on the {device}…', model=m or t('model'), device=d),
            kind=EngineKind.WHISPERCPP, model=m))
        server = WhisperCppServer()
        run.servers.append(server)
        ok = server.start() if opts.get('auto_start', True) else server.is_available()
        if not ok:
            err_detail = server.last_error
            log_path = server.log_path
            def build_err(m=model, err=err_detail, lp=log_path):
                if err:
                    detail = t('{error} (see {log_path})', error=err, log_path=lp)
                else:
                    detail = t('Check the server binary and ggml model path in Settings → Engine & GPU.')
                return EngineStatus(
                    EngineState.ERROR, t('whisper.cpp server not running'), detail,
                    EngineKind.WHISPERCPP, model=m)
            return build_err
        backend, device = server.device_info()
        host, port = server.host, server.port
        fallback_reason = server.fallback_reason
        mode = server.compute_device

        def build():
            detail = t('whisper-server at {host}:{port}', host=host, port=port)
            if device:
                detail += f' · {device}'
            if fallback_reason == 'cpu_fallback':
                detail += ' · ' + t('Vulkan GPU failed; fell back to CPU')
            elif fallback_reason == 'no_flash_attn':
                detail += ' · ' + t('Vulkan flash-attn disabled for compatibility')
            elif backend == 'CPU' and mode == 'cpu':
                detail += ' · ' + t('CPU mode')
            elif backend == 'CPU':
                detail += ' · ' + t('no GPU found: whisper.cpp runs on the CPU (build with -DGGML_VULKAN=ON)')
            title = ' · '.join(p for p in (t('Ready'), 'whisper.cpp', backend, model) if p)
            return EngineStatus(EngineState.READY, title, detail,
                                EngineKind.WHISPERCPP, backend or '', device or '', model)
        return build

    def _download_ggml_model(self, run):
        name = model_setup.GGML_DEFAULT_MODEL
        shown = [-1]

        def progress(done, total):
            pct = int(done * 100 / total) if total else -1
            if pct != shown[0]:
                shown[0] = pct
                mb = f'{done / 2**20:,.0f} / {total / 2**20:,.0f} MB' if total else f'{done / 2**20:,.0f} MB'
                self._emit(run, lambda p=pct, m=mb, has_total=bool(total): EngineStatus(
                    EngineState.STARTING,
                    t('Downloading {name} model… {pct}%', name=name, pct=p) if has_total
                    else t('Downloading {name} model…', name=name),
                    t('First start only · {mb}', mb=m),
                    EngineKind.WHISPERCPP, model=name))

        self._emit(run, lambda: EngineStatus(
            EngineState.STARTING, t('Downloading {name} model…', name=name),
            t('First start only'), EngineKind.WHISPERCPP, model=name))
        model_setup.download_ggml_model(name, progress, cancelled=lambda: not self._is_current(run))

    def _start_faster_whisper(self, run):
        opts = ConfigManager.get_config_section('model_options').get('local', {})
        model, device = opts.get('model') or 'base', (opts.get('device') or 'cpu').upper()
        if not model_setup.faster_whisper_available():
            self._emit(run, lambda m=model: EngineStatus(
                EngineState.STARTING, t('Installing faster-whisper…'),
                t('First start only, this takes a minute'),
                EngineKind.FASTER_WHISPER, model=m))
            model_setup.install_faster_whisper()
        self._emit(run, lambda m=model, d=device: EngineStatus(
            EngineState.STARTING, t('Loading {model} on the {device}…', model=m, device=d),
            kind=EngineKind.FASTER_WHISPER, model=m))
        local_model = create_local_model()
        with self._lock:
            if self._run is run:
                self.local_model = local_model
        return lambda m=model, d=device: EngineStatus(
            EngineState.READY, f"{t('Ready')} · faster-whisper · {d} · {m}", '',
            EngineKind.FASTER_WHISPER, d, '', m)

    def _start_llm(self, run):
        llm = ConfigManager.get_config_section('post_processing').get('llm_correction', {})
        if not (llm.get('enabled') and llm.get('auto_start', True)):
            return None
        server = LlamaCppServer()
        run.servers.append(server)
        return 'LLM correction ready' if server.start() else 'LLM server failed (raw text is used)'
