import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from .behavior_model import BehaviorNet
import numpy as np
class BehaviorDataset(Dataset):
    """Dataset từ BehaviorLog trong database"""
    def __init__(self, sequences, labels, max_len=50):
        self.sequences = sequences  # list of (actions, cats, dwells)
        self.labels = labels        # dict: segment, purchase, churn
        self.max_len = max_len
    def __len__(self): return len(self.sequences)
    def __getitem__(self, idx):
        actions, cats, dwells = self.sequences[idx]
        # Padding/truncating
        T = min(len(actions), self.max_len)
        a = torch.zeros(self.max_len, dtype=torch.long)
        c = torch.zeros(self.max_len, dtype=torch.long)
        d = torch.zeros(self.max_len, 1)
        mask = torch.ones(self.max_len, dtype=torch.bool)
        a[:T] = torch.tensor(actions[:T], dtype=torch.long)
        c[:T] = torch.tensor(cats[:T], dtype=torch.long)
        d[:T, 0] = torch.tensor(dwells[:T], dtype=torch.float32)
        mask[:T] = False  # False = không padding
        seg = torch.tensor(self.labels['segment'][idx], dtype=torch.long)
        pur = torch.tensor(self.labels['purchase'][idx], dtype=torch.float32)
        chu = torch.tensor(self.labels['churn'][idx], dtype=torch.float32)
        return a, c, d, mask, seg, pur, chu
def train_model(dataset, epochs=30, lr=1e-3, device='cpu'):
    model = BehaviorNet().to(device)
    loader = DataLoader(dataset, batch_size=64, shuffle=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr,
                                   weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=epochs)
    seg_loss_fn = nn.CrossEntropyLoss()
    bce_loss = nn.BCELoss()
    for epoch in range(epochs):
        model.train()
        total_loss = 0
        for a, c, d, mask, seg, pur, chu in loader:
            a, c, d = a.to(device), c.to(device), d.to(device)
            mask, seg = mask.to(device), seg.to(device)
            pur, chu = pur.to(device), chu.to(device)
            optimizer.zero_grad()
            out = model(a, c, d, padding_mask=mask)
            loss = (seg_loss_fn(out['segment_logits'], seg)
                    + bce_loss(out['purchase_prob'].squeeze(), pur)
                    + bce_loss(out['churn_prob'].squeeze(), chu))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += loss.item()
        scheduler.step()
        if (epoch + 1) % 5 == 0:
            print(f'Epoch {epoch+1}/{epochs} | Loss: '
                  f'{total_loss/len(loader):.4f}')
    # Lưu model
    torch.save(model.state_dict(), 'media/models/behavior_model.pt')
    return model