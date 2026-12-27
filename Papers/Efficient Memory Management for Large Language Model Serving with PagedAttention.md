---
type: paper
title: Efficient Memory Management for Large Language Model Serving with PagedAttention
aliases:
- PagedAttention
- vLLM
arxiv: '2309.06180'
url: https://arxiv.org/abs/2309.06180
authors:
- Woosuk Kwon
- Zhuohan Li
- Siyuan Zhuang
- Ying Sheng
- Lianmin Zheng
- Cody Hao Yu
- Joseph E. Gonzalez
- Hao Zhang
- Ion Stoica
year: 2023
venue: SOSP 2023
one_line: Serve more language model requests per GPU by storing their memory in small blocks
topic: Language models
status: explained
added: 2026-12-27
concepts:
- '[[KV cache]]'
- '[[Continuous batching]]'
- '[[Autoregressive and parallel]]'
pdf: '[[2309.06180.pdf]]'
---
> [!abstract] In one breath
> A language model keeps notes on every token it has seen, and those notes fill the GPU. Older servers reserved room for the longest possible answer, so most of the room sat empty. This paper hands out memory in small blocks as tokens arrive, the way an operating system hands out pages, so about twice as many requests fit at once.

## The problem
A GPU is cheap per request only when it serves many requests together. Each request brings a [[KV cache]]: two stored vectors per past token, per layer. For OPT-13B that is 800 KB per token, up to 1.6 GB per request (§3).

Attention code expected each request's cache in one unbroken stretch of memory. Nobody knows how long an answer will be, so servers reserved the maximum, such as 2048 tokens. That wastes memory in three ways (§3.1, Figure 3):
- **Reserved:** slots that will be used later, but block others now.
- **Internal fragmentation:** slots reserved and never used, because the answer ended early.
- **External fragmentation:** gaps between stretches of different sizes.

In the authors' measurements only 20.4% to 38.2% of the cache memory held real tokens (Figure 2). [[Continuous batching]] had already fixed the waiting. Memory was the next limit.

## How it works
1. **Cut the memory into equal blocks.** Each holds the keys and values of a fixed number of tokens, 16 by default (§4.2, §7.2). Equal blocks leave no odd gaps.
2. **Keep a block table per request.** It says which physical block holds the request's first 16 tokens, its next 16, and so on, and how full each is (§4.2, Figure 6).
3. **Take a block only when a token needs it.** A request wastes less than one block (§4.3).
4. **Teach attention to read scattered blocks.** This is PagedAttention: go through the table, score each block, add up (§4.1, Figure 5). It needs custom GPU code (§5.1).
5. **Share blocks.** Two answers to one prompt point at the same prompt blocks. A counter tracks how many use each. When one writes into a shared block, it gets its own copy first: **copy-on-write** (§4.4, Figure 8).
6. **Evict when memory runs out.** The latest arrival loses all its blocks at once. They return by **swapping** (copied to CPU memory and back) or **recomputation** (run its tokens again as one prompt) (§4.5).
7. **Plan centrally.** One scheduler owns the tables and sends them to every GPU at each step (§4.6).

## Worked example
**One request**, blocks of 4, as in Figure 6:

| Moment | Tokens stored | Blocks held | Empty slots |
|---|---|---|---|
| Prompt read | 7 | 2 (physical 7 and 1) | `2 × 4 − 7 = 1` |
| First token written | 8 | 2 | `0` |
| Second token written | 9 | 3 (adds physical 3) | `3 × 4 − 9 = 3` |

Reserving 2048 slots would have left `2048 − 9 = 2039` empty.

**A whole GPU**, OPT-13B on a 40 GB A100:
- Bytes per token: `2 × 5120 × 40 × 2 = 819,200`
- Slots in 12 GB (counted as GiB): `12 × 1,073,741,824 / 819,200 = 15,728`, matching the 15.7K in Table 1.
- **Reserve 2048 each:** `15,728 / 2048 = 7.7`, so 7 requests. Figure 13a reports 7.00 for Orca (Max).
- **Blocks of 16:** there are `15,728 / 16 = 983` blocks. An average finished ShareGPT request has `161.31 + 337.99 = 499.3` tokens (Figure 11), or `32` blocks. So `983 / 32 = 30.7`, about 30 requests. Figure 13a reports 30.42 for vLLM.

The second match is partly luck: running requests are not finished yet, and long ones stay longer.

## The maths, symbol by symbol
**Size of the cache**

$$ \text{bytes per token} = 2 \cdot H \cdot L \cdot b $$

- $2$: one key and one value.
- $H$: hidden size, 5120 numbers for OPT-13B.
- $L$: layers, 40. Leave it out and you are 40 times too low.
- $b$: bytes per number, 2 for FP16.

**Attention over blocks** (Eq. 4, tidied)

$$ o_i = \frac{\sum_{j} V_j \, \exp(q_i^\top K_j / \sqrt{d})^\top}{\sum_{t} \exp(q_i^\top K_t / \sqrt{d}) \, \mathbf{1}} $$

- $q_i$: the query of the current token, $d$ numbers.
- $K_j, V_j$: the keys and values in block $j$, each $d \times B$, where $B$ is tokens per block.
- $\exp$: applied to each of the $B$ scores separately.
- $\mathbf{1}$: a column of ones. It adds up a block's scores.
- $\sqrt{d}$: keeps scores from growing with vector size. Without it, one token would take nearly all the weight.

Only sums cross block borders, and a sum doesn't care where its parts are stored. Say four tokens have exponentiated scores 1, 2, 4, 3 and values 10, 20, 30, 40, in two blocks:
- Block 1: scores `1 + 2 = 3`, weighted values `10 + 40 = 50`
- Block 2: scores `4 + 3 = 7`, weighted values `120 + 120 = 240`
- Output: `(50 + 240) / (3 + 7) = 29`, the same as with one unbroken stretch.

So the answer is unchanged by design. The gain is only in memory.

## See it move
```explainer
Paged KV cache
```

## Results that matter
| Result | Compared with | Where |
|---|---|---|
| 96.3% of cache memory holds real tokens | 20.4% to 38.2% in three Orca versions | Figure 2 |
| 30.42 requests in a batch, ShareGPT | 13.62 Orca (Oracle), 7.00 Orca (Max) | Figure 13a |
| 1.7× to 2.7× the request rate, ShareGPT | Orca (Oracle), which knows answer lengths ahead | §6.2 |
| 2.7× to 8× the request rate, ShareGPT | Orca (Max) | §6.2 |
| 3.58× the throughput with a shared 341-token prefix | Orca (Oracle) | §6.4, Figure 16b |
| 37.6% to 55.2% of memory saved by sharing in beam search | the same blocks unshared, Alpaca | §6.3, Figure 15b |

## Nuances
- **Attention itself gets slower.** The paged kernel takes 20 to 26% longer than FasterTransformer's (§7.1, Figure 18a). The system wins because more requests fit, not because any step is faster.
- **So it helps only when memory is the limit.** With OPT-175B on short Alpaca requests there was memory to spare, and vLLM's curve nearly meets Orca (Oracle)'s (§6.2, Figure 12f). The authors say paging could even hurt where compute is the limit (§8).
- **"2-4×" is a middle value.** Against Orca (Oracle), the gain on OPT-13B with Alpaca is 1.3× (§6.3). Against FasterTransformer it is up to 22×, but that baseline also lacks per-token scheduling (§6.2), so paging doesn't earn all of it.
- **Orca is the authors' own copy.** The original wasn't public, and they assumed its allocator (§6.1). Oracle is a generous version, Max a harsh one.
- **The batch counts come from an overloaded test.** Figure 13 uses 2 and 30 requests per second. In Figure 12a and 12d the Orca curves have already shot up before those rates, and vLLM's is at its edge.
- **Sharing one prompt saves little if prompts are short.** Parallel sampling saved 6.1 to 9.8% on Alpaca, against 37.6 to 55.2% for beam search (§6.3).
- **Two slips in the text.** §7.3 says recomputation is "never higher than 20% of swapping's latency". Figure 19a shows it far above that, so I think they mean at most 20% *more*. And Eq. 4 prints the $\mathbf{1}$ inside the exponential. Read literally that multiplies the scores of a block instead of adding them.
- **What it doesn't measure.** The metric is average latency per output token (§6.1). There is no tail latency and no time to first token, which chat users notice.
- **Chat history is thrown away between turns** (§6.5). The shared prefixes tested were set up in advance (§4.4).

**What later work found**
- vAttention ([arXiv:2405.04437](https://arxiv.org/abs/2405.04437)) keeps memory unbroken from the program's view and lets the GPU's own page tables do the scattering. Ordinary attention code then works. It reports up to 1.23× the throughput of paged kernels, on long prompts. For writing tokens it only ties with the best paged kernel (§7.2, §7.3 there). So the lasting idea is allocating on demand; the custom kernel is one way to get it.
- SGLang ([arXiv:2312.07104](https://arxiv.org/abs/2312.07104)) finds shared beginnings automatically and keeps them in a tree. Its authors describe vLLM's reuse as covering simple cases such as system prompts (§7 there).
- Sarathi-Serve ([arXiv:2403.02310](https://arxiv.org/abs/2403.02310)) shows vLLM pausing for seconds when long prompts arrive, and splits those prompts up. It reports 2.6× the serving capacity on Mistral-7B.

I read the evaluation of vAttention, and only the passages about vLLM in the other two. All three tested vLLM versions that have since changed.

## Connections
**In the vault**
- [[Autoregressive and parallel]]: this paper lives with the slow side of that choice. It can't make one answer faster, so it runs many side by side.
- [[FastSpeech 2]] and [[HiFi-GAN]] take the other way out and write everything at once, so they need no [[KV cache]]. The link is a contrast: neither has the problem solved here.
- [[Continuous batching]] and [[KV cache]]: the two ideas this paper joins.

**On arXiv**
- Orca (OSDI 2022, not on arXiv): the source of per-token scheduling, and the main baseline. The two fit together (§9).
- [FlashAttention](https://arxiv.org/abs/2205.14135): makes attention cheaper by reading memory in a better order. vAttention's speed comes from being able to use such kernels unchanged.
- vAttention, SGLang and Sarathi-Serve: see above. They rework the layout, the sharing and the scheduling.

## What you could build
- **A block manager in about 150 lines of Python, no GPU.** Write `fork`, `append` and `free` (§5.2) with a free list, a block table and reference counts. Replay request lengths drawn to match Figure 11 and plot wasted slots against block size. Check it against the worked example above.
- **Automatic prefix sharing on top.** Give each full block a hash of its tokens and everything before them, and look it up before allocating. This adds the idea from SGLang. Measure how many prompt tokens you skip on a chat log.

## Check yourself
> [!question]- Attention got 20 to 26% slower. Why does the server get faster?
> Memory limited how many requests ran together. Paging fits about twice as many as even Orca (Oracle), and that outweighs a slower attention step, which is only part of the model's work.

> [!question]- A request has 35 tokens and blocks hold 16. How many blocks does it hold, and how many slots are empty?
> `35 / 16` rounds up to 3 blocks, or 48 slots. `48 − 35 = 13` are empty, always fewer than one block.

> [!question]- Two answers share a prompt whose last block is half full. What happens when each writes its first token?
> The first writer sees that two use the block, so it copies the block and writes into the copy. The counter drops to 1. The second then writes into the original, with no copy.

> [!question]- Why evict all of a request's blocks instead of a few?
> Every step reads all of the request's past tokens. With one block missing it can't continue, so the rest would only take up room.

> [!question]- When would you expect no gain from paging?
> When compute is the limit: plenty of memory and short requests, as with OPT-175B on Alpaca, or tasks whose sizes are known ahead, such as training.

## Reading guide
### Abstract
The claim to test is "2-4×" throughput at the same latency. It is a summary across several models, workloads and baselines, so keep asking: against which one? **Look at** the last lines, which say where the gain grows: longer sequences, larger models, more complex decoding. All three mean more memory pressure. That is the whole paper in one hint.

### 1 Introduction
Start with Figure 2, the best picture in the paper. Green is memory doing its job. Even Orca (Oracle), which is told each answer's length ahead, reaches only 38.2%, because it still reserves everything at the start. **The analogy to keep:** blocks are pages, tokens are bytes, requests are processes. Figure 1 shows why this matters: weights take a fixed share, so the [[KV cache]] is the part you can manage.

### 2.1 Transformer-Based Large Language Models
A quick recap of attention. If you know it, take one thing from Eq. 3: the output is a weighted sum over all earlier tokens. Sums can be done in pieces, and §4.1 depends on that. When the text here says Eq. 4, it seems to mean Eq. 3.

### 2.2 LLM Service & Autoregressive Generation
Two phases with opposite characters. Reading the prompt is parallel and keeps the GPU busy. Writing the answer goes one token at a time and mostly waits on memory. **Remember** the note that a token's cache depends on everything before it. That is why only identical beginnings can be shared, never a matching middle. See [[Autoregressive and parallel]].

### 2.3 Batching Techniques for LLMs
This is Orca's contribution, not this paper's: rebuild the batch after every token. See [[Continuous batching]]. It matters because it moves the limit. Once no request waits for a slow neighbour, the only thing keeping the batch small is memory.

### 3 Memory Challenges in LLM Serving
Do the sum in the first paragraph yourself; it is the most useful line in the section. 800 KB per token means a short chat costs hundreds of megabytes. **If you build** with a newer model, redo it: many share keys and values between attention heads and need far less.

### 3.1 Memory Management in Existing Systems
Use Figure 3 to separate the three kinds of waste. Reserved slots will be used, only later. Internal fragmentation is never used, but you learn that at the end. External fragmentation is the gaps between stretches. **A doubt:** "existing systems" here means the authors' own version of Orca, with an allocator they assumed (§6.1).

### 4 Method
Figure 4 is the map. One scheduler decides everything, and the GPU workers do as they are told. The parts below it, the CPU and GPU block allocators, are plain bookkeeping in Python. The only unusual GPU code is the attention kernel.

### 4.1 PagedAttention
Eq. 4 looks heavier than it is. It is Eq. 3 with the sum cut into blocks, and the result is identical. **A doubt:** the printed bottom line has the column of ones inside the exponential. It should be outside, adding up the scores after they are exponentiated. The footnote is practical: every layer and head has its own blocks, with no speed cost.

### 4.2 KV Cache Manager
The central idea: separate where a token *is in the sequence* from where it *is in memory*. The block table joins the two. Note that vLLM takes its whole pool from the GPU once, at the start, and then divides it itself. So this is paging done by the program, not by the hardware. vAttention later questions exactly that choice.

### 4.3 Decoding with PagedAttention and vLLM
Follow the three circled numbers through Figure 6 with a finger on the block table. Step 3 is the one that matters: a new block is taken only because the last one is full. **Look at** the claim that waste stays within one block per request. With blocks of 16 and answers of hundreds of tokens, that gives the 96.3% in Figure 2.

```explainer
Paged KV cache
```

### 4.4 Application to Other Decoding Scenarios
The block table brings a second benefit: two requests can point at the same block. Read Figure 8 slowly, since copy-on-write is easy to get backwards. The *first* writer gets the copy, and the second keeps the original. In Figure 9, count which blocks are freed. **A doubt:** shared prefixes are set up in advance by the provider here. Finding them automatically came later, with SGLang.

### 4.5 Scheduling and Preemption
Nothing is reserved, so memory can run out in the middle of an answer. This section is the price of §4.3. The rule is simple: last in, first out of memory, and all of its blocks at once. **The neat part** is recomputation. The tokens already written become part of the prompt, so many slow steps are redone as one fast one. An operating system can't do that with a lost page.

### 4.6 Distributed Execution
Less complicated than it sounds. When a model is split across GPUs, every GPU sees the same tokens and holds different attention heads. So one block table fits them all, and the scheduler sends it with each step. **If you build,** note the cost: tables are prepared on the CPU for every token. vAttention later measured that as a real delay.

### 5 Implementation
Table 1 explains later results. The 66B setup has only 9.7K slots across four GPUs, so it is starved of memory. The 175B setup has 60.1K, so it is not. Keep both in mind for Figure 12b and 12f.

### 5.1 Kernel-level Optimization
Three pieces of GPU code, each merging small operations to avoid launching many tiny ones. This is the hidden cost of the approach: every new, faster attention kernel has to be rewritten to read blocks. vAttention found vLLM's kernel up to 2.8× slower than a newer one for this reason.

### 5.2 Supporting Various Decoding Algorithms
A small interface worth copying: `fork`, `append`, `free`. Parallel sampling is a fork followed by appends. Beam search is repeated forks and frees. **If you build** only one thing from this paper, build these three functions with reference counts.

### 6.1 Experimental Setup
Read this before any plot. Oracle knows the answer lengths, Pow2 over-reserves by up to double, and Max always reserves 2048. Oracle is the honest rival, since it is the best a reserving system could do. **A doubt:** arrival times are simulated, and the metric is an average, so rare long pauses don't show.

### 6.2 Basic Sampling
In Figure 12, look at where each curve shoots up; the further right, the better. Then compare 12b with 12f. In 12b memory is scarce and vLLM is far ahead. In 12f memory is plentiful and it nearly meets Orca (Oracle). **A doubt:** Figure 13 is measured at rates the Orca versions can't sustain.

### 6.3 Parallel Sampling and Beam Search
Figure 15 separates sharing from paging. Parallel sampling shares only the prompt, and Alpaca prompts are about 19 tokens, so it saves under 10%. Beam search also shares the answers so far, and saves up to 55.2%. ShareGPT's longer prompts raise both.

### 6.4 Shared prefix
The gain rises from 1.67× to 3.58× as the shared part grows from 80 to 341 tokens. Two things are mixed here: memory saved by storing the prefix once, and compute saved by not reading it again. The paper doesn't separate them. I suspect compute matters a lot, because translations are short.

### 6.5 Chatbot
All three Orca versions behave alike, because long prompts push each to reserve the same 1024 slots. **Look at** what is left out: the cache is deleted between turns, so each new message pays to read the whole chat again. Much later work on prefix caching starts from that gap.

### 7.1 Kernel Microbenchmark
The most honest number in the paper: attention becomes 20 to 26% slower. It is accepted because attention is only one part of each step. **A doubt:** Figure 18a stops at 256 tokens of context. With much longer contexts attention takes a larger share, and the overhead should count for more. vAttention reports this for long prompts.

### 7.2 Impact of Block Size
Figure 18b is a U shape with two causes. Small blocks are slow to read. Large blocks leave empty slots, and Alpaca suffers first because its requests are shorter than a block. Between 16 and 32 both workloads do well, which is where the default of 16 comes from.

### 7.3 Comparing Recomputation and Swapping
Look at Figure 19a rather than the text. Swapping is slow with tiny blocks, because it makes many small transfers. Recomputation is flat. At the default of 16 they are about equal. **A doubt:** the "20%" sentence doesn't match the plot unless it means at most 20% *more* than swapping.

### 8 Discussion
Short and useful, because it says when *not* to use this. Paging pays off when sizes are unknown ahead and memory is the limit. Training has neither property. **Look at** the last paragraph for what differs from an operating system: evicting everything at once, and recomputing what was lost.

### 9 Related Work
Read the comparison with Orca. The two are partners: Orca lets requests join at any moment, and vLLM makes room for them. FlexGen is the other one to know. It also moves the cache out of the GPU, but for offline jobs where nobody is waiting.

### 10 Conclusion
Nothing new here. For the state of the idea today, go to "What later work found" in the note.

## Words to know
- **Token**: a word or piece of a word, the unit a language model reads and writes.
- **Throughput**: how much work the server finishes per second, here counted in requests.
- **Normalized latency**: a request's total time divided by the number of tokens it wrote, averaged over requests.
- **PagedAttention**: attention that reads keys and values from scattered blocks by following a table.
- **vLLM**: the serving system built in this paper around PagedAttention.
- **KV block** (KV blocks, block size): a fixed piece of memory holding the keys and values of a set number of tokens.
- **Block table** (block tables): the list that says which physical block holds each part of a request.
- **Logical block** (logical KV blocks): a block's place in the request's own order: first, second, third.
- **Physical block** (physical KV blocks): the actual place in GPU memory where a block is stored.
- **Virtual memory**: an operating system trick in which programs see tidy addresses while the data sits anywhere.
- **Paging** (pages): cutting memory into equal pieces and handing them out when needed.
- **Internal fragmentation**: space reserved for a request that it never fills.
- **External fragmentation**: gaps between reserved stretches that are too awkward to use.
- **Compaction**: sliding stored data together to close the gaps, too slow for caches this large.
- **Buddy allocator** (buddy allocation): a memory manager that hands out stretches in powers of two.
- **Reference count** (reference counts): how many sequences are using a physical block right now.
- **Copy-on-write**: share one copy until somebody needs to change it, and copy only then.
- **Parallel sampling**: writing several different answers to the same prompt.
- **Beam search** (beam width): keeping the few most likely partial answers at every step and dropping the rest.
- **Shared prefix** (system prompt): an identical beginning, such as instructions, that many requests have in common.
- **Preemption** (preempt, preempted): pausing a running request to free its memory for others.
- **Swapping**: moving a paused request's blocks to CPU memory and back later.
- **Recomputation**: rebuilding a paused request's cache by running its tokens through the model again.
- **Sequence group**: all the answers of one request, which are paused and resumed together.
- **FCFS** (first-come-first-serve): requests are served in the order they arrived.
- **Prompt phase** (prefill): reading the whole input in one parallel pass.
- **Memory-bound**: limited by memory rather than by calculating speed; compute-bound is the opposite.
- **Orca**: an earlier serving system that rebuilds the batch after every token, and the main rival here.
- **FasterTransformer**: NVIDIA's inference engine tuned for low latency, used as a baseline.
- **ShareGPT**: real conversations people had with ChatGPT, with long prompts and answers.
- **Alpaca**: a set of short instructions and answers generated by GPT-3.5.
- **OPT**: a family of open language models from Meta, used here in three sizes.
- **Kernel**: a small program that runs on the GPU, not the core of an operating system.

## My take
