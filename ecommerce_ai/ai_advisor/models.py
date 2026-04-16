from django.db import models
from django.contrib.auth.models import User
class BehaviorLog(models.Model):
    """Lưu trữ mọi hành vi ca khách hàng"""
    ACTION_CHOICES = [
        ('view', 'Xem s n phm'),
        ('cart', 'Thêm vào gi'),
        ('purchase', 'Mua hàng'),
        ('search', 'Tìm kim'),
        ('wishlist', 'Yêu thích'),
        ('review', 'Đánh giá'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                              related_name='behaviors')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    product_id = models.IntegerField(null=True, blank=True)
    category_id = models.IntegerField(null=True, blank=True)
    search_query = models.CharField(max_length=255, blank=True)
    dwell_time = models.FloatField(default=0)  # giây
    timestamp = models.DateTimeField(auto_now_add=True)
    session_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict)  # thêm dữ liệu tùy chnh
    
class Meta:
        ordering = ['-timestamp']
        indexes = [models.Index(fields=['user', 'timestamp'])]
class CustomerSegment(models.Model):
    """Phân khúc khách hàng do AI dự đoán"""
    SEGMENT_CHOICES = [
        ('new', 'Khách hàng mới'),
        ('active', 'Hoạt động thường xuyên'),
        ('vip', 'Khách hàng VIP'),
        ('at_risk', 'Có nguy cơ rời b'),
        ('churned', 'Đã rời b'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    segment = models.CharField(max_length=20, choices=SEGMENT_CHOICES)
    purchase_probability = models.FloatField(default=0)
    churn_probability = models.FloatField(default=0)
    predicted_category = models.IntegerField(null=True)
    embedding = models.JSONField(default=list)  # vector 64 chiu
    updated_at = models.DateTimeField(auto_now=True)
class KnowledgeDocument(models.Model):
    """Tài liệu trong Knowledge Base"""
    DOC_TYPE = [
        ('product', 'Thông tin sn phm'),
        ('policy', 'Chính sách ca hàng'),
        ('faq', 'Câu hi thường gặp'),
        ('promo', 'Khuy n mãi'),
    ]
    title = models.CharField(max_length=255)
    content = models.TextField()
    doc_type = models.CharField(max_length=20, choices=DOC_TYPE)
    embedding_id = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
class ChatHistory(models.Model):
    """Lịch s hội thoại tư vn"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session_id = models.CharField(max_length=64)
    role = models.CharField(max_length=10)  # 'user' hoặc 'assistant'
    content = models.TextField()
    context_docs = models.JSONField(default=list)  # doc IDs đã dùng
    timestamp = models.DateTimeField(auto_now_add=True)