"""
Newsroom Debate Coordinator:
Orchestrates cross-beat peer debate among the 3 specialized journalists
and applies flexible Top-5 selection with Insurance priority weighting.
"""

from typing import List, Dict, Any, Tuple
from wittyweights.schemas import (
    JournalistPitch,
    ChallengerEvaluation,
    PeerDebateChallenge,
    RankedStory,
    BeatName
)
from wittyweights.agents.so_what import SoWhatAgent


class NewsroomDebateCoordinator:
    """
    Coordinates the 4-phase debate protocol:
    1. Collects pitches from all 3 beat journalists
    2. Runs 'So What?' Challenger cross-examination
    3. Runs Adversarial Cross-Beat Peer Review
    4. Flexibly selects the Top 5 stories based on composite score & priority weighting
    """

    INSURANCE_PRIORITY_BONUS = 0.03
    MAX_PER_BEAT = 2

    def __init__(self, max_per_beat: int = MAX_PER_BEAT):
        self.so_what_agent = SoWhatAgent()
        self.max_per_beat = max_per_beat

    def _generate_peer_challenge(
        self,
        pitch: JournalistPitch,
        eval_data: ChallengerEvaluation
    ) -> PeerDebateChallenge:
        """
        Simulates peer challenge from competing beat reporters.
        - Systems reporter challenges Model dev on latency/deployability
        - Insurance reporter challenges Systems on business ROI
        - Model reporter challenges Insurance on architectural novelty
        """
        beat = pitch.beat
        text_lower = pitch.draft_summary.lower()

        if beat == "model_dev_optimization":
            challenger_beat = "systems_architecture"
            challenger_name = "Systems & Architecture Reporter"
            critique = "Can an engineering team deploy this without 16 H100s or massive webhook latency spikes?"
            defense = "Yes; distilled active parameters and optimized kernel runtimes keep serving within commodity GPU constraints."
            delta = 0.04

        elif beat == "systems_architecture":
            challenger_beat = "insurance_fintech"
            challenger_name = "Insurance & FinTech Reporter"
            critique = "Does this save actual business dollars or is it just developer tooling?"
            defense = "Directly slashes cloud inference spend and prevents developer downtime, saving millions annually in infrastructure costs."
            delta = 0.04

        else:  # insurance_fintech
            challenger_beat = "model_dev_optimization"
            challenger_name = "Model Dev & Optimization Reporter"
            critique = "Is this genuine multimodal AI reasoning, or legacy heuristics wrapped in an LLM prompt?"
            defense = "Couples fine-tuned segmentation models with deterministic actuarial tables and sensor telemetry; zero prompt guessing."
            delta = 0.05  # Strong defense on domain guardrails

        return PeerDebateChallenge(
            from_beat=challenger_beat,
            to_pitch_id=pitch.pitch_id,
            challenger_name=challenger_name,
            challenge_critique=critique,
            journalist_defense=defense,
            score_delta=delta
        )

    def conduct_debate_and_select(
        self,
        pitches: List[JournalistPitch]
    ) -> Tuple[List[RankedStory], List[ChallengerEvaluation], Dict[str, int]]:
        """
        Executes cross-examination, peer debate, and flexible Top-5 selection.
        """
        evaluations: List[ChallengerEvaluation] = []
        ranked_pool: List[RankedStory] = []

        for pitch in pitches:
            eval_data = self.so_what_agent.evaluate_pitch(pitch)
            evaluations.append(eval_data)

            if eval_data.vetoed:
                continue

            peer_challenge = self._generate_peer_challenge(pitch, eval_data)

            # Priority Weighting:
            # Insurance receives a modest tie-breaker bonus (+0.03) while soft beat caps
            # keep all three beats competitive in the Top 5.
            insurance_priority_bonus = self.INSURANCE_PRIORITY_BONUS if pitch.beat == "insurance_fintech" else 0.0

            # Composite Score:
            # 30% Beat Relevance + 45% Pragmatism/Evidence + 15% Debate Defense + Priority Bonus
            composite = (
                (0.30 * pitch.beat_relevance_score) +
                (0.45 * eval_data.pragmatism_score) +
                (0.15 * (0.80 + peer_challenge.score_delta)) +
                insurance_priority_bonus
            )
            composite = round(min(1.0, composite), 3)

            ranked_pool.append(
                RankedStory(
                    pitch=pitch,
                    challenger_eval=eval_data,
                    peer_challenges=[peer_challenge],
                    composite_score=composite,
                    rank=0,
                    selected_for_top_5=False
                )
            )

        # Flexible Top 5 Selection with soft per-beat cap (max 2 per beat, overflow fallback)
        ranked_pool.sort(key=lambda s: s.composite_score, reverse=True)

        top_5: List[RankedStory] = []
        overflow: List[RankedStory] = []
        beat_breakdown: Dict[str, int] = {
            "systems_architecture": 0,
            "insurance_fintech": 0,
            "model_dev_optimization": 0
        }

        for story in ranked_pool:
            if len(top_5) < 5 and beat_breakdown[story.pitch.beat] < self.max_per_beat:
                top_5.append(story)
                beat_breakdown[story.pitch.beat] += 1
            else:
                overflow.append(story)

        # Fill any remaining slots if fewer than 5 stories cleared the per-beat cap
        for story in overflow:
            if len(top_5) >= 5:
                break
            top_5.append(story)
            beat_breakdown[story.pitch.beat] += 1

        for idx, story in enumerate(top_5, 1):
            story.rank = idx
            story.selected_for_top_5 = True

        return top_5, evaluations, beat_breakdown
