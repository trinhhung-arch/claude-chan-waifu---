"""Nghe tiếng máy đang phát ra loa (loopback của Windows, không dùng micro) vài giây rồi đoán nhạc hay tiếng nói bằng
YAMNet (model nhận dạng âm thanh của Google, file models/yamnet.tflite, chạy trên máy, không gửi tiếng đi đâu)."""
import os
import sys
import time
import zipfile

import numpy as np

from ..core.config import ROOT

MODEL = ROOT / "models" / "yamnet.tflite"
CHUNK = 15600  # YAMNet nhận từng khúc 0.975 giây ở 16kHz
_model = []  # [(interpreter, vị trí nhãn Music, vị trí nhãn Speech)], nạp lần đầu dùng


def _load():
    if not _model:
        from ai_edge_litert.interpreter import Interpreter
        it = Interpreter(str(MODEL))
        it.allocate_tensors()
        labels = zipfile.ZipFile(MODEL).read("yamnet_label_list.txt").decode().splitlines()  # nhãn nằm sẵn trong file model
        _model.append((it, labels.index("Music"), labels.index("Speech")))
    return _model[0]


def scores(wave):
    """Sóng mono 16kHz float32 -> (điểm nhạc, điểm tiếng nói) trung bình các khúc, 0-1."""
    it, music, speech = _load()
    i, o = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
    out = []
    for k in range(0, len(wave) - CHUNK + 1, CHUNK):
        it.set_tensor(i, wave[k:k + CHUNK])
        it.invoke()
        out.append(it.get_tensor(o).reshape(-1))
    if not out:
        return 0.0, 0.0
    m = np.mean(out, axis=0)
    return float(m[music]), float(m[speech])


def is_music_sound(wave):
    """Nghe ra nhạc: nhạc rõ hơn tiếng nói (vlog có nhạc nền nhỏ vẫn là video, nói nhiều hơn)."""
    music, speech = scores(wave)
    return music > 0.3 and music > speech


BROWSER_EXES = ("chrome", "msedge", "firefox", "coccoc", "brave", "opera")


def other_meters():
    """[(tên app, thanh nhảy)] các app KHÁC trình duyệt đang mở tiếng (Discord, Zalo, game, âm báo...) theo Volume Mixer.
    Liệt kê mất ~60ms nên làm một lần mỗi lượt nghe; đọc thanh nhảy chỉ ~0.5ms. Thiếu pycaw thì [] (cứ nghe như cũ)."""
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
        comtypes.CoInitialize()  # luồng phụ chưa bật COM; gọi lại nhiều lần vô hại
        # bỏ chính app này: lúc thu loopback, Windows tính luồng thu là một "app đang phát" to đúng bằng tiếng thu được
        named = [((s.Process.name().lower() if s.Process else "system"), s) for s in AudioUtilities.GetAllSessions()
                 if s.ProcessId != os.getpid()]
        return [(n, s._ctl.QueryInterface(IAudioMeterInformation)) for n, s in named if not n.startswith(BROWSER_EXES)]
    except Exception:
        return []


def loudest(meters):
    """(tên, độ to 0-1) app khác đang kêu to nhất, hoặc None nếu không app nào quá 0.02."""
    top = max(((n, m.GetPeakValue()) for n, m in meters), key=lambda x: x[1], default=None)
    return top if top and top[1] > 0.02 else None


def listen(seconds=3):
    """Thu tiếng loa đang phát -> sóng mono 16kHz, hoặc None nếu im lặng hay có app khác (Discord...) cùng phát tiếng,
    kẻo nghe lẫn. Loopback không có tiếng thì Windows không gửi gì, đọc kiểu chờ sẽ treo mãi: dùng callback, trong lúc
    thu thì cứ 0.1 giây xem app khác có kêu không."""
    import pyaudiowpatch as pa
    from scipy.signal import resample_poly
    p = pa.PyAudio()
    try:
        dev = p.get_default_wasapi_loopback()
        rate, ch = int(dev["defaultSampleRate"]), dev["maxInputChannels"]
        buf = []
        s = p.open(format=pa.paFloat32, channels=ch, rate=rate, input=True, input_device_index=dev["index"],
                   frames_per_buffer=1024, stream_callback=lambda data, *_: (buf.append(data), pa.paContinue))
        meters, mixed = other_meters(), None
        for _ in range(round(seconds * 10)):
            time.sleep(0.1)
            mixed = mixed or loudest(meters)
        s.stop_stream()
        s.close()
    finally:
        p.terminate()
    if mixed:
        print(time.strftime("%H:%M:%S"), "Bỏ lượt nghe nhạc: %s cũng đang phát tiếng (%.2f)" % mixed, file=sys.stderr, flush=True)
    if not buf or mixed:
        return None
    x = np.frombuffer(b"".join(buf), np.float32).reshape(-1, ch).mean(axis=1)
    if np.sqrt(np.mean(x ** 2)) < 1e-3:  # gần như câm (đang tắt tiếng)
        return None
    return resample_poly(x, 16000, rate).astype(np.float32)


def hears_music():
    """True / False theo tai; None nếu không nghe được (thiếu thư viện / model, im lặng, card âm thanh không cho thu)."""
    try:
        wave = listen()
        return None if wave is None else is_music_sound(wave)
    except Exception as e:
        print(time.strftime("%H:%M:%S"), "Không nghe được tiếng máy:", repr(e), file=sys.stderr, flush=True)
        return None
