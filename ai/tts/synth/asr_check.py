import os
import sys, glob, sherpa_onnx as so, soundfile as sf, numpy as np
from scipy.signal import resample_poly
r = so.OfflineRecognizer.from_sense_voice(os.path.expanduser('~/aihub/ft/exp/ft1/onnx/model.int8.onnx'), os.path.expanduser('~/aihub/ft/exp/ft1/onnx/tokens.txt'), num_threads=4, language='ko', use_itn=False)
for f in sorted(glob.glob(sys.argv[1] + '/*.wav')):
    a, sr = sf.read(f, dtype='float32'); a = resample_poly(a, 16000, sr).astype(np.float32)
    s = r.create_stream(); s.accept_waveform(16000, a); r.decode_stream(s); print(f.split('/')[-1], round(len(a)/16000,1), '초 →', s.result.text)
