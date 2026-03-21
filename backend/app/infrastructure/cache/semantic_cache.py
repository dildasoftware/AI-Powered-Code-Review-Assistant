"""
Semantic Cache — Similarity-based result caching.

Problem: Two students may submit near-identical code.
SHA256 cache won't match if even ONE character differs.
Solution: Hash the AST structure (not the raw code) as the cache key.

This avoids LLM calls for semantically identical submissions.
Estimated savings: 20-40% of LLM calls in a class setting.
"""
from __future__ import annotations

import ast
import hashlib
import json
from typing import Any

import structlog

from app.infrastructure.cache.redis_client import redis_client

logger = structlog.get_logger(__name__)

_CACHE_TTL = 3600 * 4  # 4 hours — balance freshness vs cost savings


def _ast_fingerprint(code: str) -> str:
    """
    Create a structural fingerprint of Python code using its AST.
    Ignores variable names, whitespace, and comments.
    Captures: function signatures, class structure, control flow, operators.
    """
    try:
        tree = ast.parse(code)
        # Collect sorted structural tokens
        tokens = []
        for node in ast.walk(tree):
            node_type = type(node).__name__
            if isinstance(node, ast.FunctionDef):
                tokens.append(f"FN:{len(node.args.args)}")
            elif isinstance(node, ast.ClassDef):
                tokens.append(f"CL:{len(node.bases)}")
            elif isinstance(node, ast.For):
                tokens.append("FOR")
            elif isinstance(node, ast.While):
                tokens.append("WHILE")
            elif isinstance(node, ast.If):
                tokens.append("IF")
            elif isinstance(node, ast.Call):
                tokens.append("CALL")
            elif isinstance(node, ast.Return):
                tokens.append("RET")
            elif isinstance(node, ast.BinOp):
                tokens.append(f"OP:{type(node.op).__name__}")
        structure = "|".join(tokens)
        return hashlib.sha256(structure.encode()).hexdigest()[:24]
    except SyntaxError:
        # Fall back to code hash for unparseable code
        return hashlib.sha256(code.encode()).hexdigest()[:24]


class SemanticCache:
    """
    Cache review results using AST-based structural fingerprint.
    Not exact — aims to catch near-duplicates in class settings.
    """

    async def get(self, code: str, student_level: str) -> dict | None:
        fingerprint = _ast_fingerprint(code)
        key = f"semantic_cache:{fingerprint}:{student_level}"
        result = await redis_client.get_json(key)
        if result:
            logger.info("semantic_cache_hit", fingerprint=fingerprint)
        return result

    async def set(self, code: str, student_level: str, report_data: dict) -> None:
        fingerprint = _ast_fingerprint(code)
        key = f"semantic_cache:{fingerprint}:{student_level}"
        # Don't cache error reports or near-empty results
        if report_data.get("quality_score", {}).get("overall", 0) == 0:
            return
        await redis_client.set_json(key, report_data, ttl_seconds=_CACHE_TTL)
        logger.info("semantic_cache_stored", fingerprint=fingerprint, ttl=_CACHE_TTL)

    async def invalidate(self, code: str, student_level: str) -> None:
        fingerprint = _ast_fingerprint(code)
        key = f"semantic_cache:{fingerprint}:{student_level}"
        await redis_client.delete(key)


# Singleton
semantic_cache = SemanticCache()
