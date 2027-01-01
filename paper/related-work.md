# Literature review

Checked on 31 December 2026.

**Question:** has anyone already measured how each simulated noise setting (threshold mismatch, leak, shot noise, pixel speed limit), switched on and off separately, changes object-recognition accuracy on real event recordings?

**Answer:** we found no such study. Two papers come close enough that we must cite them and describe our gap more narrowly. A few papers could not be read in full (listed below), so this is "none found", not "none exists".

## The closest papers

### 1. v2e (Hu et al., 2021): same task, settings bundled together

Trained on simulated events, tested on real N-Caltech101, average of five runs:

| Training data | Accuracy |
|---|---|
| Dark | 81.69 ± 0.60% |
| Bright | 81.92 ± 0.74% |
| Ideal (no noise) | 82.42 ± 0.28% |
| Dark + Bright | 83.16 ± 0.39% |
| All three | 83.36 ± 0.76% |
| Real events | 86.74 ± 0.54% |

Each condition changes several settings at once, so the paper cannot say which one matters. The authors expected Ideal to beat the other single conditions, because N-Caltech101 was recorded in bright light with little noise.

### 2. Video to Events (Gehrig et al., 2020): same task, a different setting tested alone

This paper **does** isolate one simulator setting on real N-Caltech101: the overall trigger threshold, fixed at 0.06 or drawn at random.

| Training data | Fixed threshold | Random threshold | Gain |
|---|---|---|---|
| Simulated | 75.1% | 78.2% | +3.1 points |
| Simulated, plus extra web images | 76.9% | 80.7% | +3.8 points |

The random threshold is shared by the whole sensor. Our "mismatch" setting is different: it varies the threshold from pixel to pixel. Leak, shot noise and pixel speed are not tested.

### 3. DA4Event (Planamente et al., 2021): same task, the same different setting

Simulated training, real N-Caltech101 test, without their adaptation method (Table II):

| Threshold | Accuracy |
|---|---|
| 0.06 | 76.81% |
| 0.15 | 80.99% |
| Random, 0.05–0.5 | 82.29% |

Again, this is the overall threshold only. Our plan already uses the random 0.05–0.5 range in every recipe.

### 4. Stoffregen et al. (2020): one setting at a time, different tasks

Varies the threshold, and separately turns added noise on and off, for video reconstruction and motion estimation. Noise helped short training sequences by about 5–10% and gave mixed results on long ones. The noise is a generic random signal added to the model's input, not v2e's sensor settings. No object recognition.

### 5. Saha et al. (2026): one setting at a time, tested on simulated data

Varies threshold, refractory period and field of view separately for driving object detection. Threshold and field of view matter; refractory period hardly does. Both training and the configurations tested come from the CARLA simulator, and none of our four settings is varied.

### 6. Kota and Sandamirskaya (2026): v2e clean, noisy and mixed

Detects hands using camera images plus v2e events.

| v2e data | mAP |
|---|---|
| Clean | 0.674 |
| Noisy | 0.532 |
| Mixed | 0.697 |

The pattern matches v2e: mixing beats either alone. But the noise settings are bundled, and the test set appears to come from the same simulated dataset. Its parameter table also seems to have some clean and noisy values swapped.

## Other relevant work

| Paper | What it adds | Why it does not answer our question |
|---|---|---|
| Kowalczyk et al., 2025 | Adds shot-style noise to N-Caltech101 at several levels | Adds noise to real recordings; no simulated training |
| Event Quality Score, 2025 | v2e-trained detection drops from 37.1 to 14.3 mAP on real data; ESIM from 34.4 to 18.6 | Compares whole simulators, not settings |
| CARLA sim-to-real, 2025 | More real training data steadily helps | Varies the real/simulated mix only |
| Contrast threshold in driving, 2026 | Varies the threshold for detection | Simulated data, threshold only (abstract read) |
| Gu et al., 2021 | Learns pixel threshold distributions from real data | Video and motion tasks; compares whole simulators |
| SynSacc, 2026 | Trains on v2e "Noisy", tests on real eye movements (71%) | One noise preset, no comparison |
| V2V, 2025 | Randomizes threshold and noise during training | Tests variety, not each noise type; video and motion tasks |
| FracEvent, 2026 | Ablates its own pixel model | Scores event statistics; video and motion tasks |
| ADV2E 2024, EVIS 2026, UnrealEvent 2026 | Newer or more realistic simulators | We found no test of each noise setting on real recognition |

## What this means for us

**1. Our gap still stands, but the wording must be tighter.** We cannot say nobody has isolated a simulator setting for recognition. Use:

> Earlier work isolated the overall trigger threshold for object recognition, and v2e tested bundles of noise settings. We found no study that separates per-pixel threshold mismatch, leak events, shot noise and limited pixel speed, and measures each one's effect on recognizing real recordings.

**2. Expect small effects.** Changing the overall threshold moved accuracy by 3 to 5.5 points. v2e's three single conditions differed by only 0.7 points, about the size of its run-to-run variation. With five runs per setup and similar variation (about 0.6 points), the 95% margin on a difference between two setups is roughly ±0.9 points, before correcting for eight comparisons. Effects under about 1 point may not be detectable, so "no clear effect" is a realistic result.

**3. Keep the variety test (V1 and V2).** Mixed data beat single conditions in v2e, in the hand-detection paper and, for thresholds, in Stoffregen et al. Variety may matter more than any one noise type.

**4. State the limit of the dataset.** N-Caltech101 was recorded in bright conditions. Shot noise and slow pixels matter most in the dark, so finding no benefit here would not show they are useless elsewhere.

## How we searched

- Web searches on simulator ablation, noise, threshold mismatch, domain randomization and the sim-to-real gap.
- Four arXiv keyword searches.
- OpenAlex lists of papers citing v2e (754), Stoffregen et al. (304) and DA4Event (32): 968 distinct titles, filtered by keyword and then by title. A relevant paper with an unusual title could have been missed.
- For the six closest papers, we checked the relevant methods and results in the full text. Most others were checked by searching their text for noise and ablation experiments.

**Not read in full.** Check these through a library before submitting a paper:

- EVE-SIM: Evaluation of Vision-Based Event Simulators for Autonomous Driving Applications (2025): **highest priority**; no abstract available
- Event-Camera Simulation: A Review (2026): may list studies we missed; no abstract available
- Performance Analysis of Synthetic Events via Visual Object Trackers (2024): no abstract available
- Image to Events: An Event Simulator Combining Circuit Characteristics and Domain Adaptation (2026): abstract only
- Impact of Contrast Threshold on Event-Based Automotive Perception Performance (2026): abstract only

## Sources

1. Hu et al., v2e, CVPR Workshops 2021. <https://arxiv.org/abs/2006.07722>
2. Gehrig et al., Video to Events, CVPR 2020. <https://arxiv.org/abs/1912.03095>
3. Planamente et al., DA4Event, 2021. <https://arxiv.org/abs/2103.12768>
4. Stoffregen et al., Reducing the Sim-to-Real Gap for Event Cameras, ECCV 2020. <https://arxiv.org/abs/2003.09078>
5. Saha et al., Sensor Generalization for Adaptive Sensing, 2026. <https://arxiv.org/abs/2602.23357>
6. Kota and Sandamirskaya, A Multimodal RGB and Events Dataset for Hand Detection, 2026. <https://arxiv.org/abs/2606.10790>
7. Kowalczyk et al., Learning from Noise, CVPR Workshops 2025. <https://arxiv.org/abs/2506.03918>
8. Chanda et al., Event Quality Score, CVPR Workshops 2025. <https://arxiv.org/abs/2504.12515>
9. Tan et al., How Real is CARLA's Dynamic Vision Sensor?, 2025. <https://arxiv.org/abs/2506.13722>
10. Impact of Contrast Threshold on Event-Based Automotive Perception Performance, 2026. <https://doi.org/10.1109/ojvt.2026.3744802>
11. Gu et al., How to Learn a Domain-Adaptive Event Simulator?, ACM Multimedia 2021. <https://cvteam.buaa.edu.cn/papers/2021-MM-Daxin.pdf>
12. Iddrisu et al., SynSacc, 2026. <https://arxiv.org/abs/2602.08726>
13. V2V: Scaling Event-Based Vision through Efficient Video-to-Voxel Simulation, 2025. <https://arxiv.org/abs/2505.16797>
14. Chen et al., FracEvent, 2026. <https://arxiv.org/abs/2606.26636>
15. Jiang et al., ADV2E, 2024. <https://arxiv.org/abs/2411.12250>
16. Shi et al., EVIS, 2026. <https://arxiv.org/abs/2607.08098>
17. Schoovaerts et al., UnrealEvent, 2026. <https://arxiv.org/abs/2611.23078>
