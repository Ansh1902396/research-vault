---
type: concept
one_line: Let requests join and leave the batch after every token, not after every batch
topic: Language models
aliases:
- iteration-level scheduling
- iteration-level batching
- fine-grained batching
- in-flight batching
---
> [!abstract] In one breath
> A GPU is efficient only when it works on many requests together. Continuous batching rebuilds that group after every generated token: finished requests leave, waiting ones join. Nobody waits for the longest answer in the group.

## Intuition
An old-style batch is a tour bus: it leaves when full and everyone stays until the last stop. Continuous batching is a city bus: people get on and off at every stop, and the seats stay full.

It works because a language model writes one token per step for every request. The end of each step is a natural stop at which the group can change.

## Worked example
Two seats. Requests A, B and C need 2, 6 and 4 steps.

| Way | Steps | Seats used |
|---|---|---|
| Whole batches | A and B run 6 steps, then C runs 4: `6 + 4 = 10` | `12 of 20` = 60% |
| Continuous | A leaves after step 2, C takes its seat for steps 3 to 6, B ends at 6: `6` | `12 of 12` = 100% |

The work is the same, 12 tokens. The gain is the empty seat that C no longer waits for.

## Where it breaks
- **Memory.** A free seat is no use if the newcomer's [[KV cache]] doesn't fit. Requests now arrive and leave at any time, so memory gets cut up faster.
- **Stalls.** Reading a newcomer's long prompt can hold up everyone already writing. Sarathi-Serve ([arXiv:2403.02310](https://arxiv.org/abs/2403.02310), §1) reports pauses of several seconds in vLLM and splits long prompts into chunks.
- **Light load.** With few requests there is nobody to fill the seat.

## Papers that use it
- [[Efficient Memory Management for Large Language Model Serving with PagedAttention]]: takes the idea from Orca (§2.3) and removes the memory limit that kept its batches small.

## Related ideas
- [[KV cache]]: what each seat costs.
- [[Autoregressive and parallel]]: one token per step is what creates the stops.

## My take
