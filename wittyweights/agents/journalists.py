"""
Specialized Beat Journalists for WittyWeights:
1. Systems & Architecture Reporter
2. Insurance & FinTech Reporter (Top Priority)
3. Model Dev & Optimization Reporter
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple
from wittyweights.schemas import RawItem, JournalistPitch, BeatName


@dataclass(frozen=True)
class BeatCriteria:
    """Declarative search and scoring configuration for a journalist beat."""

    primary_keywords: Tuple[str, ...]
    secondary_keywords: Tuple[str, ...]
    priority_keywords: Tuple[str, ...] = ()
    base_depth: float = 0.35
    priority_bonus: float = 0.0
    default_badge: str = "Technical Report"
    thesis_focus: str = "production AI engineering"


class BaseJournalist:
    """Base class providing shared metric extraction, signal matching, and scoring."""

    LOW_REPUTATION_THRESHOLD = 0.6
    BUZZ_PHRASES: Tuple[str, ...] = (
        "auto-comment",
        "engagement algorithm",
        "growth hack",
        "prompt wrapper",
        "scrape your feed",
        "great insights!",
    )
    METRIC_PATTERNS: Tuple[str, ...] = (
        r"(\d+(?:\.\d+)?%\s+(?:drop|reduction|cut|increase|lift|surge|gain|fewer\s+[a-zA-Z-]+|lower\s+[a-zA-Z-]+|higher\s+[a-zA-Z-]+|straight-through(?:\s+processing)?|precision|accuracy|perplexity(?:\s+degradation)?))",
        r"(\b(?:cut|cutting|reduc(?:e|ed|ing)|lift(?:ed|ing)?|improv(?:e|ed|ing)|slash(?:ed|ing)?)\b[^.,;]{1,28}\bby\s+\d+(?:\.\d+)?%)",
        r"(\$\d+(?:\.\d+)?(?:M|B|K)\s+(?:saved|annually|in\s+(?:dispute|claim|fraud|annual)[a-zA-Z\s]{0,12}|dispute[a-zA-Z\s]{0,10}|claims[a-zA-Z\s]{0,10}))",
        r"(from\s+\d+\s+(?:days?|hours?)\s+to\s+\d+[-\s](?:seconds?|minutes?|hours?))",
        r"(\d+[-\s](?:second|minute|hour)s?(?:\s+(?:adjudication|settlement|appraisal|triage|payout|deep dive))?)",
        r"(sub[-\s]?\d+(?:\.\d+)?[-\s]?(?:ms|microsecond|µs|us)(?:\s+p\d+)?(?:\s+latency)?)",
        r"(under\s+\d+(?:\.\d+)?\s*(?:ms|microseconds?|µs|us)(?:\s+p\d+)?)",
        r"(\d+(?:\.\d+)?x\s+(?:speedup|throughput|faster|larger|pre-training|reduction))",
        r"(\d+(?:\.\d+)?[BMK]\s+(?:active\s+)?parameters)",
    )

    def __init__(self, beat: BeatName, title: str, criteria: BeatCriteria, max_pitches: int = 5):
        self.beat = beat
        self.title = title
        self.criteria = criteria
        self.max_pitches = max_pitches

    def _extract_metric(self, text: str) -> Optional[str]:
        """Extract the first concise, verified production metric from text."""
        for pattern in self.METRIC_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                res = match.group(1).strip()
                if len(res) < 48:
                    return res
        return None

    def _match_keywords(self, text_lower: str, keywords: Tuple[str, ...]) -> List[str]:
        """Match domain terms on word boundaries (allowing spaces/hyphens and basic plurals)."""
        matched: List[str] = []
        for kw in keywords:
            escaped = re.escape(kw).replace(r"\ ", r"[-\s]+")
            pattern = rf"\b{escaped}(?:s|es)?\b"
            if re.search(pattern, text_lower):
                matched.append(kw)
        return matched

    def _low_signal_reason(self, item: RawItem, text_lower: str) -> Optional[str]:
        """Return a reason string when an item fails credibility or anti-buzz checks."""
        if item.reputation_weight < self.LOW_REPUTATION_THRESHOLD:
            return f"low source reputation ({item.reputation_weight:.2f})"
        for phrase in self.BUZZ_PHRASES:
            if phrase in text_lower:
                return f"buzz/spam indicator ('{phrase}')"
        return None

    def _media_badge(self, item: RawItem) -> str:
        if item.media_type == "video_talk":
            return "🎥 Video Deep Dive"
        return self.criteria.default_badge

    def _evaluate_item(self, item: RawItem) -> JournalistPitch:
        full_text = f"{item.title} {item.summary} {item.raw_content or ''}".strip()
        text_lower = full_text.lower()
        metric = self._extract_metric(full_text)

        low_signal_reason = self._low_signal_reason(item, text_lower)
        primary_hits = self._match_keywords(text_lower, self.criteria.primary_keywords)
        secondary_hits = self._match_keywords(text_lower, self.criteria.secondary_keywords)
        priority_hits = self._match_keywords(text_lower, self.criteria.priority_keywords)

        if low_signal_reason:
            depth_score = 0.2
            evidence = f"Flagged by {self.title}: {low_signal_reason}; lacks verified production signals."
            thesis = "Insufficient engineering depth or source credibility for production coverage."
        else:
            depth_score = self.criteria.base_depth
            core_hits = list(dict.fromkeys(priority_hits + primary_hits))
            if core_hits:
                depth_score += min(0.30, 0.20 + 0.05 * (len(core_hits) - 1))
            if secondary_hits:
                depth_score += min(0.15, 0.10 + 0.05 * (len(secondary_hits) - 1))
            if priority_hits:
                depth_score += self.criteria.priority_bonus
            if metric:
                depth_score += 0.15
            depth_score = min(1.0, depth_score)

            all_signals = list(dict.fromkeys(priority_hits + primary_hits + secondary_hits))
            signals_str = ", ".join(all_signals[:5]) if all_signals else "general domain reporting"
            metric_str = f"Verified metric: {metric}." if metric else "No quantified production metric extracted."

            evidence = f"{item.source_name} ({item.source_category}) — signals: {signals_str}. {metric_str}"
            if all_signals and metric:
                thesis = f"Demonstrates {self.criteria.thesis_focus} via {', '.join(all_signals[:3])} ({metric})."
            elif all_signals:
                thesis = f"Applies {self.criteria.thesis_focus} using {', '.join(all_signals[:3])}."
            else:
                thesis = f"Covers {self.criteria.thesis_focus} from {item.source_name}."

        score = round(min(1.0, (depth_score * 0.7) + (item.reputation_weight * 0.3)), 3)

        return JournalistPitch(
            pitch_id=item.id,
            beat=self.beat,
            journalist_title=self.title,
            headline=item.title,
            canonical_url=item.url,
            source_name=item.source_name,
            media_badge=self._media_badge(item),
            production_metric=metric,
            hard_evidence=evidence,
            beat_relevance_score=score,
            draft_summary=f"{item.summary.strip()} {item.raw_content or ''}".strip(),
            initial_thesis=thesis,
        )

    def pitch_stories(self, items: List[RawItem]) -> List[JournalistPitch]:
        filtered = [i for i in items if i.target_beat == self.beat]
        pitches = [self._evaluate_item(item) for item in filtered]
        pitches.sort(key=lambda p: p.beat_relevance_score, reverse=True)
        return pitches[:self.max_pitches]


class SystemsArchitectJournalist(BaseJournalist):
    """
    Beat 1: Systems & Architecture.
    Fights for concrete code, AST parsing, compiler loops, Merkle-tree RAG,
    sub-second latency, and GPU serving stacks.
    """

    CRITERIA = BeatCriteria(
        primary_keywords=(
            "ast",
            "lsp",
            "compiler",
            "typechecker",
            "merkle",
            "sqlite",
            "quantization",
            "product quantization",
            "simd",
            "avx-512",
            "zero-allocation",
            "state machine",
            "diff validator",
            "cold start",
            "cuda",
            "triton",
            "kernel",
        ),
        secondary_keywords=(
            "sub-50ms",
            "latency",
            "throughput",
            "p95",
            "p99",
            "vector",
            "embedding",
            "indexing",
            "tree-sitter",
            "cache",
            "sandbox",
        ),
        base_depth=0.35,
        default_badge="📐 Architecture Blueprint",
        thesis_focus="verifiable systems and inference architecture",
    )

    def __init__(self, max_pitches: int = 5):
        super().__init__(
            beat="systems_architecture",
            title="Systems & Architecture Reporter",
            criteria=self.CRITERIA,
            max_pitches=max_pitches,
        )


class InsuranceFintechJournalist(BaseJournalist):
    """
    Beat 2: Insurance & FinTech (Top Priority).
    Fights for real-dollar ROI: FNOL claim settlements, collision vision models,
    underwriting loss-runs, parametric risk, fraud detection, and compliance state machines.
    """

    CRITERIA = BeatCriteria(
        primary_keywords=(
            "telematics",
            "actuarial",
            "state machine",
            "fraud",
            "chargeback",
            "dispute",
            "settlement",
            "straight-through",
            "solvency",
            "compliance",
            "risk model",
            "adjudication",
            "audit",
        ),
        secondary_keywords=(
            "pii",
            "webhook",
            "parts catalog",
            "rating table",
            "segmentation",
            "elevation",
            "backscatter",
            "inundation",
            "simd",
            "zero-allocation",
        ),
        priority_keywords=(
            "insurance",
            "insurtech",
            "reinsurance",
            "fnol",
            "claim",
            "collision",
            "underwriting",
            "loss run",
            "loss ratio",
            "parametric",
            "sar",
            "synthetic aperture radar",
            "catastrophe",
            "appraisal",
        ),
        base_depth=0.35,
        priority_bonus=0.10,
        default_badge="🏢 Production Case Study",
        thesis_focus="high-ROI insurance and regulated financial automation",
    )

    def __init__(self, max_pitches: int = 5):
        super().__init__(
            beat="insurance_fintech",
            title="Insurance & FinTech Lead Reporter",
            criteria=self.CRITERIA,
            max_pitches=max_pitches,
        )


class ModelDevJournalist(BaseJournalist):
    """
    Beat 3: Model Dev & Optimization.
    Fights for true algorithmic leaps: RL from verifiable rewards (RLVR),
    test-time compute search, FP4/FP8 quantization, MoE routing, and state-space models.
    """

    CRITERIA = BeatCriteria(
        primary_keywords=(
            "rlvr",
            "verifiable reward",
            "test-time",
            "mcts",
            "prm",
            "reward model",
            "fp4",
            "fp8",
            "quantization",
            "moe",
            "mixture-of-experts",
            "state space",
            "ssm",
            "mamba",
            "tensorrt",
            "flashattention",
            "kv cache",
            "speculative decoding",
        ),
        secondary_keywords=(
            "flop",
            "throughput",
            "perplexity",
            "open weights",
            "apache 2.0",
            "prompt caching",
            "context caching",
            "active parameters",
            "tensor core",
            "blackwell",
            "search",
        ),
        base_depth=0.35,
        default_badge="🔬 Frontier Optimization",
        thesis_focus="inference economics and algorithmic capability scaling",
    )

    def __init__(self, max_pitches: int = 5):
        super().__init__(
            beat="model_dev_optimization",
            title="Model Dev & Optimization Reporter",
            criteria=self.CRITERIA,
            max_pitches=max_pitches,
        )
