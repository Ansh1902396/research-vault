---
type: concept
one_line: Writing one piece at a time, or everything at once
topic: Foundations
aliases:
- autoregressive
- non-autoregressive
- autoregressive model
- autoregressive models
---
> [!abstract] In one breath
> An autoregressive model writes one step at a time and looks at what it wrote before. A parallel one writes everything in a single pass. The first is slow and stays consistent. The second is fast and has to be told, or taught, how the pieces agree.

## Intuition
Think of writing a sentence word by word, or having thirty people each write one word at the same moment. The thirty finish at once, but unless they agreed on the sentence first, the words won't fit together.

Autoregressive models never face that. Each step sees the last one, so if the voice starts high it stays high. Parallel models need the agreement up front. There are two ways to supply it:
- **Tell them more.** Give each output its length, pitch and loudness, so there is little left to disagree on.
- **Judge the whole.** Let a second network reject results whose pieces don't fit.

## Worked example
One second of audio at 22,050 samples, with speeds from [[HiFi-GAN]]'s Table 1 (one V100 GPU).

| Model | Way of writing | Samples per second | Time for one second of audio |
|---|---|---|---|
| WaveNet | one at a time | 70 | 22,050 / 70 = 315 s |
| HiFi-GAN V1 | all at once | 3,701,000 | 22,050 / 3,701,000 = 0.006 s |

More than five minutes against six thousandths of a second. The GPU is the same. WaveNet can use only a sliver of it, since every sample waits for the one before.

## Where it breaks
- **Autoregressive: errors pile up.** One bad step feeds the next. In speech this shows up as skipped or repeated words ([[FastSpeech 2]], §1).
- **Autoregressive: training and use differ.** In training it sees the true past, later only its own.
- **Autoregressive: the past takes up memory.** A language model keeps a [[KV cache]] for every token so far, and that limits how many requests a GPU can serve together ([[Efficient Memory Management for Large Language Model Serving with PagedAttention]], §3).
- **Parallel: averaging.** If several outputs are right and nothing picks one, it blends them. That is the [[One-to-many problem]].
- **Parallel: the length must be known first.** You can't write everything at once without knowing how much there is.

## Papers that use it
- [[FastSpeech 2]]: goes parallel for text to spectrogram, and takes the "tell them more" way.
- [[HiFi-GAN]]: goes parallel for spectrogram to audio, and takes the "judge the whole" way.
- [[MelGAN]]: takes the same way a year earlier, and also gives distant outputs many shared inputs (see [[Receptive field]]). It swaps slow decoders for a parallel one in two music systems (§3.3, §3.4).
- [[Efficient Memory Management for Large Language Model Serving with PagedAttention]]: stays autoregressive, and wins speed by running many requests side by side ([[Continuous batching]]).

## Related ideas
- [[One-to-many problem]]: the price of writing in parallel.
- [[GAN vocoder]]: the judge that makes parallel audio work.
- [[KV cache]]: what writing one token at a time has to remember.

## My take
