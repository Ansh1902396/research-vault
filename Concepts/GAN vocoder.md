---
type: concept
one_line: Turns a spectrogram into sound in one pass by playing against judges
topic: Speech synthesis
aliases:
- neural vocoder
- vocoder
- GAN
- generative adversarial network
- generative adversarial networks
---
> [!abstract] In one breath
> A vocoder turns a spectrogram into sound. A GAN vocoder learns to do it in one quick pass by playing against judges that try to tell its audio from real recordings.

## Intuition
The spectrogram is a score and the vocoder is the musician. Many performances fit the score. You can't mark one by its distance from the original recording, since a tiny shift in time looks like a huge error and sounds identical.

So use a listener. **Judges** (discriminators) learn to spot fakes, and the **generator** learns to fool them. Three signals usually work together: fool the judges, match the spectrogram, and make the judges react inside as they would to the real clip ([[Feature matching]]).

The interesting choice is **what each judge looks at**, because the generator only fixes flaws a judge can see.

| Judge | Sees | Good at |
|---|---|---|
| Multi-scale | the wave, plain and averaged down | broad shape |
| Multi-period | the wave folded every 2, 3, 5, 7, 11 samples | repeating patterns |
| Multi-resolution | spectrograms with several slice lengths | frequency detail, crispness |

## Worked example
A tone repeats every 3 samples. Average it in fours, as a stand-in for the multi-scale view, and 25% of it is left. Fold it every 3 and every row is flat, so one wrong sample stands out. You can try both here:

```explainer
Multi-period discriminator
```

## Where it breaks
- **Bad inputs.** Trained on real spectrograms, it buzzes on a text model's imperfect ones until you fine-tune it on those.
- **Mismatched settings.** See [[Mel spectrogram]].
- **Unstable training.** The spectrogram loss is what holds it steady. BigVGAN reports that its large models collapsed at the usual learning rate.
- **Sounds outside the training set.** Music and noisy rooms are harder than one clean speaker.

## Papers that use it
- [[MelGAN]]: the first to work well on raw audio without a teacher model. Brings the multi-scale judges and feature matching, and has no spectrogram loss.
- [[HiFi-GAN]]: adds the multi-period judges and a spectrogram loss.
- [[FastSpeech 2]] uses an earlier one, Parallel WaveGAN, and its "2s" variant builds one in.
- Not in the vault yet: a study that swaps the generators (2103.05236), where MelGAN's generator with HiFi-GAN's judges ties with HiFi-GAN's small one; BigVGAN (2206.04658); VITS (2106.06103).

## Related ideas
- [[One-to-many problem]]: why a distance loss alone gives muffled sound.
- [[Mel spectrogram]]: the input.
- [[Feature matching]]: the loss that reads the judges' inner layers.
- [[Receptive field]]: how far the generator and the judges can see.

## My take
