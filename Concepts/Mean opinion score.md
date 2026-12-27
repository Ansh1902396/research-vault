---
type: concept
one_line: The average of many listeners' ratings from 1 to 5
topic: Speech synthesis
aliases:
- MOS
- MOS score
- MOS test
- mean opinion scores
---
> [!abstract] In one breath
> Play clips to people, let them rate each from 1 (bad) to 5 (excellent), and average. It is the main yardstick for speech, and it only makes sense inside the test that produced it.

## Intuition
No formula hears like a person, so speech papers ask people. The average is the score. The ± after it is the 95% confidence interval: how much the average might move with other listeners and clips.

It works like a film rating. A 4.1 on one site and a 3.8 on another say little about which film is better, because the crowds differ. Two films rated by the same crowd on the same night can be compared.

## Worked example
Five people rate a clip 4, 5, 4, 3 and 4.
- **Average:** 20 / 5 = 4.0
- **Spread** (standard deviation): 0.71
- **Interval:** 1.96 × 0.71 / √5 = 0.62, so 4.0 ± 0.62. Nearly useless.

With 500 ratings of the same spread: 1.96 × 0.71 / √500 = 0.06. That is the ± you see in papers. **Halving it takes four times as many ratings.**

```python
import numpy as np
r = np.array([4, 5, 4, 3, 4])
print(r.mean(), 1.96 * r.std(ddof=1) / len(r) ** .5)   # 4.0 0.6198...
```

## Where it breaks
- **Never compare across papers, or even across tables.** Real recordings from the same LJSpeech dataset score 4.30 in [[FastSpeech 2]] (Table 1), and 4.45 and 4.57 in [[HiFi-GAN]] (Tables 1 and 2). The recordings are equally real. The listeners and the company they were heard in changed.
- **One model, many scores.** MelGAN gets 3.61 in its own paper ([[MelGAN]], Table 3), and 3.79 and 2.88 in [[HiFi-GAN]] (Tables 1 and 2). Training differed too, so none of these is "the" score.
- **Look at the real recording's score first.** It is the ceiling of that test. A system at 3.77 is poor under a ceiling of 4.45 and excellent under 3.79.
- **Close scores with touching intervals are weak evidence.** A side-by-side test (CMOS), where people hear both versions, picks up smaller differences.
- **It is one number for many things:** noise, robotic tone and wrong stress all lower it, and it doesn't say which.

## Papers that use it
- [[FastSpeech 2]]: 20 native speakers, for its main result. It switches to side-by-side tests (CMOS) for the ablations.
- [[HiFi-GAN]]: crowd workers on Amazon Mechanical Turk, for all four of its result tables.
- [[MelGAN]]: 200 crowd workers, 15 clips each. Two of its six ablations overlap with the full model.

## Related ideas
- [[One-to-many problem]]: why no simple distance to the real recording can replace listeners.
- [[GAN vocoder]]: its judges are, in a way, an automatic listener.

## My take
