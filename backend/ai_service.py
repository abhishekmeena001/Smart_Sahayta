import time
import re
import os
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from models import FAQ, ChatLog, UnansweredLog, db


class AIService:
    def __init__(self):
        self.vectorizer = None
        self.tfidf_matrix = None
        self.faq_list = []
        self._is_indexed = False

    def clear_cache(self):
        self._is_indexed = False
        self.vectorizer = None
        self.tfidf_matrix = None
        self.faq_list = []

    def build_index(self):
        """
        Builds or updates the TF-IDF matrix for all active FAQs.
        Combines question, answer, and explicit keywords for rich feature representation.
        """
        active_faqs = FAQ.query.filter_by(is_active=True).all()
        if not active_faqs:
            self.faq_list = []
            self.vectorizer = None
            self.tfidf_matrix = None
            self._is_indexed = True
            return

        self.faq_list = active_faqs
        corpus = []
        for faq in active_faqs:
            kw = faq.keywords or ''
            doc_text = f"{faq.question} {faq.question} {kw} {faq.answer}"
            corpus.append(doc_text)

        self.vectorizer = TfidfVectorizer(
            stop_words='english',
            lowercase=True,
            ngram_range=(1, 2)
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(corpus)
        self._is_indexed = True

    def _normalize_text(self, text):
        return re.sub(r'[^\w\s]', '', text.lower()).strip()

    def _resolve_api_key(self, config):
        cfg_key = getattr(config, 'OPENAI_API_KEY', '') if config else ''
        return (cfg_key or os.getenv('OPENAI_API_KEY') or '').strip()

    def _resolve_gemini_key(self, config):
        cfg_key = getattr(config, 'GEMINI_API_KEY', '') if config else ''
        return (cfg_key or os.getenv('GEMINI_API_KEY') or '').strip()

    def _save_log_and_return(self, query_text, session_id, answer, score, mode, matched_faqs, start_time):
        latency = (time.time() - start_time) * 1000
        chat_log = ChatLog(
            session_id=session_id,
            question=query_text,
            answer=answer,
            confidence_score=score,
            response_mode=mode,
            latency_ms=latency
        )
        db.session.add(chat_log)
        db.session.commit()

        return {
            "answer": answer,
            "confidence_score": round(score, 4),
            "matched_faqs": matched_faqs,
            "response_mode": mode,
            "latency_ms": round(latency, 2),
            "log_id": chat_log.id
        }

    def process_query(self, query_text, session_id="default_session", config=None):
        start_time = time.time()

        threshold_low = getattr(config, 'CONFIDENCE_THRESHOLD_LOW', 0.35) if config else 0.35
        openai_key = self._resolve_api_key(config)
        gemini_key = self._resolve_gemini_key(config)

        if not self._is_indexed:
            self.build_index()

        # No FAQs indexed at all -> answer via LLM if configured, else clear message
        if not self.faq_list or self.vectorizer is None or self.tfidf_matrix is None:
            llm_answer = self._call_llm_general(query_text, openai_key, gemini_key)
            if llm_answer:
                return self._save_log_and_return(
                    query_text, session_id, llm_answer, 0.5, "ai_general", [], start_time
                )
            fallback_msg = (
                "No FAQs are currently indexed, and no LLM API key is configured. "
                "Add FAQs in the Owner Dashboard or set OPENAI_API_KEY / GEMINI_API_KEY."
            )
            return self._save_log_and_return(
                query_text, session_id, fallback_msg, 0.0, "no_faq_fallback", [], start_time
            )

        # Vector search
        query_vec = self.vectorizer.transform([query_text])
        similarities = cosine_similarity(query_vec, self.tfidf_matrix)[0]

        # Keyword boost logic
        norm_query_tokens = set(self._normalize_text(query_text).split())
        scored_faqs = []

        for idx, faq in enumerate(self.faq_list):
            base_score = float(similarities[idx])

            faq_keywords = {k.strip().lower() for k in (faq.keywords or '').split(',') if k.strip()}
            matched_kw_count = len(norm_query_tokens.intersection(faq_keywords))

            faq_title_tokens = set(self._normalize_text(faq.question).split())
            title_matched = len(norm_query_tokens.intersection(faq_title_tokens))

            boost = (matched_kw_count * 0.15) + (title_matched * 0.05)
            final_score = min(1.0, base_score + boost)
            scored_faqs.append({"faq": faq, "score": final_score})

        scored_faqs.sort(key=lambda x: x["score"], reverse=True)
        top_match = scored_faqs[0]
        top_score = top_match["score"]
        matched_faq_obj = top_match["faq"]

        matched_faqs_summary = [
            {
                "id": item["faq"].id,
                "question": item["faq"].question,
                "category": item["faq"].category,
                "score": round(item["score"], 4)
            }
            for item in scored_faqs[:3]
            if item["score"] > 0.05
        ]

        # Low confidence -> try general LLM fallback, otherwise return closest FAQ answer
        if top_score < threshold_low:
            unanswered = UnansweredLog(
                question=query_text,
                session_id=session_id,
                confidence_score=top_score,
                category_hint=matched_faq_obj.category if matched_faq_obj else "General",
                status="pending"
            )
            db.session.add(unanswered)

            llm_answer = self._call_llm_general(query_text, openai_key, gemini_key)
            if llm_answer:
                answer = llm_answer
                response_mode = "ai_general_fallback"
            else:
                answer = matched_faq_obj.answer
                response_mode = "closest_faq_fallback"

            return self._save_log_and_return(
                query_text, session_id, answer, top_score, response_mode, matched_faqs_summary, start_time
            )

        # High/medium confidence -> ground in matched FAQ
        grounded_answer = matched_faq_obj.answer
        llm_grounded = self._call_llm_grounding(query_text, grounded_answer, openai_key, gemini_key)
        if llm_grounded:
            answer = llm_grounded
            response_mode = "ai_grounded"
        else:
            answer = grounded_answer
            response_mode = "retrieval_fallback"

        return self._save_log_and_return(
            query_text, session_id, answer, top_score, response_mode, matched_faqs_summary, start_time
        )

    def _call_llm_grounding(self, query, context_faq_answer, openai_key, gemini_key):
        prompt = (
            "You are Smart Sahayta, a helpful assistant. Answer the user's question clearly using "
            "the FAQ context below as your primary source.\n\n"
            f"FAQ Context: {context_faq_answer}\n\n"
            f"User Question: {query}"
        )
        return self._invoke_llm(prompt, openai_key, gemini_key)

    def _call_llm_general(self, query, openai_key, gemini_key):
        prompt = (
            "You are Smart Sahayta, a helpful assistant. No exact helpdesk FAQ matched this question, "
            "so give a direct, accurate, and concise answer using general knowledge.\n\n"
            f"User Question: {query}"
        )
        return self._invoke_llm(prompt, openai_key, gemini_key)

    def _invoke_llm(self, prompt, openai_key, gemini_key):
        if openai_key and len(openai_key) > 5:
            try:
                resp = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {openai_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 300,
                        "temperature": 0.4
                    },
                    timeout=8
                )
                if resp.status_code == 200:
                    return resp.json()["choices"][0]["message"]["content"].strip()
                else:
                    print(f"[OpenAI API Error {resp.status_code}]: {resp.text}")
            except Exception as e:
                print(f"[OpenAI Request Exception]: {e}")

        if gemini_key and len(gemini_key) > 5:
            try:
                resp = requests.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": gemini_key,
                    },
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                    timeout=10
                )
                if resp.status_code == 200:
                    candidates = resp.json().get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts and parts[0].get("text"):
                            return parts[0]["text"].strip()
                else:
                    print(f"[Gemini API Error {resp.status_code}]: {resp.text}")
            except Exception as e:
                print(f"[Gemini Request Exception]: {e}")

        return None


ai_service = AIService()