# Related work: has this study been done?

Literature check for week 1 of `PLAN.md`. Searched 31 December 2026.

## Verdict

**No published study was found that switches threshold mismatch, leak, shot noise and the pixel speed limit on and off separately, trains on the simulated events, and measures recognition accuracy on real recordings.** On this evidence the literature part of Gate 1 passes, provisionally: see "What was not checked".

The gap is narrow, though. Parts of the question have been answered, so the paper should claim the *separation of the four settings for recognition*, not "the first study of simulator noise".

## Closest work

"Separated?" means: were individual noise settings tested on their own?

| Work | Task | Trained on simulated, tested on real? | What was varied | Separated? |
|---|---|---|---|---|
| [v2e](https://arxiv.org/abs/2006.07722) (2021) | Recognition (N-Caltech101), car detection | Yes | Bundles: Ideal, Bright, Dark | No |
| [DA4Event](https://arxiv.org/abs/2103.12768) (2021) | Recognition (N-Caltech101) | Yes | Trigger threshold only | Threshold only; no noise |
| [Learning from Noise](https://arxiv.org/abs/2506.03918) (2025) | Recognition, detection | No. Adds simulated noise to existing event datasets | Shot noise only | Shot noise only |
| [Stoffregen et al.](https://arxiv.org/abs/2003.09078) (2020) | Video reconstruction, optical flow | Yes | Thresholds; background noise and hot pixels together | Thresholds yes, noise no |
| [V2V](https://arxiv.org/abs/2505.16797) (2025) | Video reconstruction, optical flow | Yes | Fixed or random thresholds | Threshold only |
| [Event Quality Score](https://arxiv.org/abs/2504.12515) (2025) | Detection (DSEC) | Yes | Whole simulators (v2e, ESIM, PIX2NVS) | No |
| [ADV2E](https://arxiv.org/abs/2411.12250) (2024) † | Segmentation, reconstruction | Yes | Whole simulators | No |
| [FracEvent](https://arxiv.org/abs/2606.26636) (2026) | Reconstruction, optical flow | Yes | Its own memory and threshold design, scored on event statistics; downstream tables compare whole simulators | No |
| [EVIS](https://arxiv.org/abs/2607.08098) (2026) | Rotation speed | Yes | Frame-rate settings; the noise options exist but are not tested | No |
| [SynSacc](https://arxiv.org/abs/2602.08726) (2026) † | Eye-movement classification | Yes | One fixed "Noisy" v2e preset | No |
| [Sensor generalization](https://arxiv.org/abs/2602.23357) (2026) | Detection | No. Simulated only | Threshold, refractory period, field of view | Partly; none of our four |
| [CARLA sensor study](https://arxiv.org/abs/2506.13722) (2025) † | Traffic detection | Yes | Share of real data in training | No |
| [Joubert et al.](https://www.frontiersin.org/journals/neuroscience/articles/10.3389/fnins.2021.702765/full) (2021) | Digit recognition | No. Each set trained and tested on itself | Simulator calibration | No |

† Read through a third-party summary page, not the paper itself.

## What to take from these papers

1. **The trigger threshold alone moves accuracy by about 5 points.** DA4Event's unadapted model scores 76.81% on real N-Caltech101 with a fixed threshold of 0.06, 80.99% with 0.15, and 82.29% with thresholds drawn from 0.05–0.5. The plan draws from the same range and reuses each recording's threshold in every recipe. Keep that: a broken pairing could swamp effects of 1–2 points.
2. **Shot noise is the least novel of the four.** Learning from Noise shows that training with it helps on noisy inputs, and can cost up to about 1 point on clean ones. Cite it and compare with A3 and D3. Our question differs: does shot noise in *simulated* training data help on *ordinary* real recordings?
3. **Added noise does not always help.** In Stoffregen et al., noise improved reconstruction with short training sequences and slightly worsened it with long ones. In v2e, noise-free data beat both noisy conditions. "No effect" or "hurts" are realistic outcomes, as the plan's rules allow.
4. **The field is active.** At least four related 2026 papers turned up. Keep the weekly search.

## Suggested wording for the paper

> Earlier work compares whole simulators, bundles of noise settings, or a single setting. To our knowledge, no study has separated threshold mismatch, leak, shot noise and pixel bandwidth and measured the effect of each on recognition accuracy on real recordings.

## What was not checked

- **Full citation lists.** The plan asks for every paper citing v2e, DA4Event and Stoffregen et al. The citation databases could not be reached, so this rests on about 20 keyword searches. **Before the design is locked, open "Cited by" for these three on Google Scholar and search within the results for "ablation", "leak" and "shot noise".**
- **Two search results could not be opened:** [arXiv 2609.13328](https://arxiv.org/pdf/2609.13328) (title and topic unknown) and [DVS-PedX](https://www.nature.com/articles/s41597-026-06969-y), a simulated-and-real pedestrian dataset.
- **Depth.** Papers were read through automated page extraction, looking for their ablations. Check any number against the original before citing it.
- Theses, non-English papers and unpublished work were not searched systematically.
