"""语义偏离检测器 — 对比AI产出与需求契约，量化偏离度"""
from __future__ import annotations

import hashlib
import logging
from typing import Optional

import numpy as np

from .schema import RequirementContract

logger = logging.getLogger("llm-router.deviation")


class DeviationDetector:
    """偏离检测器

    使用 embedding 语义相似度对比产出内容与 RequirementContract，
    输出偏离度分数（0.0~1.0），供 error-guard 使用。
    """

    def __init__(self, embedding_endpoint: str = "", embedding_model: str = ""):
        self.embedding_endpoint = embedding_endpoint
        self.embedding_model = embedding_model
        self._http_client = None

    async def _get_embedding(self, text: str) -> list[float]:
        """获取文本的 embedding 向量

        优先调用外部 embedding API，不可用时使用简单词频特征降级。
        """
        if self._http_client is None:
            import httpx

            self._http_client = httpx.AsyncClient(timeout=5.0)

        if self.embedding_endpoint:
            try:
                resp = await self._http_client.post(
                    self.embedding_endpoint,
                    json={
                        "model": self.embedding_model or "default",
                        "input": text,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                # 兼容常见 embedding API 返回格式
                embeddings = data.get("data", [])
                if embeddings:
                    return embeddings[0].get("embedding", [])
            except Exception as e:
                logger.warning("Embedding API 调用失败: %s，使用降级方案", e)

        # 降级方案：简单词频特征
        return self._fallback_embedding(text)

    def _fallback_embedding(self, text: str) -> list[float]:
        """降级 embedding：基于词频的简单特征向量"""
        words = set(text.lower().split())
        # 用 64 维哈希特征表示
        vec = [0.0] * 64
        for word in words:
            h = hashlib.md5(word.encode()).digest()
            for i in range(min(8, len(h))):
                vec[(hash(word) + i) % 64] += 1.0
        # 归一化
        norm = np.linalg.norm(vec)
        return [v / norm for v in vec] if norm > 0 else vec

    def _cosine_similarity(
        self, vec1: list[float], vec2: list[float]
    ) -> float:
        """计算余弦相似度"""
        a, b = np.array(vec1), np.array(vec2)
        dot = np.dot(a, b)
        norm = np.linalg.norm(a) * np.linalg.norm(b)
        return float(dot / norm) if norm > 0 else 0.0

    async def compute_fidelity(
        self,
        contract: RequirementContract,
        output_content: str,
    ) -> dict:
        """计算单次产出的需求吻合度

        返回：
            {
                "fidelity_score": 0.0~1.0,
                "dimensions": {
                    "overall_similarity": float,    # 整体语义相似度
                    "constraint_compliance": float, # 约束合规度
                },
                "warnings": list[str],  # 偏离警告
            }

        fidelity_score < 0.7 应触发 requirement_deviation 预警。
        """
        if not contract or not output_content:
            return {
                "fidelity_score": 1.0,
                "dimensions": {},
                "warnings": ["无需求契约或产出内容，跳过偏离检测"],
            }

        # 构建参考文本：从契约中提取所有关键描述
        reference_parts = []
        for pain in contract.extracted_pain_points:
            reference_parts.append(pain.description)
        for tb in contract.target_behaviors:
            reference_parts.append(
                f"Given {tb.given}, When {tb.when}, Then {tb.then}"
            )
        for c in contract.explicit_constraints:
            reference_parts.append(f"Constraint: {c.description}")
        reference_text = " ".join(reference_parts)

        # 获取语义向量
        ref_embedding = await self._get_embedding(reference_text)
        out_embedding = await self._get_embedding(output_content)

        # 计算各维度
        overall_sim = self._cosine_similarity(ref_embedding, out_embedding)

        # 约束合规度：逐一检查约束是否在产出中被提及
        constraint_hits = 0
        constraint_warnings = []
        for c in contract.explicit_constraints:
            key_terms = c.description.lower().split()[:5]
            if any(
                term in output_content.lower()
                for term in key_terms
                if len(term) > 2
            ):
                constraint_hits += 1
            else:
                constraint_warnings.append(f"约束未体现: {c.description}")

        # Non-Goals 检查：确保没做不该做的事
        ng_warnings = []
        for ng in contract.non_goals:
            key_terms = ng.description.lower().split()[:5]
            if any(
                term in output_content.lower()
                for term in key_terms
                if len(term) > 2
            ):
                ng_warnings.append(f"可能包含了排除项: {ng.description}")

        constraint_compliance = constraint_hits / max(
            len(contract.explicit_constraints), 1
        )

        warnings = constraint_warnings + ng_warnings

        # 综合评分（可调权重）
        fidelity_score = round(0.6 * overall_sim + 0.4 * constraint_compliance, 4)

        return {
            "fidelity_score": fidelity_score,
            "dimensions": {
                "overall_similarity": round(overall_sim, 4),
                "constraint_compliance": round(constraint_compliance, 4),
            },
            "warnings": warnings[:10],  # 最多返回10条警告
        }
