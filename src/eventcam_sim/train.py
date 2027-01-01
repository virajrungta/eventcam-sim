"""Train one setup with one random start, and score it on validation data.

The final epoch is always used. Test accuracy is deliberately not computed
here: PLAN.md allows the test set to be used only once, at the end.
"""

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn


def build_model(bins=15, classes=101, pretrained=True):
    from torchvision.models import ResNet34_Weights, resnet34
    model = resnet34(weights=ResNet34_Weights.IMAGENET1K_V1 if pretrained else None)
    model.conv1 = nn.Conv2d(bins, 64, 7, 2, 3, bias=False)
    model.fc = nn.Linear(512, classes)
    return model


def augment(x, rng):
    """Random flip, rotation up to 15 degrees, shift up to 10%."""
    n, _, h, w = x.shape
    u = torch.rand(n, 4, device=x.device, generator=rng)
    flip = torch.where(u[:, 0] < 0.5, -1.0, 1.0)
    angle = (u[:, 1] * 2 - 1) * math.radians(15)
    shift = (u[:, 2:] * 2 - 1) * 0.2  # grid runs from -1 to 1, so 0.2 is 10%
    cos, sin, ratio = angle.cos(), angle.sin(), h / w
    theta = torch.stack([
        torch.stack([cos * flip, -sin * ratio, shift[:, 0]], 1),
        torch.stack([sin * flip / ratio, cos, shift[:, 1]], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    return F.grid_sample(x, grid, mode="nearest", align_corners=False)


@torch.no_grad()
def predict(model, x, batch=64):
    model.eval()
    out = [model(x[i:i + batch].float()).argmax(1) for i in range(0, len(x), batch)]
    return torch.cat(out).cpu().numpy()


def load(data, split, device):
    x = torch.from_numpy(np.load(Path(data) / f"{split}.npy")).to(device)
    y = torch.from_numpy(np.load(Path(data) / f"{split}_labels.npy")).long().to(device)
    return x, y


def train(train_data, real_data, out, setup, seed, epochs=100, batch=4,
          lr=1e-4, step=30, device="cuda", pretrained=True, log=print):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = torch.Generator(device).manual_seed(seed)
    x, y = load(train_data, "train", device)
    model = build_model(pretrained=pretrained).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    schedule = torch.optim.lr_scheduler.StepLR(optimizer, step, 0.1)
    history = []
    for epoch in range(epochs):
        model.train()
        order = torch.randperm(len(x), device=device, generator=rng)
        total = torch.zeros((), device=device)
        for i in range(0, len(x), batch):
            pick = order[i:i + batch]
            if len(pick) < 2:
                continue
            loss = F.cross_entropy(model(augment(x[pick].float(), rng)), y[pick])
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            total += loss.detach() * len(pick)
        schedule.step()
        history.append(total.item() / len(x))
        if not math.isfinite(history[-1]):
            raise RuntimeError(f"loss is not finite at epoch {epoch}")
        if epoch == 0 or (epoch + 1) % 5 == 0:
            log(f"{setup} seed {seed} epoch {epoch + 1}/{epochs} "
                f"loss {history[-1]:.4f} {time.time() - start:.0f}s", flush=True)
    del x
    vx, vy = load(real_data, "valid", device)
    guesses, truth = predict(model, vx), vy.cpu().numpy()
    right = guesses == truth
    result = {
        "setup": setup, "seed": seed, "epochs": epochs, "batch": batch, "lr": lr,
        "train_recordings": len(y), "final_loss": history[-1],
        "valid_accuracy": float(right.mean()),
        "valid_accuracy_per_category": float(
            np.mean([right[truth == c].mean() for c in np.unique(truth)])),
        "seconds": round(time.time() - start),
        "gpu": torch.cuda.get_device_name() if device == "cuda" else device,
        "torch": torch.__version__, "loss_history": history,
        "valid_predictions": guesses.tolist()}
    torch.save(model.state_dict(), out / f"{setup}-s{seed}.pt")
    # Written last: this file existing means the run is complete.
    (out / f"{setup}-s{seed}.json").write_text(json.dumps(result))
    log(f"FINISHED {setup} seed {seed} valid {result['valid_accuracy']:.4f} "
        f"in {result['seconds']}s", flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--train-data", required=True)
    p.add_argument("--real-data", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--setup", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--epochs", type=int, default=100)
    a = p.parse_args()
    train(a.train_data, a.real_data, a.out, a.setup, a.seed, a.epochs)
