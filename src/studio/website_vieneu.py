"""Opt-in Website narration using the local, reviewed VieNeu preset."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

VOICE = 'vieneu-ngoc-huyen'
REVISION = '61b85e3d937fbbacb387714180e8182823512523'
MODEL_URL = f'https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/{REVISION}/README.md'
WRAPPER = Path(__file__).resolve().parents[2] / 'scripts' / 'vieneu-speech.py'


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _path(name: str, directory: bool = False) -> Path:
    key = 'STUDIO_WEBSITE_VIENEU_' + name
    path = Path(os.environ.get(key, ''))
    if not path.is_absolute() or not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f'VieNeu: cần cấu hình đường dẫn cục bộ hợp lệ cho {key}')
    return path


def _verify(audio: Path, timing: Path, text: str, duration: float, fingerprint: str) -> list[dict]:
    data = json.loads(timing.read_text(encoding='utf-8'))
    if data['sha256'] != digest(audio) or data.get('manifest_sha256') != fingerprint:
        raise ValueError('VieNeu: audio checksum không khớp')
    words: list[dict] = data['words']
    if [word['text'] for word in words] != text.split():
        raise ValueError('VieNeu: transcript không khớp lời đọc')
    previous = -1.0
    if not data['source'].startswith('faster-whisper-') or not math.isfinite(duration):
        raise ValueError('VieNeu: thiếu timing đã xác minh')
    for word in words:
        start, length = float(word['start']), float(word['duration'])
        if not (math.isfinite(start) and math.isfinite(length) and 0 <= start <= duration
                and 0 < length <= duration + .02 - start and start >= previous):
            raise ValueError('VieNeu: timing không hợp lệ')
        previous = start
    return words


def profile() -> tuple[Path, Path, Path, str]:
    python = _path('PYTHON')
    manifest = _path('ARTIFACTS')
    asr_cache = _path('ASR_CACHE', directory=True)
    manifest_bytes = manifest.read_bytes()
    fingerprint = hashlib.sha256(manifest_bytes).hexdigest()
    if fingerprint != os.environ.get('STUDIO_WEBSITE_VIENEU_MANIFEST_SHA256'):
        raise ValueError('VieNeu: checksum manifest không khớp STUDIO_WEBSITE_VIENEU_MANIFEST_SHA256')
    info = json.loads(manifest_bytes)
    if info.get('model_revision') != REVISION:
        raise ValueError('VieNeu: manifest phải dùng đúng phiên bản model đã duyệt')
    files = info.get('files')
    if (not isinstance(files, list) or not files
            or any(not Path(record['path']).is_absolute() or not Path(record['path']).is_file()
                   or not re.fullmatch('[0-9a-f]{64}', record['sha256']) for record in files)):
        raise ValueError('VieNeu: manifest thiếu danh sách tài sản model/codec/preset đã ghim')
    if any(not Path(info[name]).is_absolute() or not Path(info[name]).is_dir() for name in ('hf_home', 'backbone')):
        raise ValueError('VieNeu: manifest thiếu thư mục model cục bộ')
    return python, manifest, asr_cache, fingerprint


def local_speech(text: str, root: Path, probe_duration: Callable[[Path], float]) -> tuple[Path, float, list[dict]]:
    python, manifest, asr_cache, fingerprint = profile()
    key = hashlib.sha256(f'{VOICE}\n{fingerprint}\n{digest(WRAPPER)}\n{text}'.encode()).hexdigest()
    audio, sidecar = root / (key + '.wav'), root / (key + '.timing.json')
    if not (audio.is_file() and sidecar.is_file()):
        with TemporaryDirectory(prefix='vieneu-', dir=root) as td:
            stage = Path(td) / 'narration.wav'
            env = {key: value for key, value in os.environ.items() if key.upper() in {
                'PATH', 'SYSTEMROOT', 'WINDIR', 'TMP', 'TEMP', 'TMPDIR', 'USERPROFILE', 'HOME',
            }}
            env.update(HF_HUB_OFFLINE='1', HF_HUB_DISABLE_XET='1')
            try:
                result = subprocess.run(
                    [str(python), '-I', '-X', 'utf8', str(WRAPPER), '--artifacts', str(manifest), '--manifest-sha256', fingerprint,
                     '--asr-cache', str(asr_cache), '--out', str(stage), '--voice', 'Ngọc Huyền'],
                    input=text, encoding='utf-8', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    env=env, timeout=300, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ValueError('VieNeu: không thể chạy bộ đọc cục bộ hoặc đã hết thời gian') from exc
            staged_timing = stage.with_suffix('.timing.json')
            if result.returncode or not (stage.is_file() and staged_timing.is_file()):
                raise ValueError('VieNeu: chưa tạo được audio có mốc đã xác minh; kiểm tra model và ASR cục bộ')
            _verify(stage, staged_timing, text, probe_duration(stage), fingerprint)
            stage.replace(audio)
            staged_timing.replace(sidecar)
    duration = probe_duration(audio)
    return audio, duration, _verify(audio, sidecar, text, duration, fingerprint)


def receipt(voices: list[tuple[Path, float, list[dict]]]) -> dict:
    return {
        'provider': 'vieneu-local', 'model': 'VieNeu-TTS-v3-Turbo', 'model_revision': REVISION,
        'preset': 'Ngọc Huyền', 'source': MODEL_URL, 'license': 'Apache-2.0',
        'attribution': 'VieNeu-TTS v3 Turbo · Ngọc Huyền · Phạm Nguyễn Ngọc Bảo (pnnbao97)',
        'clips': [
            {key: record[key] for key in ('sha256', 'source', 'manifest_sha256')}
            for record in (json.loads(audio.with_suffix('.timing.json').read_text(encoding='utf-8'))
                           for audio, _, _ in voices)
        ],
    }
