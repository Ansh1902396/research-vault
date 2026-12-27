---
type: paper
title: 'HiFi-GAN: Generative Adversarial Networks for Efficient and High Fidelity Speech Synthesis'
aliases:
- 'HiFi-GAN: Generative Adversarial Networks for Efficient and High Fidelity Speech Synthesis'
arxiv: '2010.05646'
url: https://arxiv.org/abs/2010.05646
authors:
- Jungil Kong
- Jaehyeon Kim
- Jaekyoung Bae
year: 2020
venue: NeurIPS 2020. Code available at https://github.com/jik876/hifi-gan
one_line: Turn spectrograms into near-real speech far faster than real time
topic: Speech synthesis
status: explained
added: 2026-12-27
concepts:
- '[[GAN vocoder]]'
- '[[Mel spectrogram]]'
- '[[One-to-many problem]]'
- '[[Autoregressive and parallel]]'
- '[[Mean opinion score]]'
pdf: '[[2010.05646.pdf]]'
---
> [!abstract] In one breath
> A spectrogram says which frequencies are present but not the exact wave. HiFi-GAN learns to draw that wave, fast. Its trick is in the judges: five of them look at the audio folded at different spacings, so repeating patterns, and mistakes in them, stand out.

## The problem
A [[Mel spectrogram]] throws information away. Many different waves share the same picture, and a model has to choose one that sounds real.

WaveNet did this well but one sample at a time, and there are 22,050 samples in a second. Earlier GAN models were fast but sounded worse: MelGAN scores 3.79 against 4.45 for real speech (Table 1). The paper's diagnosis (§2.3) is that speech is a sum of repeating waves with many periods, and nobody was checking those periods directly.

## How it works
**The generator** takes the spectrogram and stretches it 256 times, in four steps of 8, 8, 2 and 2, until there is one value per audio sample (§2.2, Figure 1, Appendix A). After each step, several filters of different widths look at the signal side by side and their results are combined. The paper calls this multi-receptive field fusion.

**Two kinds of judge** decide whether audio is real. This is the [[GAN vocoder]] recipe:
- **Multi-period** (new here): five judges. Each folds the audio into rows of 2, 3, 5, 7 or 11 samples and looks *down the columns only*, so it compares samples that are exactly one period apart (§2.3, Figure 2(b)).
- **Multi-scale** (from MelGAN): three judges that read the audio straight, at full rate and averaged down by 2 and by 4 (§2.3, Figure 2(a)).

**Three things train the generator** (§2.4): fool the judges, match the real spectrogram, and make the judges' *inner* reactions match those to real audio.

## Worked example
**Folding.** Take 12 samples that should repeat every 3, with one mistake:

`0 3 1 0 3 1 0 3 1 0 2 1`

Fold into rows of 3:

| | col 1 | col 2 | col 3 |
|---|---|---|---|
| row 1 | 0 | 3 | 1 |
| row 2 | 0 | 3 | 1 |
| row 3 | 0 | 3 | 1 |
| row 4 | 0 | **2** | 1 |

Down each column the values should not change. Column 2 reads 3, 3, 3, **2**: caught. In the flat line it was one number among twelve. (The page below is this table turned on its side, so columns become rows.)

**Scoring.** A judge gives real audio 0.9 and the generator's audio 0.2, where 1 means "real".
- Judge's loss: (0.9 − 1)² + 0.2² = 0.05. It is doing well.
- Generator's loss: (0.2 − 1)² = 0.64. It has work to do.

## The maths, symbol by symbol
$$\mathcal L_G = \mathcal L_{Adv} + \lambda_{fm}\,\mathcal L_{FM} + \lambda_{mel}\,\mathcal L_{Mel} \qquad (\text{Eq. 5})$$

- $\mathcal L_{Adv} = (D(G(s)) - 1)^2$: push the judge's score $D$ for made-up audio $G(s)$ towards 1. $s$ is the input spectrogram.
- $\mathcal L_{FM}$: at every layer inside the judge, the average gap between its reaction to the real clip and to the fake one. It says *where* the fake differs, not just that it does.
- $\mathcal L_{Mel} = \lVert \phi(x) - \phi(G(s)) \rVert_1$: turn both waves back into spectrograms ($\phi$) and compare them.
- $\lambda_{fm} = 2$ and $\lambda_{mel} = 45$ set the balance.

Remove $\mathcal L_{Mel}$ and the score falls from 4.10 to 3.25 (Table 2). Without that anchor the generator is graded only on being convincing, not on saying the right thing.

## See it move
```explainer
Multi-period discriminator
```

## Results that matter
| Model | Score | Size | Speed on a V100 GPU |
|---|---|---|---|
| Real recordings | 4.45 ± 0.06 | | |
| **HiFi-GAN V1** | **4.36 ± 0.07** | 13.92M | 167.86× real time |
| HiFi-GAN V2 | 4.23 | 0.92M | |
| HiFi-GAN V3 | 4.05 | 1.46M | 1,186.80× real time |
| WaveNet | 4.02 | | |
| MelGAN | 3.79 | | |

One speaker, LJSpeech (Table 1). On nine unseen speakers, V1 scored 3.77 against 3.79 for real speech (Table 3).

**Taking parts away** from V3, which starts at 4.10 (Table 2): without the multi-period judges 2.28, without the spectrogram loss 3.25, without the multi-scale judges 3.74, without the side-by-side filters 3.92.

## Nuances
- **The judges do the work.** Dropping the multi-period judges costs `4.10 − 2.28 = 1.82` points, ten times what the generator's own trick is worth (Table 2). Adding them to MelGAN lifts it from 2.88 to 3.35 (Table 2).
- **A later study agrees, and goes further.** In arXiv 2103.05236, six different generators trained with HiFi-GAN's judges showed no significant difference on three of four measures. If you only borrow one thing from this paper, borrow the judges.
- **The periods are not the voice's pitch.** They are 2 to 11 *samples*, so patterns of roughly `22050/11 = 2005` to `22050/2 = 11025` Hz. A low voice repeats every `22050 / 110 Hz = 200` samples. The judges reach that far only by stacking layers.
- **Primes are worth 0.20.** With 2, 4, 8, 16 and 32 in place of the primes the score is 3.90, not 4.10 (Table 2).
- **It needs fine-tuning after a text model.** Fed Tacotron 2's spectrograms, V1 scores 3.91. After training a little more on those imperfect spectrograms it reaches 4.18, against 4.23 for real speech (§4.4, Table 4). Plan for this step.
- **"Sum" in the paper, average in the code.** §2.2 says the filter results are summed. The official code divides by the number of filters. Copy the code if you load its weights.
- **The loss hears more than the input shows.** The input spectrogram stops at 8,000 Hz. The official config computes the *loss* over the full range (`fmax_for_loss: null`). I didn't find this in the paper.
- **Uneven baselines.** The LJSpeech rivals used released pretrained weights, not retrained ones (§3).

## Connections
- [[FastSpeech 2]]: writes the spectrograms this reads. Its own results are capped by a weaker vocoder.
- [[GAN vocoder]]: the family, and what each member changed.
- [[Mel spectrogram]]: the input, and the thing both papers must agree on.
- [[MelGAN]]: the paper this one builds on. Source of the multi-scale judges and the inner-reaction loss ([[Feature matching]]).
- **BigVGAN** (arXiv 2206.04658): keeps this generator's layout and the multi-period judges, swaps the multi-scale ones for judges that look at spectrograms, and aims at any voice or sound.
- **VITS** (arXiv 2106.06103): uses this generator and the multi-period judges inside one end-to-end model.

## What you could build
- [[Small TTS from two papers]]: with [[FastSpeech 2]], a complete voice.
- **A judge you can listen to:** train only the multi-period judges on real clips against slightly damaged ones, then plot which moments they distrust. It teaches you what each fold hears.

## Check yourself
> [!question]- Why may a period judge's filters look down columns but not across?
> Down a column the samples are exactly one period apart. Mixing columns would blend different points of the wave and hide the pattern the fold exposed.

> [!question]- Averaging audio before judging loses something folding keeps. What?
> Fast detail. A tone that repeats every 3 samples nearly cancels when averaged by fours. Folding only rearranges, so every sample survives.

> [!question]- Your vocoder is perfect on real spectrograms and buzzy on your text model's. What do you do?
> Fine-tune it on the text model's own output, paired with the real audio. It cost 0.27 points before and nearly vanished after (Table 4).

> [!question]- You have one day. Improve the generator or the judges?
> The judges. The ablation and the later study both point there.

## Reading guide
### Abstract
A vocoder turns a [[Mel spectrogram]] into sound. The best ones were slow and the fast ones sounded worse. This paper claims both speed and quality, and gives one reason: speech is made of repeating waves, so train a judge that checks repetition.

Keep the claims in mind. Table 1 backs "similar to human quality" for one speaker.

### 1 Introduction
**The setup:** text to spectrogram, then spectrogram to audio. This paper is only the second half.

**The rivals:** WaveNet writes one sample per step, so it is slow. WaveGlow writes all at once but needs a huge network. MelGAN is small and fast but sounds worse.

**The bet** is in the last long paragraph: small judges that each look at one period, and a generator that reads patterns of several lengths side by side.

### 2.1 Overview
One network draws the wave, two kinds of judge score it, and two extra losses keep training steady. The next three sections take them in that order.

### 2.2 Generator
The input has one column per 256 samples, so the generator must stretch it 256 times. It does so in steps (`8 × 8 × 2 × 2 = 256` for V1).

After each stretch, several filters of different widths read the signal in parallel and their results are added. Narrow ones catch fast detail, wide ones slow shape.

**Look at** Figure 1 from left to right: each panel zooms into part of the one before.

**Note:** no random noise goes in, so the same spectrogram always gives the same audio.

### 2.3 Discriminator
This is the heart of the paper.

**Multi-period judge:** cut the audio into rows of 2, 3, 5, 7 or 11 samples and stack them. Samples one period apart now sit in the same column. The filters slide down columns and never mix them, so a break in the pattern stands out.

**Multi-scale judge** (from [[MelGAN]]): reads the audio in order, at full rate and averaged down. It covers what runs across columns.

**Look at** Figure 2(b): the coloured dots show where each sample goes. Then try it yourself in the animation under this section.

```explainer
Multi-period discriminator
```

### 2.4 Training Loss Terms
Three goals for the generator, joined in Eq. 5:
- **Fool the judges** (Eq. 2): push their score for fake audio towards 1.
- **Match the spectrogram** (Eq. 3): turn the audio back into a mel and compare.
- **Feel the same inside** (Eq. 4): the judge's inner layers should react alike to real and fake.

The weights are 1, 2 and 45, but the terms have different sizes, so 45 doesn't mean "45 times as important".

The judges have one goal (Eq. 1): score real audio 1 and fake audio 0.

### 3 Experiments
Three sizes of one design: V1 is the best, V2 is V1 made thin, V3 is made shallow for speed.

**What to check in any comparison:** here every model hears the same test clips, and the listeners scored them fresh. But the LJSpeech rivals use weights their authors released, so training time and data handling may differ. On VCTK all were trained alike, which makes Table 3 the fairer test.

### 4.1 Audio Quality and Synthesis Speed
Read Table 1 by row pairs.
- V1 against real speech: 4.36 and 4.45, a gap of 0.09.
- V2 against WaveNet: better score with 0.92M parameters instead of 24.73M.
- V3 against MelGAN: better score and about twice as fast.

**A doubt:** the inputs are spectrograms of real recordings. That is the easy case. §4.4 gives the hard one.

### 4.2 Ablation Study
The most useful table in the paper. They remove one part at a time from V3 (4.10):
- multi-period judge gone: 2.28
- spectrogram loss gone: 3.25
- multi-scale judge gone: 3.74
- side-by-side filters gone: 3.92

So the judge matters far more than the generator's own trick. Adding it to MelGAN also helps, by 0.47. Periods of 2, 4, 8, 16 and 32 lose 0.20, because each one repeats what a smaller one already saw.

### 4.3 Generalization to Unseen Speakers
Nine voices were kept out of training. V1 scores 3.77 against 3.79 for the real recordings.

**Read it with care:** the real recordings themselves score only 3.79 here, against 4.45 on LJSpeech. With a lower ceiling, all systems bunch together. See [[Mean opinion score]].

### 4.4 End-to-End Speech Synthesis
The real-life test: spectrograms now come from Tacotron2, which makes mistakes. V1 falls to 3.91. After training a little longer on those imperfect spectrograms it recovers to 4.18.

**Look at** Figure 3. After fine-tuning the spectrogram error goes *up* and the sound gets *better*: the vocoder has learned to correct its input instead of copying it.

**If you build:** plan for this step. It is milestone 7 in [[Small TTS from two papers]].

### 5 Conclusion
Two things to take away. The judges decide quality. And since three very different generators trained with the same judges and settings, you can shrink the generator to fit your device without tuning everything again.

### A.1 Details of the Model Architecture
What you need to rebuild it. Table 5 lists widths and filter sizes for V1, V2 and V3. Figure 4(b) shows the period judge as layers: reshape, then five filters that only look down the columns.

### B.1 Periodic signal discrimination experiments
A clean test of the main idea. Most tones are labelled true and a few false, and the judge must learn which.

When only 0.1% are false, the multi-period judge still gets 85.33% right. The multi-scale one gets 50.42%, no better than a coin. Rare flaws are what a judge faces late in training.

### B.2 Frequency response analysis of input signals of discriminators
Why averaging hurts. Averaging is a blur: it wipes out fast wiggles before the judge sees them, so the generator is never told off for getting them wrong. Folding only rearranges, so nothing is lost.

**Look at** Figure 5(c): one signal learned with each judge. The averaged one is noisy.

### C.1 Details of architectural difference between RWD and MPD
A credit note. An earlier system, GAN-TTS, also reshaped audio for its judges. The difference: it mixes the reshaped columns and gives each its own weights. Here the columns stay apart and share weights.

## Words to know
- **Generator**: the network that makes the audio.
- **Discriminator** (sub-discriminator, MPD, MSD): the judge. A network that learns to tell real audio from made-up audio.
- **Raw waveform** (waveform): sound as a list of numbers, one air-pressure value per sample.
- **Transposed convolution**: a filter run backwards, so the output is longer than the input. Used to stretch a signal.
- **Residual block**: a few layers whose result is added to their input, so they only learn a correction.
- **Receptive field**: how much of the input one output value can see.
- **Dilation rate** (dilation): gaps between the points a filter looks at. More gap, wider view, same cost.
- **Kernel size** (kernel): how many neighbouring points a filter reads at once.
- **Phoneme**: one unit of speech sound, such as the AH in "hut".
- **Sinusoidal signal**: a smooth, regularly repeating wave. Any sound can be built by adding many of them.
- **Average pooling** (average-pooled): replace each small group of samples by its average. Shortens the signal and blurs fast detail.
- **Weight normalization**: rescales a layer's weights so that training runs at a steadier pace.
- **Spectral normalization**: limits how strongly a layer can amplify its input. Keeps a judge from becoming too sharp too soon.
- **LSGAN**: a GAN that scores with squared distance to 0 or 1. It keeps giving useful signals when the judge is winning.
- **L1 distance**: the average of the absolute differences.
- **Ablation study**: remove one part at a time to see what each is worth.
- **Fine-tuning** (fine-tuned): a short extra round of training on new data, starting from a finished model.
- **Real-time**: 1× real time means one second of audio takes one second to make.
- **Flow-based** (flow-based generative model): a model that turns noise into data through steps that can all be undone. Fast to sample, but large.
- **WaveNet**: a 2016 model that writes audio one sample at a time. Good and slow.
- **WaveGlow**: a flow-based vocoder. Writes everything at once, with 87.73M parameters.
- **MelGAN**: the small, fast GAN vocoder this paper builds on.
- **Tacotron2**: a model that turns text into a mel spectrogram, one frame at a time.
- **LJSpeech**: 13,100 clips of one English speaker, about 24 hours. The usual test bed for speech synthesis.
- **VCTK**: about 44 hours from 109 English speakers.
- **Teacher-forcing** (teacher-forcing mode): the model is fed the true previous frames, so its output lines up in time with the real recording.
- **Aliasing**: fast waves that look like slow ones once you keep too few samples.
- **Low-pass filtering**: letting slow changes through and removing fast ones.

## My take
