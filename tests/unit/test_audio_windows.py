import numpy as np

from audio_genre_ml.infrastructure.ml.classifier import split_audio_windows


def test_split_audio_windows_short_clip_returns_single_chunk() -> None:
    waveform = np.zeros(80_000, dtype=np.float32)  # 5 сек при 16 kHz
    windows = split_audio_windows(waveform, window_samples=160_000)
    assert len(windows) == 1
    assert windows[0].size == 80_000


def test_split_audio_windows_ignores_tiny_rounding_tail() -> None:
    waveform = np.zeros(160_005, dtype=np.float32)  # ~10.0003 сек
    windows = split_audio_windows(waveform, window_samples=160_000)
    assert len(windows) == 1


def test_split_audio_windows_exact_30_sec_returns_three_chunks() -> None:
    waveform = np.zeros(480_000, dtype=np.float32)  # 30 сек
    windows = split_audio_windows(waveform, window_samples=160_000)
    assert len(windows) == 3
    assert all(chunk.size == 160_000 for chunk in windows)


def test_split_audio_windows_25_sec_aligns_tail_window() -> None:
    waveform = np.arange(400_000, dtype=np.float32)  # 25 сек
    windows = split_audio_windows(waveform, window_samples=160_000)
    assert len(windows) == 3
    assert all(chunk.size == 160_000 for chunk in windows)
    assert windows[-1][0] == 240_000.0
    assert windows[-1][-1] == 399_999.0
