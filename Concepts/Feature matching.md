---
type: concept
one_line: Compare two signals by a judge's inner reactions, not point by point
topic: Foundations
aliases:
- feature matching loss
- feature matching objective
- feature-matching loss
- feature-matching
---
> [!abstract] In one breath
> Play the real clip and the generated clip to the same judge, and compare what happens inside it, layer by layer. The generator learns to cause the same reactions, which is a kinder and more useful target than copying the wave.

## Intuition
A teacher who only says "fake" gives you little to work with. One who says "the breath sounds wrong, the pitch is fine" gives you a direction. A judge's inner layers hold that kind of detail.

Comparing waves directly is harsh in the wrong way: a tiny shift in time is inaudible and yet looks like a large error. The judge's layers respond to patterns, so they can be more forgiving of that. How forgiving depends on what the judge has learned.

It also ties the output to the right recording. A judge that never sees the input only asks "is this real speech?".

## Worked example
One layer gives `[1, 0, 2]` on the real clip and `[0.5, 0, 1]` on the generated one.

`(|1 − 0.5| + |0 − 0| + |2 − 1|) / 3 = 0.5`

Do this for every layer of every judge, add up, and multiply by a weight.

```python
loss = 0
for real_layers, fake_layers in zip(judges_on_real, judges_on_fake):
    for r, f in zip(real_layers[:-1], fake_layers[:-1]):   # skip the final score
        loss = loss + (f - r.detach()).abs().mean()        # the real side is a fixed target
```

## Where it breaks
- **It needs pairs.** Every generated clip must have its real counterpart ([[MelGAN]], §4).
- **The ruler keeps changing.** The judge is still learning, so the same clip gives a different loss tomorrow. You can't read progress from it.
- **Weights don't transfer between codebases.** MelGAN's paper says 10, but its code averages over judges and scales by layers, which makes about 2.67 per layer.
- **It can be replaced.** Multi-band MelGAN (arXiv 2005.05106) swapped it for a loss on spectrograms. The score stayed level and training got shorter.

## Papers that use it
- [[MelGAN]]: its only link to the real recording. It never tests removing it.
- [[HiFi-GAN]]: keeps it with a weight of 2, next to a spectrogram loss with a weight of 45.

## Related ideas
- [[GAN vocoder]]: the judges it listens to.
- [[One-to-many problem]]: why a direct distance on the wave goes wrong.

## My take
