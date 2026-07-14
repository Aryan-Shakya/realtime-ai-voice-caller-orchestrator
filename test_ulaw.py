import os
import math

def estimate_ulaw_volume(ulaw_bytes):
    if not ulaw_bytes: return 0
    total_sq = 0
    for b in ulaw_bytes:
        mag = (255 - b) if b >= 128 else (127 - b)
        total_sq += mag * mag
    return math.sqrt(total_sq / len(ulaw_bytes))

# Dummy silence (255)
silence = bytes([255] * 4000)
print("Silence RMS:", estimate_ulaw_volume(silence))

# Dummy low noise (magnitude ~ 5)
low_noise = bytes([(255-5) if i%2==0 else (127-5) for i in range(4000)])
print("Low Noise RMS:", estimate_ulaw_volume(low_noise))

# Dummy speech (random)
noise = os.urandom(4000)
print("Noise RMS:", estimate_ulaw_volume(noise))
