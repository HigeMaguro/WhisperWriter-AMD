"""
Manage a local whisper.cpp `whisper-server` subprocess (GPU via Vulkan).

By default WhisperWriter runs faster-whisper in-process. On machines without an NVIDIA
GPU (e.g. AMD iGPUs), faster-whisper/ctranslate2 cannot use the GPU. This module instead
launches a local whisper.cpp server with the Vulkan backend and keeps the model resident,
so each dictation only costs inference time (not model loading).

The server runs as a separate process so a crash in the GPU engine does not affect the
app's hotkey/clipboard logic. Transcription itself goes over HTTP
(`transcribe_whispercpp` in transcription.py).
"""

import os
import re
import socket
import subprocess
import time

import glob

import requests

from model_setup import models_dirs
from sessions import app_data_dir
from utils import APP_ROOT, ConfigManager

_VULKAN_DEVICE = re.compile(r'ggml_vulkan: 0 = (.+?)(?: \(|\s*\|)')
_BACKEND = re.compile(r'using (\w+?)\d* backend')


# The release build ships whisper-server here; ggml models dropped into models/ (or
# downloaded there on first start) are found.
BUNDLED_SERVER = os.path.join(APP_ROOT, 'whisper.cpp', 'whisper-server.exe')
_MODEL_PREFERENCE = ('large-v3-turbo', 'large-v3', 'medium', 'small', 'base')


def bundled_model():
    """Best ggml model found in the models folders, or None."""
    found = [p for d in models_dirs() for p in glob.glob(os.path.join(d, 'ggml-*.bin'))]
    for name in _MODEL_PREFERENCE:
        for path in found:
            if os.path.basename(path) == f'ggml-{name}.bin':
                return path
    return found[0] if found else None


# Address of the whisper-server the engine actually uses. It differs from the configured
# port when that port was taken by another program and a free one was picked instead.
_active_url = None


def active_url():
    """Base URL of the running whisper-server, or None when the engine did not set one."""
    return _active_url


def _free_port(host):
    """A port on `host` that nothing is bound to right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return sock.getsockname()[1]


class WhisperCppServer:
    """Start, monitor and stop a whisper.cpp `whisper-server` process."""

    def __init__(self):
        self.process = None
        self._log_file = None
        self._stopped = False
        self._active_mode = None     # 'gpu' | 'gpu_no_fa' | 'cpu'
        self.fallback_reason = None  # None | 'no_flash_attn' | 'cpu_fallback'
        self.last_error = ''
        # The server's stderr is kept so the GPU it picked can be shown in the app.
        self.log_path = os.path.join(app_data_dir(), 'whisper-server.log')
        options = ConfigManager.get_config_section('model_options').get('whispercpp', {})
        self.compute_device = (options.get('compute_device') or 'auto').strip().lower()
        if self.compute_device not in ('auto', 'gpu', 'cpu'):
            self.compute_device = 'auto'
        self.binary_path = options.get('binary_path') or (
            BUNDLED_SERVER if os.path.isfile(BUNDLED_SERVER) else None)
        self.model_path = options.get('model_path') or bundled_model()
        self.host = options.get('host') or '127.0.0.1'
        self.port = int(options.get('port') or 8080)
        self.n_threads = options.get('n_threads')
        # Directory with the MinGW runtime DLLs (libstdc++, libgomp, ...). Added to PATH
        # so a self-built whisper-server can find its dependencies.
        self.lib_path = options.get('lib_path')

    def _server_url(self):
        return f'http://{self.host}:{self.port}'

    def _is_port_open(self):
        """True once the server is listening on the port (i.e. the model is loaded)."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            return sock.connect_ex((self.host, self.port)) == 0

    def _is_whisper_server(self):
        """
        True if what listens on the port is a whisper-server. Another program on the same
        port (e.g. a WSL/Docker service forwarded to 8080) answers /inference with errors.
        """
        try:
            resp = requests.get(self._server_url() + '/health', timeout=2)
        except requests.RequestException:
            return False
        return 'whisper.cpp' in resp.headers.get('Server', '').lower()

    def _set_active(self):
        global _active_url
        _active_url = self._server_url()

    def is_running(self):
        return self.process is not None and self.process.poll() is None

    def is_available(self):
        """True if a whisper-server is reachable (started by this app or already running)."""
        if self._is_port_open() and self._is_whisper_server():
            self._set_active()
            return True
        return False

    def _launch_attempts(self):
        """Ordered (mode, extra_args) attempts according to `compute_device`."""
        if self.compute_device == 'cpu':
            return [('cpu', ['--no-gpu'])]
        if self.compute_device == 'gpu':
            return [('gpu', [])]
        return [
            ('gpu', []),
            ('gpu_no_fa', ['--no-flash-attn']),
            ('cpu', ['--no-gpu']),
        ]

    def _format_exit_error(self, returncode):
        """Return a concise error summary from the exit code and whisper-server.log."""
        code_unsigned = returncode & 0xFFFFFFFF
        if code_unsigned == 0xC000001D:
            hint = 'STATUS_ILLEGAL_INSTRUCTION (0xC000001D: CPU instruction mismatch)'
        elif code_unsigned == 0xC0000135:
            hint = 'STATUS_DLL_NOT_FOUND (0xC0000135: missing runtime DLL)'
        elif code_unsigned == 0xC0000005:
            hint = 'STATUS_ACCESS_VIOLATION (0xC0000005)'
        else:
            hint = f'exit code {returncode}'
        tail = self._read_log_error_line()
        return f'{hint}: {tail}' if tail else hint

    def _read_log_error_line(self):
        """Extract the most informative error line from whisper-server.log, if any."""
        try:
            with open(self.log_path, encoding='utf-8', errors='replace') as f:
                lines = [ln.strip() for ln in f if ln.strip()]
        except OSError:
            return ''
        for ln in reversed(lines):
            low = ln.lower()
            if any(k in low for k in ('error', 'failed', 'abort', 'exception', 'out of memory',
                                      'vk::', 'vulkan', 'cannot', 'invalid')):
                return ln[:220]
        return lines[-1][:220] if lines else ''

    def _start_attempt(self, base_cmd, env, creationflags, extra_args, wait_timeout):
        """Run one launch attempt. Returns (ok, exited_immediately)."""
        cmd = list(base_cmd) + list(extra_args)
        ConfigManager.console_print(f'Starting whisper.cpp server: {" ".join(cmd)}')
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        if self._log_file:
            self._log_file.close()
            self._log_file = None
        self._log_file = open(self.log_path, 'w', encoding='utf-8', errors='replace')
        try:
            process = subprocess.Popen(
                cmd, env=env, stdout=subprocess.DEVNULL, stderr=self._log_file,
                creationflags=creationflags)
        except OSError as e:
            self.last_error = str(e)
            if self._log_file:
                self._log_file.close()
                self._log_file = None
            return False, False
        self.process = process

        # Wait until the port is open (loading the model takes a few seconds).
        deadline = time.time() + wait_timeout
        while time.time() < deadline:
            if self._stopped or self.process is not process:
                return False, False  # stop() was called while the model was loading
            rc = process.poll()
            if rc is not None:
                self.process = None
                if self._log_file:
                    self._log_file.close()
                    self._log_file = None
                self.last_error = self._format_exit_error(rc)
                ConfigManager.console_print(
                    f'whisper.cpp server exited immediately ({self.last_error}).')
                return False, True
            if self._is_port_open():
                ConfigManager.console_print(
                    f'whisper.cpp server ready at {self._server_url()}.')
                self._set_active()
                return True, False
            time.sleep(0.5)

        self.last_error = f'timed out after {wait_timeout}s waiting for server startup'
        ConfigManager.console_print('whisper.cpp server did not start in time; aborting.')
        self._terminate_process()
        return False, False

    def _terminate_process(self):
        process = self.process
        self.process = None
        if process is not None and process.poll() is None:
            ConfigManager.console_print('Stopping whisper.cpp server...')
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        if self._log_file:
            self._log_file.close()
            self._log_file = None

    def start(self, wait_timeout=120):
        """
        Start the whisper-server and wait until it is listening (= model loaded).

        In `auto` mode, if Vulkan GPU startup exits immediately (e.g. older iGPU / driver
        incompatibility or VRAM exhaustion), automatically retries with `--no-flash-attn`
        and then `--no-gpu` (CPU mode).

        :return: True if the server is running, otherwise False.
        """
        self._stopped = False
        self._active_mode = None
        self.fallback_reason = None
        self.last_error = ''

        if self._is_port_open():
            if self._is_whisper_server():
                # A whisper-server is already running here (e.g. started manually). Reuse it.
                ConfigManager.console_print(
                    f'whisper.cpp server already reachable at {self._server_url()}; reusing it.')
                self._set_active()
                return True
            taken = self.port
            self.port = _free_port(self.host)
            ConfigManager.console_print(
                f'Port {taken} is used by another program; starting whisper.cpp on port {self.port}.')

        if not self.binary_path or not os.path.isfile(self.binary_path):
            self.last_error = f'invalid binary_path ({self.binary_path})'
            ConfigManager.console_print(f'whisper.cpp server not started: {self.last_error}.')
            return False
        if not self.model_path or not os.path.isfile(self.model_path):
            self.last_error = f'invalid model_path ({self.model_path})'
            ConfigManager.console_print(f'whisper.cpp server not started: {self.last_error}.')
            return False

        base_cmd = [
            self.binary_path,
            '-m', self.model_path,
            '--host', self.host,
            '--port', str(self.port),
        ]
        if self.n_threads:
            base_cmd += ['-t', str(self.n_threads)]

        # Extend PATH so the exe finds its DLLs: its own build dir (ggml*.dll) and the
        # MinGW runtime dir. vulkan-1.dll lives in System32 and is always found.
        env = os.environ.copy()
        extra_paths = [os.path.dirname(self.binary_path)]
        if self.lib_path:
            extra_paths.append(self.lib_path)
        env['PATH'] = os.pathsep.join(extra_paths + [env.get('PATH', '')])

        creationflags = 0
        if os.name == 'nt':
            # Avoid a console window flashing up during the hidden (pythonw) autostart.
            creationflags = subprocess.CREATE_NO_WINDOW

        attempts = self._launch_attempts()
        for idx, (mode, extra_args) in enumerate(attempts):
            if self._stopped:
                return False
            if idx > 0:
                ConfigManager.console_print(
                    f'Retrying whisper.cpp server in fallback mode: {mode} ({extra_args}).')
            ok, exited_immediately = self._start_attempt(
                base_cmd, env, creationflags, extra_args, wait_timeout)
            if ok:
                self._active_mode = mode
                if self.compute_device == 'auto':
                    if mode == 'gpu_no_fa':
                        self.fallback_reason = 'no_flash_attn'
                    elif mode == 'cpu':
                        self.fallback_reason = 'cpu_fallback'
                self.last_error = ''
                return True
            if not exited_immediately or self._stopped:
                return False

        return False

    def device_info(self):
        """
        (backend, device) the server reported at start-up, e.g. ('Vulkan', 'AMD Radeon(TM)
        8060S Graphics') or ('CPU', None). (None, None) when unknown, e.g. for a server that
        was already running when the app started.
        """
        if self._active_mode == 'cpu':
            return 'CPU', None
        try:
            with open(self.log_path, encoding='utf-8', errors='replace') as f:
                log = f.read()
        except OSError:
            return None, None
        backend_m = _BACKEND.search(log)
        backend = backend_m.group(1) if backend_m else None
        if backend and backend.upper() == 'CPU':
            return 'CPU', None
        device = _VULKAN_DEVICE.search(log)
        return backend, (device.group(1).strip() if device else None)

    def stop(self):
        """Stop the server process (if it was started by this app)."""
        self._stopped = True
        global _active_url
        if _active_url == self._server_url():
            _active_url = None
        self._terminate_process()
