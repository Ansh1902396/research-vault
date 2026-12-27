---
type: concept
one_line: A small picture of sound, spaced the way ears hear pitch
topic: Speech synthesis
aliases:
- mel
- log-mel
- mel-spectrogram
- mel-spectrograms
- mels
---
> [!abstract] In one breath
> A picture of sound: time runs left to right, pitch runs bottom to top, and brightness is loudness. The pitch axis is squeezed the way ears hear it, which makes it a small, convenient middle step between text and audio.

## Intuition
Cut audio into short overlapping slices. For each slice, ask how much of each frequency is in it. Stack the answers side by side and you have a spectrogram.

Ears notice the step from 200 to 300 Hz far more than from 7,200 to 7,300 Hz. So instead of evenly spaced frequencies, add them up into about 80 bands, narrow at the bottom and wide at the top. That is the "mel" part. Then take the logarithm, because loudness is heard that way too.

What is thrown away is **phase**: where each wave is in its cycle. That is why turning the picture back into sound needs a [[GAN vocoder]] or something like it.

## Worked example
Settings used by [[FastSpeech 2]] and [[HiFi-GAN]]: 22,050 samples a second, slices of 1,024 samples, a new slice every 256, and 80 bands.

- A new column every 256 / 22,050 s = 11.6 ms, so about 86 columns a second.
- One second of audio is 22,050 numbers. Its mel picture is 86.1 × 80 = 6,890. That is 3.2 times fewer.
- With bands from 0 to 8,000 Hz, about a third of the 80 bands cover the lowest 1,000 Hz, where most of a voice's melody is.

```python
import librosa, numpy as np
y, sr = librosa.load("clip.wav", sr=22050)
m = librosa.feature.melspectrogram(y=y, sr=sr, n_fft=1024, hop_length=256, n_mels=80, fmin=0, fmax=8000, power=1.0)
logmel = np.log(np.clip(m, 1e-5, None))   # shape (80, frames)
```

## See it move
```explainer
Joining FastSpeech 2 and HiFi-GAN
```

## Where it breaks
**Two mels are only compatible if every setting matches**: sample rate, slice, step, bands, lowest and highest frequency, the logarithm and the floor under it, padding, and the mel formula. Nothing in the file tells you. A mismatch doesn't crash, it just sounds wrong.

| Setting | Tacotron 2's recipe, which FastSpeech 2 follows | HiFi-GAN's official code | MelGAN's official code |
|---|---|---|---|
| Frequency range | 125 to 7,600 Hz | 0 to 8,000 Hz | from 0, no upper limit set |
| Floor before the log | 0.01 | 0.00001 | 0.00001 |
| Logarithm | natural | natural | base 10 |

The last row is easy to miss: base 10 values are 2.3 times smaller than natural ones.

It is also a lossy middle step. Models trained end to end, such as VITS, use a richer picture inside or skip it.

## Papers that use it
- [[FastSpeech 2]] writes one from text.
- [[HiFi-GAN]] reads one and makes audio. It also compares mels in its loss.
- [[MelGAN]] reads one and makes audio, with no mel in its loss.

## Related ideas
- [[GAN vocoder]]: fills in the phase the picture leaves out.
- [[One-to-many problem]]: many waves share one mel, just as many readings share one text.

## My take
