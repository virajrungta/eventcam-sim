# Project plan: which simulated sensor noise helps event-camera models?

Working plan for `eventcam-sim`, from first setup to published result. Last updated 30 December 2026.

## Contents

1. [The project in brief](#1-the-project-in-brief)
2. [The gap we are filling](#2-the-gap-we-are-filling)
3. [Questions and predictions](#3-questions-and-predictions)
4. [Experiment design](#4-experiment-design)
5. [What we need](#5-what-we-need)
6. [Repo layout and code](#6-repo-layout-and-code)
7. [Week-by-week plan](#7-week-by-week-plan)
8. [Analysis plan](#8-analysis-plan)
9. [Risks](#9-risks)
10. [Rules that keep the result honest](#10-rules-that-keep-the-result-honest)
11. [Final deliverables](#11-final-deliverables)
12. [Decisions still open](#12-decisions-still-open)
13. [Glossary](#13-glossary)
14. [Sources](#14-sources)

---

## 1. The project in brief

An event camera does not take pictures. Each pixel reports only when its brightness changes, as a small message: position, time, and brighter or darker. Real recordings are scarce, so researchers train models on simulated events. Those models score lower on real recordings.

Simulators can add several kinds of sensor noise to look more realistic. **We will test four noise settings separately and measure how each changes object-recognition accuracy on real recordings.**

| | |
|---|---|
| **Task** | Recognize the object in a recording (101 categories) |
| **Train on** | Simulated events |
| **Test on** | Real events from N-Caltech101 |
| **What changes** | Only the simulator's noise settings |
| **Size** | 13 setups × 5 repeats = 65 training runs |
| **Time** | 8 weeks at about 10 hours a week |
| **Budget cap** | $150 for computing |
| **Output** | Public code and a short paper |

**Dates if work starts Monday 4 January 2027:**

| Week | Dates | Phase |
|---|---|---|
| 1 | 4–10 Jan | Literature check and setup |
| 2 | 11–17 Jan | 10-category trial |
| 3 | 18–24 Jan | Full simulation |
| 4 | 25–31 Jan | Reference models |
| 5 | 1–7 Feb | Main experiments, part 1 |
| 6 | 8–14 Feb | Main experiments, part 2 |
| 7 | 15–21 Feb | Analysis |
| 8 | 22–28 Feb | Paper and release |

**Not included:** new hardware, a new simulator, a new model type, or using the camera's full microsecond timing.

---

## 2. The gap we are filling

The closest earlier work is the v2e paper [1]. It trained ResNet-34 on simulated events and tested on real ones:

| Training data | Accuracy on real recordings |
|---|---|
| Real events | 86.74% |
| Simulated, all three conditions mixed | 83.36% |
| Simulated, "Ideal" (no noise) | 82.42% |
| Simulated, "Bright" | 81.92% |
| Simulated, "Dark" | 81.69% |

Mixing conditions helped, but the paper cannot say which noise setting was responsible, because each condition changed several at once. These are the values in the authors' released code [2]:

| Setting | Ideal | Bright | Dark |
|---|---|---|---|
| Threshold mismatch | Off | On | On |
| Leak events | Off | 0.1–0.5 Hz | Off |
| Shot noise | Off | Off | 1–10 Hz |
| Pixel speed limit (cutoff) | None | 200 Hz | 10–100 Hz |

In "Dark", the code sets the cutoff to exactly 10 times the shot-noise rate. The two always move together, so their effects cannot be separated.

**Other related work:**

| Work | What it does | What it leaves open |
|---|---|---|
| Video to Events [8] | Randomizes the overall trigger threshold for our exact task: 3 to 4 points better | The four noise settings |
| DA4Event [3] | Adapts the model to real data; compares overall trigger thresholds for our exact task (76.8% to 82.3%) | The four noise settings |
| Stoffregen et al. [4] | Studies thresholds and added noise for video reconstruction and motion | Object recognition |
| Event Quality Score [5] | Scores overall realism of simulated data | Which setting causes the difference |

**Our contribution:** earlier work isolated the overall trigger threshold for object recognition, and v2e tested bundles of noise settings. We found no study that separates per-pixel threshold mismatch, leak events, shot noise and limited pixel speed, and measures each one's effect on recognizing real recordings. The full check is in [paper/related-work.md](paper/related-work.md).

---

## 3. Questions and predictions

| # | Question | Prediction |
|---|---|---|
| Q1 | Does each noise setting help when added alone? | Most effects will be small, under 2 points |
| Q2 | Is each setting needed when all the others are on? | Pixel speed and shot noise will matter most, because they change the events most |
| Q3 | Does variety explain the gain better than any single setting? | Yes. In v2e, the mixed data beat every single condition |

These predictions are guesses, written down first so we can be honest about surprises.

---

## 4. Experiment design

### 4.1 The four settings

| Setting | Plain meaning | v2e option | Off | On |
|---|---|---|---|---|
| **M**: threshold mismatch | Some pixels are more sensitive than others | `--sigma_thres` | 0 | 20% of the threshold, at most 0.04 |
| **L**: leak events | Pixels fire slowly when nothing changes | `--leak_rate_hz` | 0 | 0.3 Hz |
| **S**: shot noise | Random firing, strongest in dark areas | `--shot_noise_rate_hz` | 0 | 5 Hz |
| **B**: pixel speed limit | Pixels respond late and blur fast changes | `--cutoff_hz` | 0 (no limit) | 25 Hz |

The "on" values fall inside the ranges used by v2e.

**Why 25 Hz for pixel speed?** The v2e documentation says the input frame rate must be at least `(2 × pi × cutoff) / 0.3`. The published frames we plan to use run at 536 frames per second:

| Cutoff | Frame rate needed | Works with 536 fps? |
|---|---|---|
| **25 Hz** | 524 fps | Yes |
| 50 Hz | 1,047 fps | No |
| 200 Hz | 4,189 fps | No |

Choosing 25 Hz means we do not have to create our own high-speed frames.

### 4.2 Held constant in every setup

| Item | Value |
|---|---|
| Base trigger threshold | Drawn once per recording from 0.05–0.5, then reused in every recipe |
| Positive and negative thresholds | Equal |
| Refractory period | v2e default (0.5 ms), written explicitly in the config |
| Photoreceptor-noise option | Off, so shot noise uses one method throughout |
| Input frames, motion and image size | Identical; 240 × 180 pixels |
| Simulator version | One pinned commit |

### 4.3 The 13 setups

| ID | Training data | M | L | S | B | Purpose |
|---|---|---|---|---|---|---|
| R0 | Real events | – | – | – | – | Upper reference |
| C0 | Noise-free | | | | | Lower reference |
| A1 | Add mismatch | ✓ | | | | Q1 |
| A2 | Add leak | | ✓ | | | Q1 |
| A3 | Add shot noise | | | ✓ | | Q1 |
| A4 | Add speed limit | | | | ✓ | Q1 |
| F0 | All on | ✓ | ✓ | ✓ | ✓ | Full realism |
| D1 | All except mismatch | | ✓ | ✓ | ✓ | Q2 |
| D2 | All except leak | ✓ | | ✓ | ✓ | Q2 |
| D3 | All except shot noise | ✓ | ✓ | | ✓ | Q2 |
| D4 | All except speed limit | ✓ | ✓ | ✓ | | Q2 |
| V1 | C0 mixed with the best single setting | | | | | Q3 |
| V2 | C0 mixed with F0 | | | | | Q3 |

- C0, A1–A4, F0 and D1–D4 are **10 recipes to simulate**. V1 and V2 reuse them, so they need no new simulation.
- "Best single setting" means the A-setup with the highest **validation** accuracy.
- V1 and V2 use the same number of training steps as every other setup, so they do not win just by training longer.

### 4.4 Data split

Use the split released by the v2e authors (`ncaltech_data_percentage_split.pkl`). Checked: there is no overlap between groups, and all 101 categories appear in each.

| Group | Recordings | Used for |
|---|---|---|
| Training | 3,871 | Training, in real or simulated form |
| Validation | 2,569 | Pipeline checks and choosing the setting for V1. Real recordings |
| Test | 2,267 | Final result only. Real recordings |

**Watch out:** in the released code, the validation loader reads the *test* list, and the saved checkpoint is chosen by validation accuracy. The published scores may therefore be slightly optimistic. Our code must use the separate validation list.

Convert the split to a plain CSV once, and commit the CSV. Pickle files can run code when loaded, so use a restricted loader for the conversion.

### 4.5 Turning events into model input

1. Divide each recording into 15 time slices.
2. In each slice, add +1 for "brighter" and −1 for "darker" at each pixel, shared between the two nearest slices.
3. Clip extreme values at the 1st and 99th percentiles.
4. Scale the non-zero values to mean 0 and standard deviation 1.
5. Pad to 240 × 180.

**Watch out:** the released code clips extreme values for real recordings but not for simulated ones. That could create a gap that has nothing to do with noise. **We apply identical steps to both.**

### 4.6 Training

| Item | Value |
|---|---|
| Model | ResNet-34 pretrained on ImageNet, with a new 15-channel first layer and a new 101-way output |
| Optimizer | AdamW, learning rate 0.0001, divided by 10 every 30 epochs |
| Length | 100 epochs, batch size 4: 968 steps per epoch, 96,800 per run |
| Augmentation | Random horizontal flip, rotation up to 15°, shift up to 10%. Training only |
| Checkpoint used | The final one, for every run. No picking the best epoch |
| Random starts | 0, 1, 2, 3, 4 |

This follows v2e, apart from the checkpoint and preprocessing changes above. If batch size 4 is too slow in week 2, choose one larger size, retune the learning rate on R0 only, and use it everywhere.

### 4.7 What we measure

- **Main measure:** accuracy on the 2,267 real test recordings. One point is about 23 recordings.
- **Second measure:** average accuracy per category. Airplanes and motorbikes make up 18% of the dataset, so overall accuracy can hide problems in small categories.
- **Also record:** events per recording, share of positive events, and training time.

---

## 5. What we need

### Data

| Data | Purpose | Notes |
|---|---|---|
| N-Caltech101 | Real recordings | Released under CC BY 4.0 [6] |
| rpg_vid2e frame sequences | Simulator input: Caltech101 photos moved like the real camera, 161 frames each | `ncaltech_syn_images.zip`, linked from [7]. Check the terms of use |
| v2e paper data | Optional comparison | 57.5 GB on Zenodo. Skip unless needed |

**Check this first:** on 30 December 2026 the server hosting the frame sequences (`rpg.ifi.uzh.ch`) did not respond when tested. If it is still down in week 1:

1. Ask the rpg_vid2e authors for another link.
2. Otherwise, make the frames ourselves from the original Caltech101 photos, using the camera movement published with N-Caltech101 [6]. Allow about one extra week.

| Movement (100 ms each) | Start (x, y) | End (x, y) |
|---|---|---|
| 1 | −0.5°, 0.5° | 0°, −0.5° |
| 2 | 0°, −0.5° | 0.5°, 0.5° |
| 3 | 0.5°, 0.5° | −0.5°, 0.5° |

Converting degrees to pixels must be calibrated against real recordings. Making our own frames would also allow higher frame rates, and so faster cutoffs.

### Software

Python, PyTorch, torchvision, NumPy, h5py, pandas, SciPy, Matplotlib, pytest, and v2e (MIT licence). The latest v2e release found was 1.8.5, from 20 November 2026.

The v2e experiment code [2] is also MIT licensed, so we can reuse parts with credit. It is from 2021 and uses functions since removed from NumPy and PyTorch Lightning, so expect to port it rather than run it as is.

### Computing and storage

| Item | Estimate | How it was worked out |
|---|---|---|
| Frames to simulate | 6.2 million | 3,871 × 161 frames × 10 recipes |
| Storage per recipe | 5 GB | 3,871 × 15 × 180 × 240 values at 2 bytes |
| Total storage | 100 GB free recommended | 50 GB simulated, 11 GB real, plus downloads |
| Training | 45–90 GPU hours | 6.3 million steps at an **assumed** 20–40 steps per second |
| Training cost | $15–65 | At an **assumed** $0.30–0.70 per GPU hour |
| Simulation time | Unknown | Measure in week 2 |

The Mac is suitable for code, tests, the first simulations and analysis. Use an NVIDIA GPU for the full simulation and training; the v2e authors say it is very slow without one.

### People

- **Lead:** all code, experiments and writing.
- **Reviewer** with computer vision experience, about 3 hours in total: the plan (week 1), the locked design (end of week 2) and the draft (week 8).

---

## 6. Repo layout and code

```
eventcam-sim/
├── PLAN.md
├── README.md            install steps and one command per experiment
├── pyproject.toml       pinned package versions
├── configs/
│   ├── base.yaml        everything held constant
│   ├── trial.yaml       10-category version
│   └── recipes/         C0, A1–A4, F0, D1–D4
├── data/                git-ignored
├── splits/              train.csv, valid.csv, test.csv, thresholds.csv
├── src/eventcam_sim/
│   ├── data.py          load real recordings and simulated files
│   ├── simulate.py      run v2e for one recipe
│   ├── voxel.py         events to 15 time slices
│   ├── model.py         ResNet-34 with the new first and last layers
│   ├── train.py         one training run
│   ├── evaluate.py      save one prediction per recording
│   └── stats.py         effects and confidence intervals
├── scripts/             make splits, make thresholds, check data, run queue
├── tests/
├── results/
│   ├── runs.csv         one line per run
│   └── predictions/     one file per run
├── notebooks/           exploration only; no final results
└── paper/
```

**Example recipe (`configs/recipes/A3.yaml`):**

```yaml
id: A3
description: noise-free plus shot noise
sigma_fraction: 0.0      # M off
leak_rate_hz: 0.0        # L off
shot_noise_rate_hz: 5.0  # S on
cutoff_hz: 0             # B off
```

**Simulator command each recipe should produce.** It is adapted from the v2e authors' script, so check every option against the pinned version:

```bash
v2e -i <frames folder> -o <output folder> \
  --overwrite --no_preview --skip_video_output --disable_slomo \
  --input_frame_rate 30 --input_slowmotion_factor 17.866666708 \
  --pos_thres <threshold> --neg_thres <threshold> --sigma_thres <M> \
  --leak_rate_hz <L> --shot_noise_rate_hz <S> --cutoff_hz <B> \
  --refractory_period 0.0005 --dvs_emulator_seed <per-recording seed> \
  --auto_timestamp_resolution false --dvs_h5 <name>.h5
```

30 fps × 17.8667 recovers the true 536 fps timing.

**Tests to write before any large run:**

| Test | Catches |
|---|---|
| Three hand-made events give the expected time slices | Slicing errors |
| Real and simulated files go through the same function | Unequal preprocessing |
| No recording appears in two groups | Data leakage |
| Each recipe differs from C0 or F0 only in the intended setting | Config mistakes |
| A recording has the same threshold in every recipe | Broken pairing |
| The same random start gives nearly the same result twice | Uncontrolled randomness |
| The model can memorize 20 recordings | Broken training loop |

**Saved for every run:** run ID, setup, random start, git commit, config, GPU type, start and end time, final training loss, validation accuracy, and the prediction for every recording. Saving predictions is essential for the paired analysis.

---

## 7. Week-by-week plan

### Week 1: literature check and setup (4–10 January)

**Literature check, 3 hours**
- [ ] List papers citing v2e, DA4Event and Stoffregen et al.
- [ ] Search for "event camera simulator ablation", "sim-to-real noise" and "threshold mismatch".
- [ ] For each close match, note the task, the settings tested, and whether they were tested separately.
- [ ] Save the notes in `paper/related-work.md`.

**Setup, 4 hours**
- [ ] Create the folders, `.gitignore`, pinned environment and first tests.
- [ ] **Do first:** test the frame-sequence download. If it fails, follow the backup route in section 5.
- [ ] Download N-Caltech101 and the frame sequences. Record file sizes and checksums.
- [ ] Check the terms of use for both.
- [ ] Convert the split to CSV and confirm 3,871 / 2,569 / 2,267.
- [ ] Generate `thresholds.csv` once, with a fixed random seed, and commit it.

**First look, 3 hours**
- [ ] Draw one real recording next to its photo.
- [ ] Confirm that every recording in the split has a matching frame sequence.
- [ ] Confirm the frame size, frame count and timestamps.
- [ ] Simulate one image, noise-free, on the Mac.

**Gate 1: continue if** nobody has published this test, all files match, and one simulation works.
**If not:** for an overlapping study, change the task, dataset or simulator before going further.

### Week 2: 10-category trial (11–17 January)

- [ ] Pick 10 categories with at least 80 recordings each, such as watch, bonsai, ketch, chandelier, grand piano, brain, butterfly, helicopter, menorah and hawksbill.
- [ ] Simulate them with C0, A1–A4 and F0.
- [ ] Compare real and simulated recordings for 20 samples: appearance, event count, positive share, and events over time.
- [ ] Check the three movements: real recordings should show three bursts, one per 100 ms, with the most events mid-movement.
- [ ] Check that each setting visibly changes the events in the expected way (table below).
- [ ] Train R0, C0 and F0 once each.
- [ ] Time everything and fill in the budget table.

| Setting | Expected change compared with C0 |
|---|---|
| Mismatch | Uneven response across pixels; a few very active pixels |
| Leak | Extra positive events spread across still areas |
| Shot noise | Extra positive and negative events, more in dark areas |
| Speed limit | Later, more spread-out events, especially in dark areas |

**Budget table to fill in**

| Measure | Trial result | Full study |
|---|---|---|
| Simulation seconds per recording | | × 38,710 |
| Training steps per second | | 6.3 million ÷ this |
| Storage per recording | | × 38,710 |
| Total cost | | Must be under $150 |

**Gate 2**

| Finding | Action |
|---|---|
| Works and is under budget | Use all 101 categories |
| Works but costs too much | Use 25 categories, chosen before seeing any results |
| Movement does not match | Fix it before anything else |
| A setting barely changes the events | Adjust its strength **now**, and record why |
| R0 does not learn | Debug before simulating more |

Accuracy on 10 categories is not comparable with the published 86.74%.

**Then lock the design:** commit the final configs, tag the commit `design-locked`, and get the reviewer's comments. Later changes go in a "Changes from plan" section with the reason.

### Week 3: full simulation (18–24 January)

- [ ] Simulate C0 first, and check it fully before starting the others.
- [ ] Simulate A1–A4, F0 and D1–D4 for the training recordings.
- [ ] Make the script resumable, so a crash does not lose finished work.
- [ ] Convert events to time slices straight away. Keep raw events for 50 recordings per recipe.
- [ ] Prepare the real recordings with the same code.
- [ ] Run automatic checks: 3,871 files per recipe, no empty files, no invalid values.
- [ ] Plot event counts for all recipes, and view 20 random samples from each.

**Gate 3: continue if** every recipe is complete and differs from C0 as expected.

### Week 4: reference models (25–31 January)

- [ ] Train R0 with five random starts.
- [ ] Train C0 with five random starts.
- [ ] Check **validation** accuracy only.
- [ ] Look at which categories are confused most often.

**Gate 4**

| Finding | Action |
|---|---|
| R0 within 3 points of 86.74% | Continue |
| R0 more than 3 points lower | Check loading, clipping, padding and labels |
| R0 more than 3 points higher | Check for data leakage |
| C0 as good as R0 | There is no gap to explain. Recheck, then discuss changing the question |

The published score is on the test set and ours is on validation, so expect a small difference.

### Weeks 5–6: main experiments (1–14 February)

| Order | Runs | Count |
|---|---|---|
| 1 | A1–A4, F0 and D1–D4, random start 0 | 9 |
| 2 | The same nine setups, random starts 1–4 | 36 |
| 3 | Choose the V1 setting using validation accuracy | – |
| 4 | V1 and V2, random starts 0–4 | 10 |
| | R0 and C0, already done in week 4 | 10 |
| | **Total** | **65** |

- [ ] Finish one random start across all setups before the next. If time runs out, every setup then has the same number of repeats.
- [ ] Check for failed runs daily, and back up `results/`.
- [ ] Rerun only runs that crashed. Never rerun one because its score looks odd.
- [ ] Stop and review if spending reaches $100.

**If time or money runs short, cut in this order:**
1. Five random starts down to three.
2. V1, then V2.

Keep both the add-one and remove-one groups. They are the core of the project.

**Gate 5: continue when** all runs are complete and logged. Then evaluate the test set once, for all runs together.

### Week 7: analysis (15–21 February)

- [ ] Run the analysis in section 8.
- [ ] Make the main results table and three figures.
- [ ] Look at the five categories that gain most and the five that lose most.
- [ ] Write the conclusions in plain words, then check each one against its interval.
- [ ] If time allows, test the strongest setting at half and double strength. For the speed limit, use lower cutoffs only, because higher ones need faster frames.

**Gate 6: continue when** each claim points to a number in the results table.

### Week 8: paper and release (22–28 February)

- [ ] Draft a 4-page paper: introduction, related work, method, results, limits, conclusion.
- [ ] Finish the README and run its steps on a clean machine.
- [ ] Ask someone else to run the 10-category trial.
- [ ] Get the reviewer's comments and revise.
- [ ] Add a licence and credit v2e, N-Caltech101 and rpg_vid2e.
- [ ] Publish the code, configs, predictions and results. Link to the original data instead of re-uploading it.

---

## 8. Analysis plan

### Effects

| Effect | Calculation | Meaning |
|---|---|---|
| Adding X | accuracy(C0 + X) − accuracy(C0) | Does X help alone? |
| Removing X | accuracy(F0) − accuracy(F0 without X) | Is X useful alongside the others? |
| Full realism | accuracy(F0) − accuracy(C0) | Does all the noise together help? |
| Variety | accuracy(V2) − the better of C0 and F0 | Does mixing beat either alone? |

A positive number always means "this helped".

### Uncertainty

1. Every model sees the same test recordings, so compare models recording by recording.
2. Resample the test recordings and random starts together 10,000 times. Take the middle 95% of the results as the confidence interval.
3. There are eight main comparisons (four settings, added and removed). Use the Holm method to correct for this, and report results with and without it.

Five random starts is a small number, so treat the intervals as approximate and show every individual result in the figures.

### Rule for calling an effect real

A setting **matters** if its effect is at least 1 point in either direction **and** the 95% interval excludes zero.

| Added alone | Removed from all | Conclusion |
|---|---|---|
| Helps | Helps | Reliable: model this first |
| Helps | No clear effect | Useful, but other settings can replace it |
| No clear effect | Helps | Useful only in combination |
| Hurts | Hurts | Leave it out |
| No clear effect | No clear effect | Too small to detect; report the interval |
| Helps in one, hurts in the other | | Depends on the other settings; report both |

### Figures

1. One object shown as a photo, a real recording, noise-free and with each setting.
2. The effect of each setting when added and removed, with intervals.
3. Accuracy of all 13 setups, showing every repeat.

---

## 9. Risks

| Risk | Likelihood | Early sign | Response |
|---|---|---|---|
| Effects are too small to measure | High | Repeats of one setup differ by more than the setups do. With five repeats, effects under about 1 point may not be detectable | Report how large the effects could be. Do not claim a ranking |
| Results apply only to this dataset | High | – | State it as a limit. A second dataset is the natural follow-up |
| Preprocessing causes the gap, not noise | Medium | Real and simulated inputs differ in scale | One shared function, plus the test in section 6 |
| Old v2e results do not carry over to the current simulator | Medium | C0 is far from 82.4% | Pin the version. Compare our setups with each other, not with the paper |
| A noise strength is badly chosen | Medium | Little visible change in week 2 | Adjust it before the design is locked |
| The frame sequences are unavailable | Medium | Server still down in week 1 | Ask the authors, or make our own frames (section 5) |
| Simulation is too slow | Medium | Week 2 timing | Run jobs in parallel, or use 25 categories |
| Costs run over | Low–medium | $100 reached before the variety runs | Follow the cut order |
| Someone publishes first | Low–medium | New paper in a weekly search | Emphasize what differs, or extend to a second dataset |
| Files are lost | Low | – | Daily backup. Everything can be rebuilt from the configs |

---

## 10. Rules that keep the result honest

1. Lock the design before the main experiments.
2. Never use the test set to make a choice.
3. Report every setup and every repeat, including the disappointing ones.
4. Never rerun a completed experiment because of its score.
5. Record any change from this plan, with the date and reason.
6. Report "no clear effect" as a finding, not a failure.

**Known limits to state in the paper**
- One dataset, recorded indoors from photos on a screen.
- One model type and one way of turning events into input.
- One strength per setting, unless the extra check is completed.
- One simulated version of each recording per recipe.
- The simulator is itself only an approximation of a real sensor.

---

### Changes from plan

| Date | Change | Reason |
|---|---|---|
| 31 Dec 2026 | We make our own clips from the Caltech101 photos, instead of using the published frame sequences | The server was still down |
| 31 Dec 2026 | The camera movement is measured from 600 real training recordings, not taken from the published table | The real motors speed up, slow down and pause, and recordings are cropped 7 pixels smaller than the photo |
| 31 Dec 2026 | Clips have 161 frames over 300 ms (533 a second, not 536). The 25 Hz speed limit needs 524 | Keeps the clip length equal to the real recordings |
| 31 Dec 2026 | Simulated recordings use their known size and the full 300 ms when divided into time slices | A noise-free clip may have no events at its start or edges. Otherwise noise could help just by fixing the clock |
| 31 Dec 2026 | Extreme values are not clipped when clipping would leave the recording blank | It blanked 18 of the 3,871 noise-free clips, those with very few events. Noise would have hidden this and looked helpful. No real recording in the training or validation sets is affected |
| 31 Dec 2026 | The 10-category training trial was skipped. We compared 40 photos under all 10 recipes with the matching real recordings instead | Simulation runs on free CPU time, so the full set costs nothing extra |

**Trial result, 40 training photos:**

| Data | Median events | Share positive | Similarity to the real recording |
|---|---|---|---|
| Real | 90,394 | 0.494 | 1.00 |
| C0, noise-free | 144,988 | 0.498 | 0.67 |
| A1, mismatch | 149,177 | 0.497 | 0.67 |
| A2, leak | 145,043 | 0.509 | 0.67 |
| A3, shot noise | 169,902 | 0.498 | 0.64 |
| A4, speed limit | 84,576 | 0.512 | 0.53 |
| F0, all on | 113,286 | 0.516 | 0.50 |

Similarity is the average correlation between the model inputs. It is a check on the movement and timing, not a prediction of accuracy. Leak barely changes the events in a 0.3-second recording, so its effect on accuracy is likely to be very small.

---

## 11. Final deliverables

- [ ] A ranking of the four settings with uncertainty, or a clear statement of why they cannot be ranked
- [ ] Recommended simulator settings for similar tasks
- [ ] Public code with one command per experiment
- [ ] Predictions from all 65 runs
- [ ] A 4-page paper

**The project succeeds if** someone else can reproduce the results table, and each question in section 3 has an answer supported by data, even if that answer is "no clear effect".

---

## 12. Decisions still open

| Decision | Current assumption | Decide by |
|---|---|---|
| Purpose | Workshop paper with public code | Week 1 |
| Hours per week | 10 | Week 1 |
| Reviewer | Not yet chosen | Week 1 |
| GPU provider | Colab for the trial, then a rented GPU | Week 2 |
| Number of categories | 101 | End of week 2 |
| Where to submit | Not chosen; check deadlines | Week 4 |

---

## 13. Glossary

| Term | Meaning |
|---|---|
| **Event** | One pixel reporting that it got brighter or darker |
| **Threshold** | How much the brightness must change before a pixel reports it |
| **Sim-to-real gap** | The accuracy lost when a model trained on simulated data is tested on real data |
| **Ablation** | Testing parts of a system by adding or removing them one at a time |
| **Recipe** | One combination of simulator settings |
| **Setup** | One choice of training data, repeated with five random starts |
| **Random start** | The number that fixes the randomness in a training run (also called a seed) |
| **Time slices** | Events grouped by time into image-like layers (also called a voxel grid) |
| **Confidence interval** | The range of effect sizes that fits the data |
| **Validation / test set** | Data for making choices / data for the final score only |

---

## 14. Sources

1. Hu et al., "v2e: From Video Frames to Realistic DVS Events", CVPR Workshops 2021. <https://arxiv.org/abs/2006.07722>. Simulator: <https://github.com/SensorsINI/v2e>
2. v2e experiment code and data split. <https://github.com/SensorsINI/v2e_exps_public>
3. Planamente et al., "DA4Event", IEEE RA-L 2021. <https://arxiv.org/abs/2103.12768>
4. Stoffregen et al., "Reducing the Sim-to-Real Gap for Event Cameras", ECCV 2020. <https://arxiv.org/abs/2003.09078>
5. Chanda et al., "Event Quality Score", CVPR Workshops 2025. <https://arxiv.org/abs/2504.12515>
6. Orchard et al., "Converting Static Image Datasets to Spiking Neuromorphic Datasets Using Saccades", 2015. <https://arxiv.org/abs/1507.07629>. Data: <https://sites.google.com/site/garrickorchard/datasets/n-caltech101>
7. Frame sequences for simulation. <https://github.com/uzh-rpg/rpg_vid2e>
8. Gehrig et al., "Video to Events", CVPR 2020. <https://arxiv.org/abs/1912.03095>
