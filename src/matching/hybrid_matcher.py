"""
Hybrid matching system combining Neo4j graph retrieval with LLM reasoning.
"""
from typing import List, Dict, Any
from ..knowledge_graph.neo4j_client import Neo4jClient
from .rule_matcher import RuleBasedMatcher
from .llm_matcher import LLMMatcher
from ..patient_generation.patient_schema import PatientProfile
from ..utils import setup_logger, CONFIG

logger = setup_logger(__name__)


class HybridMatcher:
    """Hybrid matcher combining graph-based retrieval and LLM reasoning."""
    
    def __init__(self, neo4j_client: Neo4jClient = None, use_llm: bool = True):
        """
        Initialize hybrid matcher.
        
        Args:
            neo4j_client: Neo4j client instance
            use_llm: Whether to use LLM for re-ranking
        """
        self.neo4j_client = neo4j_client or Neo4jClient()
        self.rule_matcher = RuleBasedMatcher()
        self.llm_matcher = LLMMatcher() if use_llm else None
        self.use_llm = use_llm
        
        # Configuration
        self.retrieval_top_k = CONFIG['matching']['retrieval_top_k']
        self.ranking_top_k = CONFIG['matching']['ranking_top_k']
    
    def retrieve_candidate_trials(self, patient: PatientProfile) -> List[Dict[str, Any]]:
        """
        Retrieve candidate trials from knowledge graph.
        
        Args:
            patient: Patient profile
            
        Returns:
            List of candidate trials
        """
        logger.info(f"Retrieving candidate trials for patient {patient.patient_id}")
        
        candidates = []
        seen_nct_ids = set()
        
        # Strategy 1: Find trials by patient conditions
        for condition in patient.conditions:
            query = """
            MATCH (t:Trial)-[:HAS_CONDITION]->(c:Condition)
            WHERE toLower(c.name) CONTAINS toLower($condition)
            AND $age >= t.min_age AND $age <= t.max_age
            AND (t.sex = 'ALL' OR t.sex = $sex)
            RETURN t.nct_id as nct_id, t.title as title, t.status as status,
                   t.min_age as min_age, t.max_age as max_age, t.sex as sex,
                   t.brief_summary as brief_summary,
                   collect(DISTINCT c.name) as conditions
            LIMIT 10
            """
            
            results = self.neo4j_client.execute_query(query, {
                'condition': condition,
                'age': patient.age,
                'sex': patient.sex
            })
            
            for result in results:
                nct_id = result['nct_id']
                if nct_id not in seen_nct_ids:
                    candidates.append(result)
                    seen_nct_ids.add(nct_id)
        
        # Strategy 2: Find trials with compatible age/sex (if not enough candidates)
        if len(candidates) < self.retrieval_top_k:
            query = """
            MATCH (t:Trial)
            WHERE $age >= t.min_age AND $age <= t.max_age
            AND (t.sex = 'ALL' OR t.sex = $sex)
            OPTIONAL MATCH (t)-[:HAS_CONDITION]->(c:Condition)
            RETURN t.nct_id as nct_id, t.title as title, t.status as status,
                   t.min_age as min_age, t.max_age as max_age, t.sex as sex,
                   t.brief_summary as brief_summary,
                   collect(DISTINCT c.name) as conditions
            LIMIT $limit
            """
            
            results = self.neo4j_client.execute_query(query, {
                'age': patient.age,
                'sex': patient.sex,
                'limit': self.retrieval_top_k - len(candidates)
            })
            
            for result in results:
                nct_id = result['nct_id']
                if nct_id not in seen_nct_ids:
                    candidates.append(result)
                    seen_nct_ids.add(nct_id)
        
        logger.info(f"Retrieved {len(candidates)} candidate trials from graph")
        return candidates[:self.retrieval_top_k]
    
    def get_full_trial_data(self, nct_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Get full trial data including eligibility criteria.
        
        Args:
            nct_ids: List of NCT IDs
            
        Returns:
            List of full trial data
        """
        trials = []
        
        for nct_id in nct_ids:
            query = """
            MATCH (t:Trial {nct_id: $nct_id})
            OPTIONAL MATCH (t)-[:HAS_CONDITION]->(c:Condition)
            OPTIONAL MATCH (t)-[:REQUIRES_INTERVENTION]->(i:Intervention)
            OPTIONAL MATCH (t)-[:HAS_CRITERION]->(cr:EligibilityCriterion)
            RETURN t.nct_id as nct_id, t.title as title, t.status as status,
                   t.min_age as min_age, t.max_age as max_age, t.sex as sex,
                   t.brief_summary as brief_summary, t.sponsor as sponsor,
                   collect(DISTINCT c.name) as conditions,
                   collect(DISTINCT {name: i.name, type: i.type}) as interventions,
                   collect(DISTINCT {id: cr.criterion_id, type: cr.type, 
                                    text: cr.text, category: cr.category}) as criteria
            """
            
            result = self.neo4j_client.execute_query(query, {'nct_id': nct_id})
            
            if result:
                trial_data = result[0]
                
                # Reconstruct eligibility criteria text
                inclusion_criteria = [c['text'] for c in trial_data.get('criteria', []) 
                                     if c['type'] == 'inclusion']
                exclusion_criteria = [c['text'] for c in trial_data.get('criteria', []) 
                                     if c['type'] == 'exclusion']
                
                eligibility_text = ""
                if inclusion_criteria:
                    eligibility_text += "Inclusion Criteria:\n" + "\n".join(
                        f"- {c}" for c in inclusion_criteria)
                if exclusion_criteria:
                    eligibility_text += "\n\nExclusion Criteria:\n" + "\n".join(
                        f"- {c}" for c in exclusion_criteria)
                
                trial_data['eligibility_criteria'] = eligibility_text
                trials.append(trial_data)
        
        return trials
    
    def find_matching_trials(
        self,
        patient: PatientProfile,
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        Find matching trials using hybrid approach.
        
        Args:
            patient: Patient profile
            top_k: Number of top trials to return
            
        Returns:
            List of ranked trial matches
        """
        if top_k is None:
            top_k = self.ranking_top_k
        
        logger.info(f"Finding matches for patient {patient.patient_id} using hybrid approach")
        
        # Step 1: Graph-based retrieval
        candidate_trials_summary = self.retrieve_candidate_trials(patient)
        
        if not candidate_trials_summary:
            logger.warning(f"No candidate trials found for patient {patient.patient_id}")
            return []
        
        # Step 2: Get full trial data
        nct_ids = [t['nct_id'] for t in candidate_trials_summary]
        full_trials = self.get_full_trial_data(nct_ids)
        
        logger.info(f"Retrieved full data for {len(full_trials)} trials")
        
        # Step 3: Rule-based filtering and scoring
        rule_results = []
        for trial in full_trials:
            evaluation = self.rule_matcher.evaluate_trial(patient, trial)
            if evaluation['match_score'] > 0:  # Keep trials with some relevance
                rule_results.append({
                    'trial': trial,
                    'rule_evaluation': evaluation
                })
        
        logger.info(f"Rule-based filtering: {len(rule_results)} trials passed")
        
        # Step 4: LLM-based re-ranking (if enabled)
        if self.use_llm and self.llm_matcher and rule_results:
            # Extract trials for LLM evaluation
            trials_for_llm = [r['trial'] for r in rule_results[:20]]  # Limit to top 20
            
            llm_results = []
            for trial in trials_for_llm:
                llm_evaluation = self.llm_matcher.evaluate_trial(patient, trial)
                
                # Find corresponding rule evaluation
                rule_eval = next((r['rule_evaluation'] for r in rule_results 
                                 if r['trial']['nct_id'] == trial['nct_id']), None)
                
                # Combine scores
                rule_score = rule_eval['match_score'] if rule_eval else 0.0
                llm_confidence = llm_evaluation.get('confidence', 0.0)
                
                # Weighted combination: 40% rule-based, 60% LLM
                combined_score = 0.4 * rule_score + 0.6 * llm_confidence
                
                llm_results.append({
                    'nct_id': trial['nct_id'],
                    'trial_title': trial['title'],
                    'trial': trial,
                    'rule_evaluation': rule_eval,
                    'llm_evaluation': llm_evaluation,
                    'combined_score': combined_score,
                    'eligible': llm_evaluation.get('eligible'),
                    'confidence': llm_confidence,
                    'reasoning': llm_evaluation.get('reasoning', '')
                })
            
            # Sort by combined score
            llm_results.sort(key=lambda x: x['combined_score'], reverse=True)
            final_results = llm_results[:top_k]
        
        else:
            # Use only rule-based results
            final_results = []
            for r in rule_results:
                final_results.append({
                    'nct_id': r['trial']['nct_id'],
                    'trial_title': r['trial']['title'],
                    'trial': r['trial'],
                    'rule_evaluation': r['rule_evaluation'],
                    'combined_score': r['rule_evaluation']['match_score'],
                    'eligible': r['rule_evaluation']['eligible'],
                    'confidence': r['rule_evaluation']['confidence']
                })
            
            final_results.sort(key=lambda x: x['combined_score'], reverse=True)
            final_results = final_results[:top_k]
        
        logger.info(f"Returning {len(final_results)} ranked trials")
        return final_results
    
    def close(self):
        """Close database connection."""
        if self.neo4j_client:
            self.neo4j_client.close()
