import os
import anthropic
from .knowledge_base import KnowledgeBase
from ..ml.predictor import BehaviorPredictor
from ..models import ChatHistory
SEGMENT_ADVICE = {
    'new':      'Khách hàng mới, hãy giới thiệu chương trình chào mừng và hướng dn mua hàng.',
    'active':   'Khách hàng thường xuyên, ưu tiên tư vn sn phm mới và ưu đãi dành riêng.',
    'vip':      'Khách VIP, tư vn sn phm cao cp, ưu đãi độc quyn và dịch vụ ưu tiên.',
    'at_risk':  'Khách có nguy cơ rời b, ch động chào mời ưu đãi đặc biệt đ giữ chân.',
    'churned':  'Khách đã rời b, mời quay lại với chương trình win-back hp dn.',
}
class RAGAdvisor:
    """
    RAG-powered Chat Tư Vn tích hợp hành vi khách hàng.
    Pipeline: Phân tích user -> Retrieve KB -> Generate với Claude
    """
    def __init__(self):
        self.kb = KnowledgeBase()
        if self.kb.index.ntotal == 0:
            self.kb.build_from_db()
        self.predictor = BehaviorPredictor()
        self.client = anthropic.Anthropic(
            api_key=os.environ.get('ANTHROPIC_API_KEY', ''))
    def _build_system_prompt(self, user_behavior):
        segment = user_behavior.get('segment', 'new')
        purchase_prob = user_behavior.get('purchase_prob', 0.5)
        churn_prob = user_behavior.get('churn_prob', 0.3)
        advice_hint = SEGMENT_ADVICE.get(segment, '')
        return f"""Bạn là trợ lý tư vn mua sm thông minh ca ca hàng.
Nhiệm vụ: Tư vn khách hàng một cách thân thiện, chính xác và cá nhân hóa.
THÔNG TIN KHÁCH HÀNG (từ AI phân tích hành vi):- Phân khúc: {segment.upper()}- Xác sut mua hàng: {purchase_prob:.0%}- Nguy cơ rời b : {churn_prob:.0%}- Gợi ý tư v n: {advice_hint}
NGUYÊN TC:
1. Luôn tr lời bằng ti ng Việt, lịch sự và chuyên nghiệp
2. Ưu tiên thông tin từ TÀI LIỆU THAM KHO được cung cp
3. Cá nhân hóa lời khuyên dựa trên phân khúc khách hàng
4. Đ xut ưu đãi phù hợp nu khách có nguy cơ rời b cao
5. Không bịa đặt thông tin không có trong tài liệu"""
    def chat(self, user_id, message, session_id):
        """X lý một lượt chat từ khách hàng"""
        # 1. Ly thông tin hành vi khách hàng
        behavior = self.predictor.predict(user_id)
        # 2. Tìm ki m tài liệu liên quan (RAG Retrieve)
        relevant_docs = self.kb.search(message, top_k=3)
        context = self._format_context(relevant_docs)
        # 3. Ly lịch s hội thoại
        history = self._get_history(user_id, session_id)
        # 4. Integrate Ecommerce data
        # Gọi sang API Gateway đ ly danh sách sn phm liên quan (mock)
        import requests
        ecom_context = "KHÔNG CÓ D LISN PHM T GI"
        try:
            # G isang api-gateway (do dùng local docker-compose ho c local gateway)
            gateway_url = os.environ.get('GATEWAY_URL', 'http://api-gateway:8000')
            resp = requests.get(f"{gateway_url}/api/products", timeout=2)
            if resp.status_code == 200:
                prods = resp.json()[:3] # Ly 3 sp du tiên làm context
                ecom_context = f"SN PHM Có SN (Live từ API): {prods}"
        except Exception as e:
            ecom_context = f"Lỗi fetch ecom: {str(e)}"

        # 5. Xây dựng messages
        system_prompt = self._build_system_prompt(behavior)
        user_content = f"""TÀI LIỆU THAM KHO T KB RAG:
{context}

THÔNG TIN S N PHM T ECOM:
{ecom_context}

CÂU HI CA KHÁCH HÀNG: {message}"""
        messages = history + [{'role': 'user', 'content': user_content}]
        
        # 6. Gọi Deep Model
        # Dùng mock nu chưa có key OpenAI/Anthropic đ ti t kim/test
        api_key = os.environ.get('ANTHROPIC_API_KEY', '')
        if not api_key or api_key == 'dummy_key':
            answer = f"[Mock Deep Model] Tr lời cho '{message}' d a trên KB: {relevant_docs[0]['title'] if relevant_docs else 'Không có'}. Ecom data: Có sn trong h thng."
        else:
            response = self.client.messages.create(
                model='claude-sonnet-4-20250514',
                max_tokens=600,
                system=system_prompt,
                messages=messages)
            answer = response.content[0].text
            
        # 7. Lưu lịch s
        self._save_history(user_id, session_id, message, answer,
                           [d['id'] for d in relevant_docs])
        return {
            'answer': answer,
            'segment': behavior['segment'],
            'purchase_prob': behavior['purchase_prob'],
            'docs_used': [d['title'] for d in relevant_docs]
        }
    def _format_context(self, docs):
        if not docs:
            return 'Không tìm thy tài liệu liên quan.'
        parts = []
        for i, doc in enumerate(docs, 1):
            parts.append(f'[{i}] {doc["title"]}:\n{doc["content"]}')
        return '\n\n'.join(parts)
    def _get_history(self, user_id, session_id, limit=6):
        logs = ChatHistory.objects.filter(
            user_id=user_id, session_id=session_id
        ).order_by('timestamp')[:limit]
        return [{'role': l.role, 'content': l.content} for l in logs]
    def _save_history(self, user_id, session_id, user_msg, bot_msg, doc_ids):
      ChatHistory.objects.bulk_create([
        ChatHistory(user_id=user_id, session_id=session_id,
          role='user', content=user_msg),
        ChatHistory(user_id=user_id, session_id=session_id,
          role='assistant', content=bot_msg,
          context_docs=doc_ids)])
