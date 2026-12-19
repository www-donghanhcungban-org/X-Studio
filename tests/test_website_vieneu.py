"""Website voice integration uses approved local assets, never network speech fallback."""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from studio.website import WebsiteRequest
from studio.website_render import speech

VOICE = 'vieneu-ngoc-huyen'
REVISION = '61b85e3d937fbbacb387714180e8182823512523'


def pin_manifest(path, data, monkeypatch):
    path.write_text(json.dumps(data), encoding='utf-8')
    monkeypatch.setenv('STUDIO_WEBSITE_VIENEU_MANIFEST_SHA256', hashlib.sha256(path.read_bytes()).hexdigest())


@pytest.fixture
def local_profile(tmp_path, monkeypatch):
    manifest = tmp_path / 'model.json'
    asset = tmp_path / 'vieneu-fixture.bin'
    asset.write_bytes(b'fixture')
    pin_manifest(manifest, {'model_revision': REVISION, 'backbone': str(tmp_path), 'hf_home': str(tmp_path),
                           'files': [{'path': str(asset), 'sha256': hashlib.sha256(asset.read_bytes()).hexdigest()}]},
                 monkeypatch)
    monkeypatch.setenv('STUDIO_WEBSITE_VIENEU_PYTHON', sys.executable)
    monkeypatch.setenv('STUDIO_WEBSITE_VIENEU_ARTIFACTS', str(manifest))
    monkeypatch.setenv('STUDIO_WEBSITE_VIENEU_ASR_CACHE', str(tmp_path))
    monkeypatch.setattr('studio.website_render.voice_audio', Mock(side_effect=AssertionError('no Edge fallback')))
    return manifest


def fake_wrapper(monkeypatch, alter=None):
    def execute(argv, **kwargs):
        assert argv[argv.index('--voice') + 1] == 'Ngọc Huyền'
        assert kwargs['input'] == 'Xin chào.'
        assert kwargs['env']['HF_HUB_OFFLINE'] == '1'
        assert 'HF_TOKEN' not in kwargs['env']
        out = Path(argv[argv.index('--out') + 1])
        out.write_bytes(b'offline local audio')
        timing = {'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
                  'manifest_sha256': argv[argv.index('--manifest-sha256') + 1],
                  'source': 'faster-whisper-small-transcript-verified-word-boundaries; seed=23; candidates=1',
                  'words': [{'text': 'Xin', 'start': .12, 'duration': .3},
                            {'text': 'chào.', 'start': .48, 'duration': .3}]}
        if alter is not None: alter(timing)
        out.with_suffix('.timing.json').write_text(json.dumps(timing), encoding='utf-8')
        return SimpleNamespace(returncode=0)
    wrapped = Mock(side_effect=execute)
    monkeypatch.setattr('studio.website_vieneu.subprocess.run', wrapped)
    monkeypatch.setattr('studio.website_render.probe', lambda _: {'format': {'duration': 1.25}})
    return wrapped


def test_new_preset_is_opt_in_and_edge_stays_default():
    assert WebsiteRequest(url='https://example.org').voice == 'vi-VN-HoaiMyNeural'
    assert WebsiteRequest(url='https://example.org', voice=VOICE).voice == VOICE


def test_missing_local_runtime_does_not_fall_back_to_edge(tmp_path, monkeypatch):
    for key in ('PYTHON', 'ARTIFACTS', 'ASR_CACHE'): monkeypatch.delenv('STUDIO_WEBSITE_VIENEU_' + key, raising=False)
    edge = Mock(side_effect=AssertionError('no Edge fallback'))
    monkeypatch.setattr('studio.website_render.voice_audio', edge)
    with pytest.raises(ValueError, match='STUDIO_WEBSITE_VIENEU_PYTHON'):
        speech('Xin chào.', VOICE, tmp_path)
    edge.assert_not_called()


def test_verified_speech_reuses_cache_but_binds_manifest_and_bytes(tmp_path, monkeypatch, local_profile):
    wrapper = fake_wrapper(monkeypatch)
    monkeypatch.setenv('HF_TOKEN', 'not-for-worker')
    first = speech('Xin chào.', VOICE, tmp_path)
    assert first[0].suffix == '.wav' and first[1] == 1.25
    assert [word['text'] for word in first[2]] == ['Xin', 'chào.']
    assert speech('Xin chào.', VOICE, tmp_path) == first
    wrapper.assert_called_once()
    first[0].write_bytes(b'changed')
    with pytest.raises(ValueError, match='checksum'):
        speech('Xin chào.', VOICE, tmp_path)
    wrapper.assert_called_once()
    pin_manifest(local_profile, {**json.loads(local_profile.read_bytes()), 'profile': 'new local snapshot'}, monkeypatch)
    assert speech('Xin chào.', VOICE, tmp_path)[0] != first[0]
    assert wrapper.call_count == 2


@pytest.mark.parametrize('field,bad,reason', [
    ('sha256', 'wrong', 'checksum'),
    ('source', 'unverified', 'timing'),
    ('words', [{'text': 'Khác', 'start': 0, 'duration': 1}], 'transcript'),
    ('words', [{'text': 'Xin', 'start': 0, 'duration': 9},
               {'text': 'chào.', 'start': .5, 'duration': .25}], 'timing'),
])
def test_bad_wrapper_artifacts_never_enter_cache(tmp_path, monkeypatch, local_profile, field, bad, reason):
    fake_wrapper(monkeypatch, lambda timing: timing.update({field: bad}))
    with pytest.raises(ValueError, match=reason): speech('Xin chào.', VOICE, tmp_path)
    assert not list(tmp_path.glob('*.wav'))


def test_unapproved_model_never_invokes_wrapper(tmp_path, monkeypatch, local_profile):
    wrapper = fake_wrapper(monkeypatch)
    pin_manifest(local_profile, {**json.loads(local_profile.read_bytes()), 'model_revision': 'other'}, monkeypatch)
    with pytest.raises(ValueError, match='phiên bản'):
        speech('Xin chào.', VOICE, tmp_path)
    wrapper.assert_not_called()


@pytest.mark.parametrize('error', [OSError(), None])
def test_local_process_failure_blocks_export(tmp_path, monkeypatch, local_profile, error):
    wrapper = fake_wrapper(monkeypatch)
    wrapper.side_effect = None
    if error is None: wrapper.return_value = SimpleNamespace(returncode=1)
    else: wrapper.side_effect = error
    with pytest.raises(ValueError, match='VieNeu'): speech('Xin chào.', VOICE, tmp_path)
    assert not list(tmp_path.glob('*.wav'))


def test_console_website_job_keeps_local_voice_receipt(tmp_path, monkeypatch, local_profile):
    from studio.factory import Factory
    from studio.llm import FakeClient
    from studio.media import MediaConfig

    wrapper = fake_wrapper(monkeypatch)
    monkeypatch.setattr('studio.website.C_MOUNT', tmp_path)
    monkeypatch.setattr('studio.factory.make_client', FakeClient)
    monkeypatch.setattr('studio.website_render.probe', lambda _: {'format': {'duration': 5.0}})
    scene = {'page_id': 0, 'title': 'Chào bạn', 'narration': 'Xin chào.', 'instruction': 'Xem màn hình'}
    client = FakeClient(responses=[{'title': 'Video mẫu', 'scenes': [scene] * 3}])
    monkeypatch.setattr('studio.website.cli_client', lambda: client)

    def capture(_url, source, *_args):
        (source / 'page.png').write_bytes(b'fixture from public-page capture seam')
        return [{'id': 0, 'url': 'https://example.org', 'title': 'Home', 'image': 'page.png',
                 'capture_version': 4, 'text': 'Trang mẫu', 'links': []}]
    monkeypatch.setattr('studio.website_capture.capture_site', capture)
    monkeypatch.setattr('studio.website_render.shutil.which', lambda cmd: cmd)
    monkeypatch.setattr('studio.website_render.card', lambda _plan, _scene, _image, out, *_: out.write_bytes(b'card'))

    def ffmpeg(argv, cwd=None, timeout=900):
        out = Path(argv[-1])
        (out if out.is_absolute() else cwd / out).write_bytes(b'encoded')
        return ''
    monkeypatch.setattr('studio.website_render.run', ffmpeg)
    monkeypatch.setattr('studio.website_render.verify_video', lambda *_: {'passed': True})
    factory = Factory(tmp_path / 'studio.sqlite', MediaConfig(output_dir=tmp_path / 'out'), demo=False)
    try:
        factory.running = False
        job = factory.command('website', {'url': 'https://example.org', 'voice': VOICE, 'duration_s': 20})
        factory.cycle()
        factory.websites.run(job)
        assert factory.websites.store.get(job)['status'] == 'completed'
        path = factory.media_path('website-' + job + '-intro-report')
        report = json.loads(path.read_text(encoding='utf-8'))
        assert report['voice_provenance']['model_revision'] == REVISION
        assert report['voice_provenance']['preset'] == 'Ngọc Huyền'
        assert len(report['voice_provenance']['clips']) == 3
        assert all(clip['sha256'] for clip in report['voice_provenance']['clips'])
        wrapper.assert_called_once()
    finally:
        factory.close()


@pytest.mark.parametrize('field,value,message', [
    ('files', [], 'thiếu danh sách'),
    ('hf_home', 'relative/path', 'thiếu thư mục'),
])
def test_incomplete_local_profile_stops_before_work(tmp_path, monkeypatch, local_profile, field, value, message):
    pin_manifest(local_profile, {**json.loads(local_profile.read_bytes()), field: value}, monkeypatch)
    with pytest.raises(ValueError, match=message): speech('Xin chào.', VOICE, tmp_path)


def test_manifest_pin_mismatch_stops_before_capture(tmp_path, monkeypatch, local_profile):
    from studio.website import WebsiteJobs

    monkeypatch.setattr('studio.website.C_MOUNT', tmp_path)
    capture = Mock(side_effect=AssertionError('no capture'))
    plan = Mock(side_effect=AssertionError('no plan attempt'))
    monkeypatch.setattr('studio.website_capture.capture_site', capture)
    monkeypatch.setattr('studio.website.cli_client', plan)
    monkeypatch.setenv('STUDIO_WEBSITE_VIENEU_MANIFEST_SHA256', 'unapproved')
    jobs = WebsiteJobs(tmp_path / 'jobs.sqlite')
    try:
        jobs.enqueue('fixture', {'url': 'https://example.org', 'voice': VOICE})
        jobs.run('fixture')
        assert jobs.store.get('fixture')['status'] == 'failed'
        assert 'checksum manifest' in jobs.store.get('fixture')['error']
        capture.assert_not_called()
        plan.assert_not_called()
    finally:
        jobs.close()
