---
type: concept
one_line: Why models give the average when an input has many right answers
topic: Foundations
aliases:
- one-to-many mapping
- oversmoothing
- regression to the mean
- one-to-many mapping problem
- one-to-many
---
> [!abstract] In one breath
> When one input has many right answers, a model trained to be close to all of them gives the average, and the average is often wrong. Flat voices and blurry pictures come from here.

## Intuition
Ask a hundred people to say "really?" and you get a hundred melodies. Average them and you get a flat mumble that nobody said.

A model trained with a plain distance loss does that averaging, because the middle is the safest guess. There are four ways out:

1. **Supply what's missing.** Give the model the pitch and length, so only one answer is left. [[FastSpeech 2]] does this.
2. **Go one step at a time.** Each choice narrows the next. Tacotron 2 and language models do this. It is slower.
3. **Judge instead of measure.** Ask "does it look real?" rather than "is it close?". Then picking one good answer is fine. [[HiFi-GAN]] and [[MelGAN]] do this.
4. **Model the whole spread.** Diffusion, flows and VAEs learn all the answers and draw one.

## Worked example
A word is said at 100 Hz half the time and at 200 Hz the other half. The model must give one number.

| Guess | Squared error | Did anyone say it? |
|---|---|---|
| 100 | (0² + 100²) / 2 = 5,000 | yes |
| **150** | (50² + 50²) / 2 = **2,500** | **no** |
| 200 | (100² + 0²) / 2 = 5,000 | yes |

The loss prefers the one answer nobody gave.

## Where it breaks
- Supplying the missing facts only moves the problem: something still has to *predict* them, and that predictor averages too. FastSpeech 2 meets this with pitch and answers by splitting the curve into simpler ones.
- Judging can drop answers. A GAN may always choose the same melody.
- When the input really does decide the output, none of this is needed.

## Papers that use it
- [[FastSpeech 2]] (§2.1) names it as the reason for the whole design.
- [[HiFi-GAN]]: many waves fit one spectrogram. It uses judges plus a spectrogram loss that keeps it honest.
- [[MelGAN]]: tested both sides. Adding a plain distance loss on the wave cut its score from 3.09 to 2.59 (Table 2). Feeding in random noise, so that it *could* give different answers, made little audible difference (§2.1): one good answer is enough when the input says this much.

## Related ideas
- [[Mel spectrogram]]
- [[GAN vocoder]]
- [[Feature matching]]: a distance that doesn't punish every other right answer as hard.

## My take
