# The plan in plain words

The full version, with exact settings and checklists, is in [PLAN.md](PLAN.md).

## What is this about?

A normal camera takes full pictures. An **event camera** works differently: each pixel speaks up only when it sees the light change. This makes it very fast.

The problem is that few people own one, so there is little real data to teach AI with. Researchers use a **simulator** to make fake event-camera data instead. AI trained on fake data does a bit worse on real data.

## What are we trying to find out?

Real sensors are imperfect, so simulators can add fake imperfections, called **noise**. We want to know:

> **Which kinds of fake noise actually help the AI recognize real objects?**

We will test four:

| Noise | What it means |
|---|---|
| **Uneven pixels** | Some pixels are more sensitive than others |
| **Leaking pixels** | Pixels fire now and then even when nothing changes |
| **Random sparks** | Pixels fire at random, mostly in dark areas |
| **Slow pixels** | Pixels react late, so fast changes blur |

## Hasn't someone done this already?

Partly. A 2021 paper (v2e) found that mixing clean and noisy fake data raised accuracy from about 82% to 83%. Real data gave about 87%.

But they changed several kinds of noise at the same time, so nobody knows which one helped. It is like adding four spices to a soup at once: it tastes better, but you don't know why. **We add them one at a time.**

## How will we do it?

1. **Make fake data** with no noise.
2. **Add one kind of noise at a time** and make a new set for each.
3. **Turn all four on, then remove one at a time.** This shows whether they only work together.
4. **Mix clean and noisy data** to see whether variety is what really helps.
5. **Train the same AI on each set.**
6. **Test every AI on the same real recordings** and compare the scores.

We train each version five times, because one good score could be luck.

## Timeline

About 8 weeks at 10 hours a week.

| Week | What we do | We continue if |
|---|---|---|
| 1 | Check nobody has done this; set up | The idea is still new |
| 2 | Small trial with 10 kinds of objects | It works and we can afford the rest |
| 3 | Make all the fake data | The data looks right |
| 4 | Train on real data and on clean fake data | Our scores are close to the 2021 paper's |
| 5–6 | Run all the noise tests | Every run is finished |
| 7 | Compare the results | The numbers back up what we say |
| 8 | Write a short paper and share the code | Someone else can run it |

## What do we need?

- A laptop for writing code and small tests
- A rented graphics card for the big runs, with a limit of $150
- About 100 GB of storage
- Free data and free software
- Someone with computer vision experience to check our work

We do **not** need an event camera.

## What could go wrong?

| Problem | What we do |
|---|---|
| The differences are too small to see | Say so honestly. "This noise barely matters" is still useful to know |
| The website with our input images stays down (it did not respond on 30 December) | Make the images ourselves, which adds about a week |
| It is too slow or costs too much | Use 25 kinds of objects instead of 101 |
| It only works on this one dataset | Say so clearly, and suggest testing another one next |

## What will we have at the end?

- An answer on which noise helps, which doesn't, and how sure we are
- Free code that anyone can use to repeat the test
- A short paper

## What do we do first?

1. Check that nobody has already done this.
2. Check whether the website with the input images is working.
3. Download the real recordings and look at one.
