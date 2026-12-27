---
type: concept
one_line: What a language model stores about every past token so it need not recompute it
topic: Language models
aliases:
- key-value cache
- KV caches
- KV cache memory
- token states
---
> [!abstract] In one breath
> To write the next word, a language model looks back at every earlier one. It keeps two vectors per earlier token, a key and a value, in each layer. That store is the KV cache. It saves a lot of compute and costs a lot of memory.

## Intuition
Think of taking notes while reading a long letter. Without notes, you would reread the whole letter before writing each word of your reply. With notes, you read each line once and glance back.

In attention, the new token sends out a **query**. It is compared with every past token's **key** to decide how much each matters, and the matching **values** are averaged. Past keys and values never change, so they are computed once and kept.

Two properties make it awkward to store:
- It grows by one token per step, and nobody knows when it will stop.
- It depends on everything before it. The same word at another position, or after another beginning, has a different entry. So two requests can share entries only for an identical beginning.

## Worked example
OPT-13B, from §3 of [[Efficient Memory Management for Large Language Model Serving with PagedAttention]]:

- One token: `2 vectors × 5120 numbers × 40 layers × 2 bytes = 819,200 bytes`, or 800 KB.
- One request at the 2048-token limit: `819,200 × 2048 = 1.68 billion bytes`, about 1.6 GB.
- With 12 GB left after the weights on a 40 GB card, that is only seven full-length requests.

## See it move
```explainer
Paged KV cache
```

## Where it breaks
- **Memory runs out before compute does.** The number of requests served together is then set by the cache, not by the GPU's speed.
- **Reserving for the worst case wastes most of it.** Paging hands memory out in small blocks instead.
- **Long inputs.** The size grows in step with length, times the number of requests.
- **Models differ.** Models that share keys and values between attention heads store much less per token than OPT, so redo the sum for yours.

## Papers that use it
- [[Efficient Memory Management for Large Language Model Serving with PagedAttention]]: stores it in fixed-size blocks, so memory is taken only when needed and identical beginnings are stored once.

## Related ideas
- [[Autoregressive and parallel]]: writing one token at a time is why the cache exists.
- [[Continuous batching]]: the cache decides how many requests can join the batch.

## My take
