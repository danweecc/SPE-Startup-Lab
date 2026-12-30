"""Extract short non-musical panel samples from the owner's 261230_002.WAV."""
import argparse
from pathlib import Path

import numpy as np
from scipy import signal
import soundfile as sf

RATE = 48000
# Seconds in the original recorder file. Assignments are by listening sequence.
CLICKS = {
    "power-on": (8.230, 8.345),
    "power-off": (186.369, 186.511),
    "key": (48.520, 48.617),
    "release": (51.336, 51.428),
    # The pair around 99.9 s includes 3 and 6 kHz buzzer tones.
    "band": (110.593, 110.663),
    "band-release": (110.219, 110.259),
    "atu-a": (119.335, 119.381),
    "atu-b": (119.384, 119.425),
}


def extract(path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(path) as f:
        if f.samplerate != 96000 or f.channels != 2 or abs(f.frames/96000-196.023) > .005:
            raise ValueError("Expected the original stereo 96 kHz recording")

        def segment(start, end, cutoff):
            f.seek(round(start*f.samplerate))
            data = f.read(round((end-start)*f.samplerate))[:, 1]
            data = signal.resample_poly(data, 1, 2)
            sos = signal.butter(4, cutoff, 'highpass', fs=RATE, output='sos')
            return signal.sosfiltfilt(sos, data)

        def write(name, data):
            data = data / np.max(np.abs(data)) * .91
            sf.write(folder/(name+'.wav'), data, RATE, subtype='PCM_16')

        for name, (start, end) in CLICKS.items():
            data = segment(start, end, 320)
            data[:96] *= np.linspace(0, 1, 96)
            data[-960:] *= np.linspace(1, 0, 960)
            write(name, data)

        # Shutdown dash. Keep the acoustic attack. Loop the middle 80 ms
        # (160 cycles of the simulated 2 kHz command). Smooth into loop start.
        beep = segment(183.889, 184.030, 1500)
        beep[:96] *= np.linspace(0, 1, 96)
        end = 5376
        fade = np.linspace(0, 1, 480)
        beep[end-480:end] = beep[end-480:end]*(1-fade) + beep[1056:1536]*fade
        write('buzzer', beep[:end])

        # Isolate the stable airflow after startup. Subtract a stationary
        # room-noise estimate and crossfade the ends at constant power.
        fan = segment(12.15, 14.95, 180)
        noise = segment(4.20, 6.70, 180)
        opts = dict(fs=RATE, nperseg=2048, noverlap=1536)
        _, _, spec = signal.stft(fan, **opts)
        _, _, ambient = signal.stft(noise, **opts)
        floor = np.mean(abs(ambient)**2, axis=1, keepdims=True)
        ratio = floor / (np.mean(abs(spec)**2, axis=1, keepdims=True) + 1e-16)
        _, data = signal.istft(spec*np.sqrt(np.clip(1-1.4*ratio, .02, 1)), **opts)
        data = data[2400:len(fan)-2400]
        n = RATE//2
        angle = np.linspace(0, np.pi/2, n)
        seam = data[-n:]*np.cos(angle) + data[:n]*np.sin(angle)
        write('fan', np.r_[data[n:-n], seam])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recording', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    extract(args.recording, args.output)
