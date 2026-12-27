---
type: build
one_line: Your own voice model from FastSpeech 2 and HiFi-GAN
status: planned
papers:
- '[[FastSpeech 2]]'
- '[[HiFi-GAN]]'
---
> [!abstract] What you'll have at the end
> Type a sentence, hear it spoken, and turn its speed and pitch with two numbers. The code is yours; only the vocoder starts from released weights.

## What each paper gives
| Paper | You take | Where |
|---|---|---|
| [[FastSpeech 2]] | Encoder, length regulator, pitch predictor, decoder. Leave energy and the ten-curve pitch for later | §2.2, §2.3, Appendix A |
| [[HiFi-GAN]] | The generator with its released LJSpeech weights, then its judges and losses for fine-tuning | §2.2 to §2.4, §4.4 |
| FastPitch, arXiv 2006.06873 | One pitch value per sound, a simpler first version | §2.2 |

## Where they join
The [[Mel spectrogram]] is the only thing that passes between them, and the papers don't agree on it.

| Setting | FastSpeech 2, after Tacotron 2 | HiFi-GAN's code |
|---|---|---|
| Sample rate, slice, step | 22,050, 1,024, 256 | the same |
| Bands | 80 | 80 |
| Range | 125 to 7,600 Hz | 0 to 8,000 Hz |
| Floor before the log | 0.01 | 0.00001 |

**Use HiFi-GAN's column.** The other choice would mean training a vocoder from scratch. Also copy its padding: reflect-pad by (1024 − 256) / 2 = 384 on each side, then no centring.

```explainer
Joining FastSpeech 2 and HiFi-GAN
```

## Milestones
Each one ends with a passing test and something to see or hear.

1. [ ] **Same mel.** Your mel of a clip matches HiFi-GAN's own function to within 0.001. *Hear:* your mel through the released vocoder sounds like the clip.
2. [ ] **Length regulator.** `[5, 8, 7, 15]` turns `(4, 256)` into `(35, 256)`, also in a padded batch. *See:* the frame counts in the explainer above.
3. [ ] **Lengths from the aligner.** For every clip, the Montreal Forced Aligner's lengths add up to exactly the number of mel frames. *See:* sound boundaries drawn on a spectrogram.
4. [ ] **Learn one clip by heart.** With true lengths and pitch, the error on a single clip falls close to zero. *Hear:* that clip.
5. [ ] **Train on LJSpeech.** Save a held-out sentence every few thousand steps. *Hear:* it getting clearer.
6. [ ] **Let go of the truth.** Use predicted lengths and pitch. *Hear:* ×0.8 speed and ×1.3 pitch.
7. [ ] **Fine-tune the vocoder** on your model's own spectrograms, made with the true lengths so they line up with the audio. *Hear:* the buzz go. HiFi-GAN gained 0.27 here (Table 4).

## What could go wrong
| You notice | Likely cause | Try |
|---|---|---|
| Muffled or shifted voice at milestone 1 | A mel setting differs | Compare range, floor and padding first |
| One frame too many or too few | Rounding aligner times to frames | Round the *boundaries*, then subtract |
| Buzz only on generated speech | The vocoder has never seen blurry mels | Milestone 7 |
| Flat, bored voice | The pitch predictor is averaging, the [[One-to-many problem]] | Check the spread of predicted pitch against real, then add the ten curves |
| Training takes days | No fast GPU | FastSpeech 2 took 17.02 hours on a V100 (Table 2). Use a smaller model or a rented GPU for milestone 5 only |

## Start it
Open an empty folder in Claude Code and send:

> Read the build note "Small TTS from two papers" with the research tools. We're at milestone 1. Write the failing test that compares my mel with HiFi-GAN's, then coach me to make it pass. Don't write the solution.

## My take
