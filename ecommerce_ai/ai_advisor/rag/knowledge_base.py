import os
import json
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from ..models import KnowledgeDocument
class KnowledgeBase:
    """
    Xây dựng và qun lý Knowledge Base với FAISS vector store.
    H trợ ting Việt qua model multilingual-e5-small.
    """
    MODEL_NAME = 'intfloat/multilingual-e5-small'
    INDEX_PATH = 'media/models/faiss_kb.index'
    META_PATH  = 'media/models/faiss_meta.json'
    EMBED_DIM  = 384
    def __init__(self):
        print('[KB] Đang ti embedding model...')
        self.encoder = SentenceTransformer(self.MODEL_NAME)
        self.index = None
        self.doc_meta = []  # [{id, title, content, doc_type}, ...]
        self._load_or_create_index()
    def _load_or_create_index(self):
        if (os.path.exists(self.INDEX_PATH) and
                os.path.exists(self.META_PATH)):
            self.index = faiss.read_index(self.INDEX_PATH)
            with open(self.META_PATH) as f:
                self.doc_meta = json.load(f)
            print(f'[KB] Đã ti index: {self.index.ntotal} documents')
        else:
            self.index = faiss.IndexFlatIP(self.EMBED_DIM)  # Inner Product
            print('[KB] Tạo index mới')
    def _encode(self, texts):
        """Encode texts với prefix theo chun E5"""
        prefixed = [f'passage: {t}' for t in texts]
        embs = self.encoder.encode(prefixed, normalize_embeddings=True,
                                    show_progress_bar=False)
        return embs.astype(np.float32)
    def build_from_db(self):
        """Xây dựng KB từ dữ liệu trong database"""
        docs = KnowledgeDocument.objects.filter(is_active=True)
        if not docs.exists():
            self._seed_default_kb()
            docs = KnowledgeDocument.objects.filter(is_active=True)
        texts = [f'{d.title}. {d.content}' for d in docs]
        embeddings = self._encode(texts)
        self.index = faiss.IndexFlatIP(self.EMBED_DIM)
        self.index.add(embeddings)
        self.doc_meta = [{'id': d.id, 'title': d.title,
                           'content': d.content, 'doc_type': d.doc_type}
                          for d in docs]
        faiss.write_index(self.index, self.INDEX_PATH)
        with open(self.META_PATH, 'w', encoding='utf-8') as f:
            json.dump(self.doc_meta, f, ensure_ascii=False, indent=2)
        print(f'[KB] Đã build {len(docs)} documents')
    def search(self, query, top_k=3):
        """Tìm kim tài liệu liên quan với query"""
        q_emb = self.encoder.encode([f'query: {query}'],
                                     normalize_embeddings=True)
        q_emb = q_emb.astype(np.float32)
        scores, indices = self.index.search(q_emb, top_k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and float(score) > 0.3:  # ngưỡng tương đng
                meta = self.doc_meta[idx].copy()
                meta['score'] = float(score)
                results.append(meta)
        return results
    def add_document(self, title, content, doc_type='faq'):
        """Thêm tài liệu mới vào KB"""
        doc = KnowledgeDocument.objects.create(
            title=title, content=content, doc_type=doc_type)
        emb = self._encode([f'{title}. {content}'])
        self.index.add(emb)
        self.doc_meta.append({'id': doc.id, 'title': title,
                               'content': content, 'doc_type': doc_type})
        faiss.write_index(self.index, self.INDEX_PATH)
        return doc
    def _seed_default_kb(self):
        """Dữ liệu KB mặc định cho hệ thng"""
        default_docs = [
          {'title': 'Chính sách đi tr hàng',
           'content': 'Quý khách có th đi tr hàng trong vòng 30 ngày '
                      'k từ ngày nhận hàng. Sn phm phi còn nguyên tem, '
                      'nhãn và chưa qua s dụng. Liên hệ hotline 1800-xxxx '
                      'đ được h trợ đi tr min phí.',
           'doc_type': 'policy'},
          {'title': 'Chính sách giao hàng',
           'content': 'Min phí vận chuyn cho đơn hàng trên 300.000 VND. '
                      'Giao hàng tiêu chun 3-5 ngày. Giao hàng nhanh '
                      'trong ngày cho khu vực nội thành. '
                      'Theo dõi đơn hàng qua ứng dụng hoặc website.',
           'doc_type': 'policy'},
          {'title': 'Chương trình khuyn mãi tháng 4',
           'content': 'Gim 20% cho tt c sn phm điện t từ 01/04-30/04. '
                      'Flash sale hàng ngày lúc 12h00. '
                      'Mua 2 tặng 1 cho sn phm thời trang. '
                      'Tích đim gp đôi cho thành viên VIP.',
           'doc_type': 'promo'},
          {'title': 'Hướng dn thanh toán',
           'content': 'Chp nhận thanh toán qua: Th tín dụng/ghi nợ, '
                      'Ví điện t (MoMo, ZaloPay, VNPay), '
                      'Chuyn khon ngân hàng, COD (thanh toán khi nhận hàng). '
                      'Thanh toán tr góp 0% lãi sut qua th tín dụng.',
           'doc_type': 'faq'},
          {'title': 'Chương trình thành viên VIP',
           'content': 'Tích lũy đim thưng với mi đơn hàng. '
                      'Hạng Bạc: mua từ 2 triệu – gim thêm 5%. '
                      'Hạng Vàng: mua từ 5 triệu – gim thêm 10% + ưu tiên CSKH. '
                      'Hạng Kim Cương: mua từ 10 triệu – gim 15% + giao hàng ưu tiên.',
           'doc_type': 'policy'},
        ]
        for d in default_docs:
            KnowledgeDocument.objects.get_or_create(
                title=d['title'],
                defaults={'content': d['content'],
                          'doc_type': d['doc_type']})
