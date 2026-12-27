---
type: paper
title: 'MelGAN: Generative Adversarial Networks for Conditional Waveform Synthesis'
aliases:
- 'MelGAN: Generative Adversarial Networks for Conditional Waveform Synthesis'
arxiv: '1910.06711'
url: https://arxiv.org/abs/1910.06711
authors:
- Kundan Kumar
- Rithesh Kumar
- Thibault de Boissiere
- Lucas Gestin
- Wei Zhen Teoh
- Jose Sotelo
- Alexandre de Brebisson
- Yoshua Bengio
- Aaron Courville
year: 2019
venue: ''
one_line: Turn spectrograms into speech with a small GAN, faster than real time on CPU
topic: Speech synthesis
status: explained
added: 2026-12-27
concepts:
- '[[GAN vocoder]]'
- '[[Feature matching]]'
- '[[Receptive field]]'
- '[[Mel spectrogram]]'
- '[[One-to-many problem]]'
pdf: '[[1910.06711.pdf]]'
---
> [!abstract] In one breath
> MelGAN turns a spectrogram into sound in one pass with a small network. It never compares its wave with the real one sample by sample. Three judges listen at different speeds, and the network learns to cause the same reactions *inside* the judges as real audio does. It is very fast, and clearly a step below the slow models in quality.

## The problem
A [[Mel spectrogram]] has one column per 256 audio samples and no phase, so something has to invent the fine detail.

In 2019 there were three ways (§1). Griffin-Lim is plain signal processing and sounds robotic. WaveNet sounds good but writes one sample at a time. Parallel models were fast on a GPU but heavy: WaveGlow has 87.9M parameters, and others needed a trained teacher model first.

GANs were the obvious small and fast option, but nobody had made them work well on raw audio without a teacher's help. This paper is a list of the choices that made it work.

## How it works
**1. Stretch the spectrogram.** The generator makes it longer in four steps, `8 × 8 × 2 × 2 = 256`, using transposed convolutions (§2.1, Figure 1a). Each filter is twice as wide as its step, so neighbouring outputs overlap evenly. Uneven overlap is heard as a hiss.

**2. Look around after each stretch.** A stack of three filters with gaps of 1, 3 and 9 lets each point see 27 points, each exactly once (§2.1, Figure 4). This is a wide [[Receptive field]] at low cost.

**3. Put in no noise.** The same spectrogram always gives the same wave. Adding noise made little audible difference (§2.1).

**4. Judge at three speeds.** Three identical judges hear the audio at full rate, averaged down by 2, and by 4 (§2.2, Figure 1b). Each gives a row of scores, one per overlapping window, and not one verdict for the clip.

**5. Compare inside the judge.** The generator is trained to fool the judges and to match their inner layers' outputs on the real clip. That second part is [[Feature matching]] (§2.3). There is no loss on the wave itself.

**6. Weight normalization everywhere,** in the generator and the judges (§2.1, §2.2).

## Worked example
I did these sums by hand, twice. They were not run in Python.

**Length.** The official code trains on clips of `8192` samples. That is `8192 / 256 = 32` spectrogram columns, which grow like this:

`32 → 256 → 2048 → 4096 → 8192`

At `22050` samples a second the clip lasts `8192 / 22050 = 0.37 s`.

**Loss.** One judge scores the real clip `0.8` and the fake one `−0.3`. Above 1 counts as surely real, below −1 as surely fake.
- Judge: `max(0, 1 − 0.8) + max(0, 1 − 0.3) = 0.2 + 0.7 = 0.9`. It still has work to do.
- Generator, fooling part: `−(−0.3) = 0.3`.

One inner layer gives `[1, 0, 2]` on the real clip and `[0.5, 0, 1]` on the fake.
- Feature matching: `(0.5 + 0 + 1) / 3 = 0.5`, times 10 is `5`.
- Generator total: `0.3 + 5 = 5.3`.

In this example nearly all of the generator's loss comes from matching, not from fooling.

## The maths, symbol by symbol
$$\mathcal{L}_{FM}(G, D_k) = \mathbb{E}\Big[\sum_{i=1}^{T} \frac{1}{N_i} \lVert D_k^{(i)}(x) - D_k^{(i)}(G(s)) \rVert_1\Big] \qquad (\text{Eq. 3})$$

- $s$: the spectrogram. $x$: the real wave. $G(s)$: the generated wave.
- $D_k^{(i)}$: the output of layer $i$ inside judge $k$, a grid of channels × time.
- $N_i$: how many numbers that layer holds. Without it, big layers would drown out small ones.
- $T$: the number of layers compared.

$$\min_G \; \mathbb{E}\Big[\sum_{k=1}^{3} -D_k(G(s))\Big] + \lambda \sum_{k=1}^{3} \mathcal{L}_{FM}(G, D_k) \qquad (\text{Eq. 4})$$

- The first part pushes the judges' scores for fake audio up.
- $\lambda = 10$ weighs the matching. It is the only term that ties the output to *this* recording: the judges never see the spectrogram, so without it any realistic speech would do.

**The judge's loss is misprinted.** Eq. 1 writes $\min(0, 1 - D_k(x))$ and minimises it. That has no floor: a score of 5 gives `min(0, −4) = −4`, a score of 50 gives `−49`. The hinge loss needs `max`, and the official code has it:

```python
loss_D += F.relu(1 + fake_score).mean()   # push fake below -1
loss_D += F.relu(1 - real_score).mean()   # push real above +1
```

## See it move
```explainer
Dilated residual stack
```

## Results that matter
| Model | Score, real spectrograms | Size | CPU, one core | GPU (1080 Ti) |
|---|---|---|---|---|
| Real recordings | 4.52 ± 0.04 | | | |
| WaveGlow | 4.11 ± 0.05 | 87.9M | 1.58 kHz | 223 kHz |
| WaveNet | 4.05 ± 0.05 | 24.7M | 0.0627 kHz | 0.0787 kHz |
| **MelGAN** | **3.61 ± 0.06** | 4.26M | 51.9 kHz | 2500 kHz |
| Griffin-Lim | 1.57 ± 0.04 | | | |

Tables 1 and 3, one speaker (LJ Speech). For audio at `22050` samples a second, MelGAN runs at `2500 / 22.05 = 113×` real time on the GPU and `51.9 / 22.05 = 2.4×` on the CPU.

**In a full text-to-speech chain** (Table 5): 3.72 with MelGAN, 4.10 with WaveGlow, 4.46 for real speech.

**Taking parts away** (Table 2, short training, full model 3.09):

| Change | Score |
|---|---|
| spectral instead of weight normalization | 1.33 |
| judge the whole clip, not windows | 2.29 |
| add an L1 loss on the wave | 2.59 |
| no dilated stacks | 2.60 |
| one judge, not three | 2.93 |
| no weight normalization | 3.03 |

## Nuances
- **The generator was not the bottleneck. The judges were.** A later study (arXiv 2103.05236, Table 2) retrained this generator with [[HiFi-GAN]]'s judges. It scored `3.995` against `3.985` for a small HiFi-GAN generator, in the same test. That is a tie.
- **"Comparable" hides half a point.** The text calls MelGAN comparable to WaveNet and WaveGlow. Table 3 has it `4.11 − 3.61 = 0.50` behind WaveGlow, with intervals far apart. The introduction's "slight quality degradation" is closer.
- **The famous part has weak support here.** One judge scores 2.93 ± 0.11 and three score 3.09 ± 0.11, so the intervals overlap. The same goes for weight normalization (3.03). HiFi-GAN's Table 2 gives firmer evidence for multi-scale judges: `3.74` without, `4.10` with.
- **Feature matching was never removed in a test.** Table 2 has no such row. The multi-band follow-up (arXiv 2005.05106, Table 3) swapped it for a spectrogram loss: `4.04` to `4.06`, a tie, but training got shorter. So something must tie the output to the recording, but it need not be this.
- **The loss weight in the code is not the one in the paper.** Eq. 4 gives every layer a weight of 10. The code also multiplies by `4/5 × 1/3`, so each layer really gets `10 × 0.267 = 2.67`. HiFi-GAN's weight of 2 is therefore closer to this than it looks. If you build from the equation, expect a different balance.
- **The figure and the code disagree.** Figure 4 shows the second filter in each block as 3 wide. The code uses 1. Only 1 gives the 27 points the text claims: with 3 it would be `27 + 3 × 2 = 33`.
- **The slower judges' windows are bigger than the training clip.** From Table 6 I get a window of `4951` samples for the first judge and about `9904` and `19810` for the others, against clips of `8192`. So I think "window-based" only truly describes the first one.
- **More reach would have helped.** The multi-band paper added a gap of 27 to each stack and went from `4.06` to `4.35` (its Table 3).
- **It was not tuned on a text model's output.** The vocoder saw only real spectrograms in training (§3.2). The WaveNet version scored just 3.40 in that chain, and the authors left it out of Table 5 because they suspect the same cause.
- **Unseen speakers:** 3.49 against 4.19 for real speech (Table 4), and the only rival there is Griffin-Lim. It works on new voices, but the gap is wide.

## Connections
**In the vault**
- [[HiFi-GAN]]: the direct successor. It keeps the four-step stretch, the three-speed judges and feature matching. It adds multi-period judges and a spectrogram loss. Adding only the multi-period judges to MelGAN gave `3.35 − 2.88 = 0.47` there.
- [[FastSpeech 2]]: writes spectrograms that a vocoder like this one reads.
- [[GAN vocoder]]: the family this paper made practical.
- [[Feature matching]] and [[Receptive field]]: the two ideas to carry away.

**On arXiv**
- **Parallel WaveGAN** (1910.11480): the closest rival, posted two weeks later. It ties the output to the recording with spectrograms at several resolutions, where MelGAN uses feature matching. Smaller (`1.44M`) but slower by its own numbers: `28.68×` real time on one GPU, on other hardware.
- **Multi-band MelGAN** (2005.05106): more reach, a spectrogram loss, four frequency bands at once. About 7 times faster on CPU than the original.
- **GAN Vocoder: Multi-Resolution Discriminator Is All You Need** (2103.05236): shows that the judges matter more than the generator.

## What you could build
- **A vocoder for a laptop:** this generator trained with [[HiFi-GAN]]'s judges and spectrogram loss. The generator-swapping study suggests you keep the speed and lose little quality. It could replace the vocoder in [[Small TTS from two papers]].
- **The missing test:** train three small copies, with feature matching, with a spectrogram loss, and with neither. Listen at the same step count. The paper never ran this.

## Check yourself
> [!question]- Why does adding an L1 loss on the wave make the audio worse?
> Many waves fit one spectrogram. L1 punishes a wave that sounds right but is shifted slightly, and rewards a blurred average. The score fell from 3.09 to 2.59.

> [!question]- Why gaps of 1, 3 and 9 with filters 3 wide, and not 1, 2, 4 or 1, 4, 16?
> Growing by the filter's width covers 27 points once each. Slower growth reads some points more than others. Faster growth leaves holes.

> [!question]- The judges never see the spectrogram. What stops the generator from saying something else?
> Feature matching. It compares the judges' inner layers on the generated clip and on the real recording of the same sentence.

> [!question]- You have a MelGAN that sounds metallic. Change the generator or the judges first?
> The judges. With HiFi-GAN's judges this same generator tied with HiFi-GAN's small one.

> [!question]- What goes wrong if you code Eq. 1 exactly as printed?
> The loss has no floor, so the judge is rewarded for ever larger scores. Use `max`, or `relu`, in place of `min`.

## Reading guide
### Abstract
The claim: with the right design, a plain GAN can turn a [[Mel spectrogram]] into good audio, with no teacher model, and very fast.

**Check as you read:** "high quality" is Table 3, where it trails WaveGlow by half a point. The speed claim holds up in Table 1.

### 1 Introduction
A tour of the options in 2019: signal processing (robotic), one sample at a time (slow), parallel but heavy (WaveGlow, or a student trained by a teacher).

**Look at** the paragraph on GANs for audio. Earlier attempts either avoided raw audio or needed a teacher. That is the gap this paper fills.

**A doubt:** the contributions say "without perceptual loss functions". §2.3 then says its own feature matching is similar to one. The difference is that the judge is trained along the way, not borrowed.

### 2 The MelGAN Model
Figure 1 is the whole paper on one page. On the left, the generator: stretch, look around, repeat. On the right, one judge copied three times, with averaging between the copies.

**Look at** the arrows leaving every layer of the judge. Those "feature maps" are what the generator is trained to match.

### 2.1 Generator
Four design choices, each fixing a sound you can hear.
- **No noise input:** it made little difference. See [[One-to-many problem]].
- **Gaps of 1, 3, 9:** a wide [[Receptive field]], so distant points agree.
- **Filter width a multiple of the step:** avoids a hiss from uneven overlap.
- **Weight normalization:** instance normalization wiped out pitch and sounded metallic.

**A doubt:** the reason given against spectral normalization is about the judge, though the paragraph is about the generator.

```explainer
Dilated residual stack
```

### 2.2 Discriminator
Three copies of one judge, hearing the audio at full, half and quarter rate. Averaging removes fast detail, so the slower judges must attend to broad shape.

Each judge scores overlapping windows, not the whole clip. That works for any length and keeps attention on local detail.

**What came next:** averaging throws detail away for good. [[HiFi-GAN]] later folded the audio instead, and that made the bigger difference.

### 2.3 Training objective
The part to read twice. The generator has two goals: raise the judges' scores (Eq. 2) and match their inner layers on real audio (Eq. 3). Eq. 4 adds them, with a weight of 10. See [[Feature matching]].

**Careful:** Eq. 1 is misprinted. Both `min(0, …)` should be `max(0, …)`. The official code is right.

**Look for what is absent:** there is no loss on the wave. Adding one made the audio worse (Table 2).

### 2.4 Number of parameters and inference speed
Read Table 1 down the CPU column. MelGAN makes 51.9 thousand samples a second on one core, and speech needs about 22. The others are far below that line, so this was a change in kind: usable without a GPU.

**Units:** kHz here means thousands of samples made per second. It has nothing to do with pitch.

### 3 Results
Four experiments. Only the first two have listening scores. The music ones (§3.3 and §3.4) rest on samples you can listen to, so treat them as demonstrations.

### 3.1 Ground truth mel-spectrogram inversion
**Table 2** removes one part at a time after short training. The big losses are spectral normalization, whole-clip judging, the wave loss and missing dilation. The last two rows before the baseline overlap with it, so they prove little.

**Table 3** is the fair summary after full training: 3.61, against 4.11 for WaveGlow and 1.57 for Griffin-Lim.

**Don't compare the tables.** The same design scores 3.09 in one and 3.61 in the other, with different training and a different test. See [[Mean opinion score]].

### 3.2 End-to-end speech synthesis
Now the spectrograms come from a text model. MelGAN scores 3.72 and WaveGlow 4.10 with the same text model (Table 5). Compare those two rows; the Tacotron2 row changes the text model as well.

**Look at** the paragraph after the table. A WaveNet version scored 3.40 and was left out. The likely reason, that it was never tuned on generated spectrograms, applies to any vocoder you train.

### 3.3 Non autoregressive decoder for music translation
A swap test: take a system that ends in a slow WaveNet-style decoder and put MelGAN there. It only needs new stretch factors, `10 × 10 × 2 × 2 × 2 = 800`.

The speed-up is about 2500 times. Quality is described as "decent", with no listening test.

### 3.4 Non-autoregressive decoder for VQ-VAE
The same swap in a system that squeezes piano music into a short list of codes.

**The interesting part:** here a random global vector *does* help. The codes keep much less than a spectrogram does, so more is left to invent. That fits §2.1, where noise was useless because the input already said so much.

### 4 Conclusion and future work
An honest list of limits. The output length must be a fixed multiple of the input length, so it can't line up text with audio by itself. And feature matching needs the real recording of every training example.

### A Model Architecture
What you need to rebuild it: Table 6 for both networks, Figure 4 for the dilated stack.

**If you build:** Figure 4 draws the second filter of each block 3 wide. The official code uses 1, and that matches the 27 points claimed in Figure 1.

### B Hyper-parameters and Training Details
Short and useful: batch of 16, Adam at 0.0001 with betas 0.5 and 0.9, matching weight 10, one desktop GPU.

**If you build:** the official code scales the matching loss down further, to about `10 × 4/5 × 1/3 = 2.67` per layer. Copy the code, not the number.

### C Evaluation Method - MOS
200 crowd workers, 15 clips each, one clip at a time. Headphones were required, but the text doesn't say this was checked. The formula gives the ± in the tables. It treats every rating as independent, though each person gave several, so the true uncertainty is probably larger.

## Words to know
- **Generator**: the network that makes the audio.
- **Discriminator** (discriminator block): the judge. A network that learns to tell real audio from generated audio.
- **Multi-scale architecture** (multi-scale discriminator): three copies of the judge, each hearing the audio at a different rate.
- **Window-based discriminator** (window-based objective, Markovian window-based discriminator): a judge that scores many short stretches and not the clip as a whole.
- **Raw waveform** (raw audio): sound as a list of numbers, one per sample.
- **Transposed convolution** (transposed convolutional layer, deconvolutional layer): a filter run backwards, so the output is longer than the input.
- **Dilated convolution** (dilation, dilated convolutional stack): a filter that skips points, so it reaches further with the same weights.
- **Residual block** (residual stack): layers whose result is added to their input, so they learn only a correction.
- **Checkerboard artifacts**: a regular pattern left by uneven overlap when stretching a signal. In audio it is a hiss.
- **Inductive bias**: what a network finds easy to learn because of how it is built.
- **Weight normalization**: learns the size and the direction of each filter separately, for steadier training.
- **Spectral normalization**: limits how strongly a layer can amplify its input.
- **Instance normalization**: rescales each channel of each example to a standard range. Here it erased pitch.
- **Hinge loss** (hinge version): stops pushing a score once it is past a margin, here +1 or −1.
- **LSGAN** (least-squares): a GAN that scores with squared distance to a target.
- **Perceptual loss**: compares two signals through the layers of a trained network, not directly.
- **Grouped convolution**: a filter bank split into groups that don't mix, which saves weights.
- **Distillation** (probability distillation): training a fast student model to copy a slow teacher.
- **Griffin-Lim**: a 1984 method that guesses the missing phase step by step. No learning, robotic sound.
- **WaveNet**: a model that writes audio one sample at a time. Good and slow.
- **WaveGlow**: a large parallel vocoder built from steps that can be undone.
- **Clarinet**: a parallel vocoder trained by copying a slow teacher.
- **Tacotron2**: a model that turns text into a mel spectrogram, one frame at a time.
- **Text2mel**: the authors' own model from text to spectrogram, used to test the vocoders.
- **VQ-VAE**: a network that squeezes a signal into a list of codes from a fixed set, and back.
- **Universal Music Translation Network**: a system that turns music from one style or instrument into another.
- **LJ Speech** (LJ Speech Dataset): recordings of one English speaker. The usual test bed.
- **VCTK**: recordings of many English speakers, used here for voices the model never heard.
- **Ablation study** (ablation studies): remove one part at a time to see what each is worth.

## My take
