import torch
import torch.nn as nn
import torch.nn.functional as F
import math
class BehaviorEmbedding(nn.Module):
    """Embedding layer cho hành vi và sn phm"""
    def __init__(self, n_actions=10, n_categories=100,
                 embed_dim=64):
        super().__init__()
        self.action_emb = nn.Embedding(n_actions + 1, embed_dim,
                                        padding_idx=0)
        self.category_emb = nn.Embedding(n_categories + 1, embed_dim,
                                          padding_idx=0)
        self.dwell_proj = nn.Linear(1, embed_dim)
        self.layer_norm = nn.LayerNorm(embed_dim)
    def forward(self, actions, categories, dwell_times):
        # actions: (B, T), categories: (B, T), dwell: (B, T, 1)
        a = self.action_emb(actions)
        c = self.category_emb(categories)
        d = self.dwell_proj(dwell_times)
        combined = a + c + d
        return self.layer_norm(combined)  # (B, T, embed_dim)
class BehaviorNet(nn.Module):
    """
    Mô hình phân tích hành vi khách hàng.
    Kin trúc: Embedding -> Transformer Encoder -> MLP Head
    Output:
      - segment_logits: phân loại 5 nhóm khách hàng
      - purchase_prob: xác sut mua hàng (0-1)
      - churn_prob: xác sut rời b (0-1)
      - user_embedding: vector đặc trưng 64 chiu
    """
    def __init__(self, n_actions=10, n_categories=100,
                 embed_dim=64, n_heads=4, n_layers=2,
                 dropout=0.1, max_seq_len=50):
        super().__init__()
        self.embed = BehaviorEmbedding(n_actions, n_categories, embed_dim)
        # Positional encoding
        self.pos_enc = nn.Embedding(max_seq_len + 1, embed_dim)
        # Transformer Encoder
        enc_layer = nn.TransformerEncoderLayer(
            d_model=embed_dim, nhead=n_heads,
            dim_feedforward=embed_dim * 4,
            dropout=dropout, batch_first=True, norm_first=True)
        self.transformer = nn.TransformerEncoder(enc_layer,  num_layers=n_layers)
    
      # Output heads
        self.segment_head = nn.Sequential(
            nn.Linear(embed_dim, 32), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(32, 5))           # 5 phân khúc
        self.purchase_head = nn.Sequential(
            nn.Linear(embed_dim, 16), nn.ReLU(),
            nn.Linear(16, 1), nn.Sigmoid())
        self.churn_head = nn.Sequential(
            nn.Linear(embed_dim, 16), nn.ReLU(),
            nn.Linear(16, 1), nn.Sigmoid())
    def forward(self, actions, categories, dwell_times,
                padding_mask=None):
        B, T = actions.shape
        pos = torch.arange(T, device=actions.device).unsqueeze(0)
        x = self.embed(actions, categories, dwell_times)
        x = x + self.pos_enc(pos)
        # Transformer
        x = self.transformer(x, src_key_padding_mask=padding_mask)
        # Global average pooling (b qua padding)
        if padding_mask is not None:
            mask = (~padding_mask).float().unsqueeze(-1)
            user_emb = (x * mask).sum(1) / mask.sum(1).clamp(min=1)
        else:
            user_emb = x.mean(dim=1)
        return {
            'segment_logits': self.segment_head(user_emb),
            'purchase_prob': self.purchase_head(user_emb),
            'churn_prob': self.churn_head(user_emb),
            'user_embedding': user_emb
        }
