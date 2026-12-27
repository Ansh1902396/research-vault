---
type: paper
title: 'FastSpeech 2: Fast and High-Quality End-to-End Text to Speech'
aliases:
- 'FastSpeech 2: Fast and High-Quality End-to-End Text to Speech'
arxiv: '2006.04558'
url: https://arxiv.org/abs/2006.04558
authors:
- Yi Ren
- Chenxu Hu
- Xu Tan
- Tao Qin
- Sheng Zhao
- Zhou Zhao
- Tie-Yan Liu
year: 2020
venue: Accepted by ICLR 2021
one_line: Speak a whole sentence at once, with speed and pitch you control
topic: Speech synthesis
status: explained
added: 2026-12-27
concepts:
- '[[One-to-many problem]]'
- '[[Mel spectrogram]]'
- '[[Autoregressive and parallel]]'
- '[[Mean opinion score]]'
pdf: '[[2006.04558.pdf]]'
---
> [!abstract] In one breath
> Text doesn't say how long, how high or how loud each sound should be, so a model that writes all of a sentence's audio frames at once has to guess, and it averages. FastSpeech 2 tells it: it measures length, pitch and loudness from real recordings, trains small predictors for them, and feeds them in. Training gets simpler and the voice gets better.

## The problem
The sentence "hello" can be said a thousand ways. That is the [[One-to-many problem]]: one input, many right answers.

Older models such as Tacotron 2 dodge it by writing one frame at a time, each looking at the last. It works, but it is slow, and it can skip or repeat words.

The first FastSpeech wrote all frames at once. To cope with the many right answers it trained on the *output of a teacher model*, which is smoother than real speech. That cost three things (§2.1): a slow two-stage training, detail lost in the teacher's copies, and sound lengths read off the teacher's attention, which were often off.

## How it works
1. **Encoder.** Each phoneme (a speech sound, such as AH) becomes a vector of 256 numbers. Four Transformer blocks mix in the context (§2.2, Appendix A).
2. **Length regulator.** A small predictor says how many spectrogram frames each sound lasts, and its vector is copied that many times (§2.3, Figure 1(b)).
3. **Pitch and energy.** Two more predictors give a value for every frame. Each value picks one of 256 learned vectors, which is added to the copy (§2.3).
4. **Decoder.** Four more blocks turn the frames into a [[Mel spectrogram]], all at once (§2.2).
5. **Vocoder.** A separate model turns that picture into audio. The paper uses Parallel WaveGAN; [[HiFi-GAN]] fits the same slot.

In training the model gets the **true** length, pitch and energy, measured from the recording, while the predictors learn to guess them. At speaking time the guesses take over (§2.3). Lengths come from the Montreal Forced Aligner, a tool that lines up text with audio.

Pitch gets special care. The curve wobbles at several speeds at once, so the predictor doesn't guess it directly. It guesses ten simpler curves, slow to fast, which add up to the pitch (Appendix C).

FastSpeech 2s is a variant that skips the spectrogram and writes audio directly (§2.4).

## Worked example
Say "hello" is HH, AH, L, OW. The lengths are made up; the arithmetic is the paper's.

| Sound | Predicted log length | Frames |
|---|---|---|
| HH | 1.61 | 5 |
| AH | 2.08 | 8 |
| L | 1.95 | 7 |
| OW | 2.71 | 15 |

- **Frames:** 5 + 8 + 7 + 15 = 35. Four vectors become 35 columns.
- **Time:** each frame moves 256 samples at 22,050 Hz, so 35 × 256 = 8,960 samples = 406 ms.
- **Pitch lookup:** frame 17 is at 220 Hz. With 256 steps spaced on a log scale from 80 to 400 Hz, that is step 160. Vector 160 is added to that frame's copy.
- **Turn it up:** multiply by 1.5 before the lookup and 220 Hz becomes 330 Hz, step 225. Same words, higher voice.

```python
import numpy as np
h = np.random.randn(4, 256)                    # HH AH L OW
frames = np.exp([1.61, 2.08, 1.95, 2.71]).round().astype(int)
x = np.repeat(h, frames, axis=0)               # the whole length regulator
print(frames, x.shape)                         # [ 5  8  7 15] (35, 256)
```

## The maths, symbol by symbol
**Rebuilding pitch from its ten simpler curves** (Appendix C, Eq. 2):

$$\hat F_0(t) = \sum_{i=1}^{10} \hat W_i(t)\,(i + 2.5)^{-5/2}$$

- $t$ is the frame, and $\hat F_0(t)$ the pitch there (log scale, shifted and scaled to mean 0 and spread 1).
- $\hat W_i(t)$ is curve number $i$. Small $i$ wiggles fast, large $i$ drifts slowly.
- $(i+2.5)^{-5/2}$ is a fixed weight: 0.0436 for $i=1$ and 0.0018 for $i=10$.

Without the split, one mean-squared-error target has to cover slow melody and fast wobble together, and the safe guess is a flat line.

**What the predictors minimise:** the squared distance to the measured value, in log units for length. **What the decoder minimises:** the average absolute difference between its spectrogram and the real one (§3.1). I found no weights stated for combining these terms.

## See it move
```explainer
Length regulator
```
Or watch it as a half-minute film:

![[Length regulator.mp4]]

## Results that matter
All on one English speaker, LJSpeech (§3.1).

| | Score or cost | Where |
|---|---|---|
| Real recordings, through the same vocoder | 3.92 ± 0.08 | Table 1 |
| **FastSpeech 2** | **3.83 ± 0.08** | Table 1 |
| Tacotron 2 | 3.70 ± 0.08 | Table 1 |
| FastSpeech | 3.68 ± 0.09 | Table 1 |
| Training time against FastSpeech | 17.02 h against 53.12 h | Table 2 |
| Speed against the Transformer TTS | 47.8× faster | Table 2 |
| Spread of pitch: real, with the ten curves, without | 54.4, 54.1, 42.3 | Table 3 |

Scores are listeners' ratings from 1 to 5.

## Nuances
- **Most of the gain isn't pitch and energy.** Listeners put FastSpeech 0.885 below FastSpeech 2. Removing both pitch and energy costs 0.370 (Table 6). The rest seems to come from training on real spectrograms and better lengths. That is my reading: such scores don't strictly add up.
- **Energy barely matters.** Removing it costs 0.040, removing pitch 0.245 (Table 6). If you build one predictor after length, build pitch.
- **"Better than autoregressive" is a close call.** FastSpeech 2 and Tacotron 2 overlap at the edges of their ± ranges (Table 1). The direct comparison with the Transformer model is clearer, at 0.235 (Table 1).
- **The vocoder is the ceiling.** Real speech drops from 4.30 to 3.92 just by passing through it (Table 1). FastSpeech 2 sits only `3.92 − 3.83 = 0.09` under that. A better vocoder was the bigger win, and [[HiFi-GAN]] came the same year.
- **"Simpler training" has a hidden step.** You must run an external aligner first. I found no mention of its time in the paper. The authors say they want to drop it (§2.3, footnote).
- **The 3× speedup counts the teacher.** FastSpeech's 53.12 hours include training its teacher model, and neither figure includes the vocoder (Table 2).
- **On pitch detail, a rival disagrees.** FastPitch (arXiv 2006.06873, same year) uses one pitch value per *sound*, not per frame, and judged finer values worse. I found no head-to-head test in either paper.
- **A wrong pointer.** §2.3 sends you to Appendix D for the pitch details. They are in Appendix C.

## Connections
- [[HiFi-GAN]]: the other half of a voice. FastSpeech 2 writes the spectrogram, HiFi-GAN reads it. They assume different spectrogram settings, which is the trap in [[Small TTS from two papers]].
- [[One-to-many problem]]: this paper's answer is "supply the missing information". A GAN's answer is "pick one and be convincing".
- **FastSpeech** (arXiv 1905.09263): where the length regulator comes from.
- **FastPitch** (arXiv 2006.06873): the same idea with one pitch per sound. Simpler to build.
- **VITS** (arXiv 2106.06103): learns the text-to-audio alignment itself and trains both halves as one model. It removes the external aligner this paper needs.

## What you could build
- [[Small TTS from two papers]]: this plus [[HiFi-GAN]], in your own code.
- **A voice puppeteer:** draw a pitch curve with the mouse and hear the sentence follow it. The model already takes pitch as an input, so nothing needs retraining.

## Check yourself
> [!question]- Why does copying vectors let the model write every frame at once?
> The number of frames is known before any audio exists. Each frame already has its own input, so none has to wait for the one before.

> [!question]- True pitch goes in during training, predicted pitch at speaking time. What could go wrong?
> The decoder has only seen perfect pitch. If the predictor is off, it gets inputs it never trained on. That is why the shape of the predicted pitch (Table 3) matters.

> [!question]- You drop the ten-curve trick and predict pitch directly. What do you hear?
> A flatter voice. The spread of pitch falls from 54.1 to 42.3, against 54.4 in real speech.

> [!question]- Which part would you leave out of a first version, and why?
> Energy. It costs 0.040 in the listening test, against 0.245 for pitch.

## Reading guide
### Abstract
Text leaves a lot unsaid: how long, how high and how loud. The first FastSpeech hid that by learning from another model's simplified speech. This one learns from real recordings and is told the missing facts.

The number to remember is 3× faster *training*. Speaking was already fast.

### 1 Introduction
**The history in one line:** Tacotron-style models write speech frame by frame, which is slow and can skip words. FastSpeech wrote all frames at once, but needed a teacher model.

**Three complaints about FastSpeech** (third paragraph) set up the paper: two rounds of training, blurred targets, and sound lengths that were off. Each one gets its own fix in §2.

### 2.1 Motivation
The core argument, and worth reading slowly. One sentence has many correct recordings, so a model given only text can't know which one it is being marked against. It either averages them or memorises the training set. See [[One-to-many problem]].

The cure here: hand over the missing information.

### 2.2 Model Overview
**Look at** Figure 1(a) from the bottom up: sounds in, encoder, variance adaptor, decoder, spectrogram out.

Three changes from FastSpeech:
1. No teacher. Train on real spectrograms.
2. Lengths come from an alignment tool, and pitch and energy are added.
3. A second version, 2s, skips the spectrogram.

### 2.3 Variance Adaptor
The part you would build. Three small predictors, all the same shape (Figure 1(c)).
- **Length:** how many frames each sound lasts. Its vector is copied that many times.
- **Pitch:** one value per frame, turned into one of 256 learned vectors and added.
- **Energy:** the same, for loudness.

**The trick is in the training.** The decoder is fed the *true* values while the predictors practise on the side. At speaking time the predictions take over.

Drag the length and pitch in the animation under this section.

```explainer
Length regulator
```

### 2.4 FastSpeech 2s
Going straight from text to audio is harder for two reasons. A wave holds even more that the text doesn't say, such as phase. And whole sentences of audio don't fit in memory, so it trains on short clips (`20480 / 22050 = 0.93` seconds).

Two fixes: a judge, as in a [[GAN vocoder]], so that it needn't predict phase exactly. And the spectrogram decoder stays during training as a helper, then is thrown away.

### 2.5 Discussions
Who else was doing this. The line that matters if you build: a rival (Łańcucki, 2020, the FastPitch paper) uses one pitch value per *sound*. This paper uses one per *frame*, which is finer and harder to predict.

### 3.1 Experimental Setup
One speaker and about 24 hours of audio. Slices of 1024 samples, moved by 256, at 22050 Hz, so one frame is `256 / 22050 = 11.6` ms.

"Following Shen et al." hides the spectrogram settings, and they differ from HiFi-GAN's. See [[Mel spectrogram]].

### 3.2 Results
Two tables, two kinds of test. Table 1(a) asks listeners to rate each clip from 1 to 5. Table 1(b) plays two clips and asks which is better. The second is more sensitive to small differences.

### 3.2.1 Model Performance
**Find the ceiling first.** Real speech scores 4.30, but only 3.92 after passing through the vocoder. Everything below shares that vocoder, so 3.92 is the best anyone could get. FastSpeech 2 reaches 3.83.

**A doubt:** "surpasses autoregressive models" rests on 3.83 ± 0.08 against 3.72 ± 0.07 and 3.70 ± 0.08. Those ranges touch. The side-by-side test (-0.235) is firmer.

**On speed** (Table 2): 47.8× is measured against the slow Transformer TTS. FastSpeech was already at 48.5×.

### 3.2.2 Analyses on Variance Information
Does it really speak with livelier pitch? Table 3 compares the *spread* of pitch. Real speech: 54.4. FastSpeech 2: 54.1. Without the wavelet trick: 42.3, a flatter voice.

Table 5 checks the lengths against 50 clips aligned by hand. The error falls from 19.68 to 12.47 ms, or from `19.68 / 11.6 = 1.7` frames to `12.47 / 11.6 = 1.1`.

### 3.2.3 Ablation Study
What each part is worth to listeners (Table 6), for FastSpeech 2:
- no energy: -0.040
- no pitch: -0.245
- neither: -0.370

Energy barely matters here, and pitch does. For 2s both matter more (-1.130 without pitch), since it has no spectrogram stage to fall back on.

### 4 Conclusion
Read the second paragraph. The authors admit that the outside tools for alignment and pitch are a cost, and hope to drop them. VITS (arXiv 2106.06103) later learned the alignment inside the model.

### A Model Configuration
The shopping list for building it. The sizes that matter most: 256 numbers per sound, 4 blocks on each side, 2 attention heads, filters 9 wide. The predictors use a high dropout of 0.5, because they overfit easily.

### B Training and Inference
One V100 GPU, 48 sentences at a time, 160k steps. That is the 17.02 hours in Table 2. FastSpeech 2s needs two GPUs and 600k steps.

### C.1 Continuous Wavelet Transform
A pitch curve mixes slow melody with fast wobble. The transform splits it into 10 curves, one per speed, and Eq. 2 adds them back up.

**The scales double each time:** from `2^2 × 5 ms = 20 ms`, shorter than a sound, to `2^11 × 5 ms = 10.24 s`, longer than a sentence.

You can use this without the integrals. The code is one matrix multiply each way.

### C.2 Implementation Details
Four steps before the split, in this order: fill the gaps where the voice is silent, take the log, shift and scale each sentence to mean 0 and spread 1, then split.

**Easy to miss:** the mean and spread are thrown away in step 3, so the model must predict those two numbers as well. Without them every sentence comes back at the wrong height.

### D Case Study on Pitch Contour
One example, chosen at random. **Look at** Figure 3: the FastSpeech curve is flatter and the other two follow the real one's ups and downs. One sentence can illustrate a point and can't prove it. Table 3 is the evidence.

### E Variance Control
The bonus of feeding pitch in: you can change it. Multiply the curve by 0.75 or 1.50 before the lookup and the same sentence comes out lower or higher (Figure 4). Nothing is retrained.

## Words to know
- **Phoneme**: one unit of speech sound, such as the AH in "hut". The paper uses 76, counting punctuation.
- **Phoneme embedding**: the learned list of 256 numbers that stands for one sound.
- **Hidden sequence** (phoneme hidden sequence): the model's inner vectors, one per sound or per frame.
- **Encoder**: turns the input sounds into vectors that know their context.
- **Decoder** (mel-spectrogram decoder): turns the stretched vectors into the spectrogram.
- **Variance adaptor**: the block that adds length, pitch and energy.
- **Length regulator**: copies each sound's vector once per frame it should last.
- **Forced alignment** (Montreal forced alignment, MFA): given audio and its text, find when each sound starts and ends.
- **Pitch contour**: the voice's pitch over time, drawn as a curve.
- **Energy**: how strong the sound is in one frame, roughly its loudness.
- **Prosody**: the melody, rhythm and stress of speech.
- **Continuous wavelet transform** (CWT, iCWT): splits a curve into simpler curves, from slow to fast, that can be added back together.
- **Pitch spectrogram**: the pitch curve after the wavelet split, as 10 curves.
- **Self-attention**: lets each position look at every other and take what it needs.
- **Feed-forward Transformer block** (FFT, feed-forward Transformer): self-attention followed by two filters. "FFT" here is not the Fourier transform.
- **Knowledge distillation** (teacher-student distillation, distillation): train a model to copy another model's output instead of real data.
- **Teacher model** (teacher): the model being copied.
- **Attention map**: a table of which input each output looked at. FastSpeech read sound lengths off it.
- **Ground-truth** (GT): the real recording, or a value measured from it.
- **Phase**: where in its cycle each wave starts. Spectrograms drop it, and audio needs it.
- **STFT** (short-time Fourier transform): cut audio into short slices and measure the frequencies in each.
- **MSE** (mean square error): the average squared difference. Big misses cost most.
- **MAE** (mean absolute error): the average absolute difference.
- **CMOS**: listeners hear two versions and say which is better and by how much. Zero is a tie.
- **RTF**: seconds of work per second of audio. Below 1 is faster than real time.
- **DTW** (dynamic time warping): compares two curves after stretching time so that they line up.
- **Standard deviation**: how widely values spread around their average.
- **Skewness**: whether the spread leans to one side.
- **Kurtosis**: how often extreme values turn up.
- **Layer normalization**: rescales each vector so that training stays steady.
- **Dropout**: switch off random units in training, so the model can't lean on any one.
- **Parallel WaveGAN** (PWG): the GAN vocoder that turns every model's spectrogram into audio here.
- **Tacotron 2**: a text-to-spectrogram model that writes one frame at a time.
- **Transformer TTS**: the frame-by-frame model used as FastSpeech's teacher.
- **Grapheme-to-phoneme**: turning spelling into sounds.
- **Non-causal convolution**: a filter that may look at later samples as well as earlier ones.

## My take
