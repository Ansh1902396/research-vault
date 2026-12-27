---
type: concept
one_line: How much of the input one output value can see
topic: Foundations
aliases:
- receptive fields
- induced receptive field
- induced receptive fields
---
> [!abstract] In one breath
> An output of a convolutional network depends on a limited stretch of its input. That stretch is its receptive field. Anything outside it might as well not exist.

## Intuition
Read a page through a slot three letters wide and you can't follow a sentence. There are three ways to see more: a wider slot, more slots stacked, or a slot with gaps. Gaps (dilation) are the cheap one, because reach grows and the number of weights doesn't.

In audio this matters a lot. One cycle of a low voice at 110 Hz lasts about 200 samples, so a network that sees 30 can't know where in the cycle it is.

## Worked example
Each filter 3 wide adds 2 × its gap to the reach.

| Gaps | Reach | Coverage |
|---|---|---|
| 1, 1, 1 | 1 + 2 × 3 = 7 | the middle read 7 times, the edges once |
| 1, 2, 4 | 1 + 2 × 7 = 15 | uneven, 1 to 3 times |
| 1, 3, 9 | 1 + 2 × 13 = 27 | every point exactly once |
| 1, 4, 16 | 1 + 2 × 21 = 43 | 16 points never read |

Three filters 3 wide have 3 × 3 × 3 = 27 paths, so 27 is the most they can cover without holes.

## See it move
```explainer
Dilated residual stack
```

## Where it breaks
- **Reach is not use.** A network can see far and still lean on the nearest points.
- **Holes.** Gaps that grow faster than the filter is wide skip inputs.
- **Stretching changes the unit.** Right after a first 8× stretch in a 256× vocoder, one step is 32 samples, so the same stack covers far more time than it does at the end.
- **Padding fills in.** If the field is longer than the training clip, the network partly sees padding.

## Papers that use it
- [[MelGAN]]: gaps of 1, 3 and 9 after every stretch. Without the stacks its score fell from 3.09 to 2.60. A follow-up added a gap of 27 and gained 0.29 (arXiv 2005.05106, Table 3).
- [[HiFi-GAN]]: runs several reaches side by side and combines them.

## Related ideas
- [[GAN vocoder]]: both the generator and the judges are limited by it.
- [[Autoregressive and parallel]]: parallel models rely on shared inputs to make distant outputs agree.

## My take
