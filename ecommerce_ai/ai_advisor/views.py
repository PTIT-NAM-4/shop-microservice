import uuid
from django.contrib.auth.models import User
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

from .rag.rag_engine import RAGAdvisor
from .ml.predictor import BehaviorPredictor
from .models import BehaviorLog

# Singleton instances
_advisor = None
_predictor = None

def get_advisor():
    global _advisor
    if _advisor is None:
        _advisor = RAGAdvisor()
    return _advisor

def get_predictor():
    global _predictor
    if _predictor is None:
        _predictor = BehaviorPredictor()
    return _predictor

def get_or_create_user(customer_id):
    if not customer_id:
        user, _ = User.objects.get_or_create(username="anonymous")
        return user
    try:
        user, _ = User.objects.get_or_create(id=customer_id, defaults={"username": f"customer_{customer_id}"})
    except Exception:
        user, _ = User.objects.get_or_create(username="anonymous")
    return user

class ChatAdvisorView(APIView):
    """API endpoint cho chat tư vân AI"""
    permission_classes = [AllowAny]

    def post(self, request):
        message = request.data.get('message', '').strip()
        if not message:
            return Response({'error': 'Vui lòng nhập câu hỏi'},
                            status=status.HTTP_400_BAD_REQUEST)
        session_id = request.data.get('session_id') or str(uuid.uuid4())
        advisor = get_advisor()
        
        user_id = request.headers.get('X-Customer-Id')
        user = get_or_create_user(user_id)

        result = advisor.chat(user.id, message, session_id)
        return Response({
            'answer': result['answer'],
            'session_id': session_id,
            'segment': result['segment'],
            'docs_used': result['docs_used']
        })

class TrackBehaviorView(APIView):
    """API để theo dõi hành vi người dùng"""
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data
        user_id = request.headers.get('X-Customer-Id')
        user = get_or_create_user(user_id)

        BehaviorLog.objects.create(
            user=user,
            action=data.get('action', 'view'),
            product_id=data.get('product_id'),
            category_id=data.get('category_id'),
            search_query=data.get('search_query', ''),
            dwell_time=data.get('dwell_time', 0),
            session_id=data.get('session_id', ''),
            metadata=data.get('metadata', {})
        )
        return Response({'status': 'ok'})

class CustomerProfileView(APIView):
    """Lấy phân tích hành vi và phân khúc khách hàng"""
    permission_classes = [AllowAny]

    def get(self, request):
        user_id = request.headers.get('X-Customer-Id')
        user = get_or_create_user(user_id)

        predictor = get_predictor()
        result = predictor.predict(user.id)
        return Response(result)