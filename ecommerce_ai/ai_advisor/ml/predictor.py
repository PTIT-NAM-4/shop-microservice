import torch
import numpy as np
from .behavior_model import BehaviorNet
from ..models import BehaviorLog, CustomerSegment
ACTION_MAP = {'view':1,'cart':2,'purchase':3,'search':4,
              'wishlist':5,'review':6}
SEGMENT_NAMES = ['new','active','vip','at_risk','churned']
class BehaviorPredictor:
    _instance = None
    def __new__(cls):  # Singleton pattern
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_model()
        return cls._instance
    def _load_model(self):
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = BehaviorNet()
        try:
            state = torch.load('media/models/behavior_model.pt',
                               map_location=self.device)
            self.model.load_state_dict(state)
        except FileNotFoundError:
            pass  # Dùng model chưa train (demo)
        self.model.eval()
    def get_user_features(self, user_id, max_seq=50):
        """L y chui hành vi gn nht ca user từ DB"""
        logs = BehaviorLog.objects.filter(user_id=user_id).order_by('-timestamp')[:max_seq]
        actions = [ACTION_MAP.get(l.action, 0) for l in logs]
        cats = [l.category_id or 0 for l in logs]
        dwells = [l.dwell_time for l in logs]
        return actions[::-1], cats[::-1], dwells[::-1]  # oldest first
    @torch.no_grad()
    def predict(self, user_id):
      actions, cats, dwells = self.get_user_features(user_id)
      if not actions:
          return {'segment':'new','purchase_prob':0.1,'churn_prob':0.5}
      # Tensor
      T = min(len(actions), 50)
      a = torch.zeros(1, 50, dtype=torch.long)
      c = torch.zeros(1, 50, dtype=torch.long)
      d = torch.zeros(1, 50, 1)
      a[0, :T] = torch.tensor(actions[:T])
      c[0, :T] = torch.tensor(cats[:T])
      d[0, :T, 0] = torch.tensor(dwells[:T], dtype=torch.float32)
      out = self.model(a, c, d)
      seg_idx = out['segment_logits'].argmax(dim=1).item()
      result = {
      'segment': SEGMENT_NAMES[seg_idx],
      'purchase_prob': float(out['purchase_prob'][0,0]),
      'churn_prob': float(out['churn_prob'][0,0]),
      'embedding': out['user_embedding'][0].tolist()
      }
      # Lưu vào DB
      CustomerSegment.objects.update_or_create(
      user_id=user_id,
      defaults={'segment': result['segment'],
      'purchase_probability': result['purchase_prob'],
      'churn_probability': result['churn_prob'],
      'embedding': result['embedding']})
      return result
