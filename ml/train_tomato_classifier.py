#!/usr/bin/env python3
"""
Reproducible Tomato Leaf Disease Transfer-Learning Pipeline (Section 4).

Supports MobileNetV3-Large or EfficientNet-B0 on PlantVillage tomato classes with:
- Perceptual dHash duplicate-aware stratified train / val / test splitting
- Inverse-frequency class imbalance weighting
- Photometric & geometric data augmentation
- Macro F1, precision, recall, confusion matrix evaluation
- CPU-friendly ONNX export

Usage:
  python ml/train_tomato_classifier.py --data-dir ./data/plantvillage_tomato --arch mobilenet_v3_large --epochs 10
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedShuffleSplit


def compute_dhash(path: Path) -> str:
    with Image.open(path) as img:
        small = img.convert("L").resize((9, 8), Image.BILINEAR)
        px = np.asarray(small, dtype=np.int16)
        diff = px[:, 1:] > px[:, :-1]
        bits = "".join("1" if b else "0" for b in diff.flatten())
        return hashlib.md5(bits.encode()).hexdigest()[:16]


def build_duplicate_aware_splits(data_dir: Path, seed: int = 42) -> dict[str, list[tuple[str, int]]]:
    """Deduplicate near-identical leaf photos via dHash BEFORE splitting so zero leaks occur across splits."""
    classes = sorted([p.name for p in data_dir.iterdir() if p.is_dir()])
    class_to_idx = {c: i for i, c in enumerate(classes)}
    seen: set[str] = set()
    items: list[tuple[str, int]] = []
    dupes = 0
    for cname in classes:
        for img_path in sorted((data_dir / cname).glob("*")):
            if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            h = compute_dhash(img_path)
            if h in seen:
                dupes += 1
                continue
            seen.add(h)
            items.append((str(img_path), class_to_idx[cname]))

    labels = np.array([y for _, y in items])
    sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.20, random_state=seed)
    train_val_idx, test_idx = next(sss1.split(np.zeros(len(labels)), labels))
    tv_labels = labels[train_val_idx]
    sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.15, random_state=seed)
    train_rel, val_rel = next(sss2.split(np.zeros(len(tv_labels)), tv_labels))
    train_idx = train_val_idx[train_rel]
    val_idx = train_val_idx[val_rel]

    return {
        "classes": classes,
        "duplicates_removed": dupes,
        "train": [items[i] for i in train_idx],
        "val": [items[i] for i in val_idx],
        "test": [items[i] for i in test_idx],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train TerraNexus Tomato Disease Classifier")
    parser.add_argument("--data-dir", type=Path, required=True, help="Directory with one subfolder per tomato class")
    parser.add_argument("--arch", choices=["mobilenet_v3_large", "efficientnet_b0"], default="mobilenet_v3_large")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--out-dir", type=Path, default=Path("backend/ml/models"))
    args = parser.parse_args()

    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, Dataset
    from torchvision import models, transforms

    splits = build_duplicate_aware_splits(args.data_dir)
    classes = splits["classes"]
    print(f"Classes={len(classes)}, deduped={splits['duplicates_removed']}, train={len(splits['train'])}, val={len(splits['val'])}, test={len(splits['test'])}")

    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.75, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    eval_tf = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    class LeafDataset(Dataset):
        def __init__(self, pairs, tf):
            self.pairs = pairs
            self.tf = tf
        def __len__(self): return len(self.pairs)
        def __getitem__(self, i):
            p, y = self.pairs[i]
            return self.tf(Image.open(p).convert("RGB")), y

    train_dl = DataLoader(LeafDataset(splits["train"], train_tf), batch_size=args.batch_size, shuffle=True)
    test_dl = DataLoader(LeafDataset(splits["test"], eval_tf), batch_size=args.batch_size, shuffle=False)

    # Inverse-frequency class weighting for class imbalance
    counts = Counter(y for _, y in splits["train"])
    total = sum(counts.values())
    class_weights = torch.tensor([total / (len(classes) * max(1, counts[i])) for i in range(len(classes))], dtype=torch.float32)

    if args.arch == "mobilenet_v3_large":
        model = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.DEFAULT)
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(classes))
    else:
        model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(classes))

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights.to(device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)

    for epoch in range(1, args.epochs + 1):
        model.train()
        loss_sum = 0.0
        for xb, yb in train_dl:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad()
            loss = criterion(model(xb), yb)
            loss.backward()
            optimizer.step()
            loss_sum += float(loss.item())
        print(f"Epoch {epoch}/{args.epochs} train_loss={loss_sum / max(1, len(train_dl)):.4f}")

    model.eval()
    y_true, y_pred = [], []
    with torch.no_grad():
        for xb, yb in test_dl:
            preds = model(xb.to(device)).argmax(dim=1).cpu().tolist()
            y_pred.extend(preds)
            y_true.extend(yb.tolist())

    prec, rec, f1_per, supp = precision_recall_fscore_support(y_true, y_pred, zero_division=0)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    onnx_out = args.out_dir / f"tomato_{args.arch}.onnx"
    torch.onnx.export(model.cpu(), torch.randn(1, 3, 224, 224), str(onnx_out), opset_version=14)
    metrics = {
        "architecture": args.arch,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "classes": classes,
    }
    (args.out_dir / f"train_eval_{args.arch}.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("Saved trained ONNX + metrics:", metrics["macro_f1"])


if __name__ == "__main__":
    main()
