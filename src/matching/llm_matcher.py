"""
LLM-based matching system for clinical trial eligibility.
"""
import json
import re
from typing import Dict, List, Any, Optional
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from .prompts import (
    ELIGIBILITY_ASSESSMENT_PROMPT,
    CRITERION_EVALUATION_PROMPT,
    TRIAL_RANKING_PROMPT
)
from ..patient_generation.patient_schema import PatientProfile
from ..utils import setup_logger, OPENAI_API_KEY, LLM_MODEL, LLM_TEMPERATURE

logger = setup_logger(__name__)

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


def parse_age(age_value: Any) -> int:
    """
    Parse age value from various formats.
    
    Args:
        age_value: Age value (could be int, str like '18 Years', or None)
        
    Returns:
        Integer age value
    """
    if age_value is None or age_value == '':
        return 0
    
    if isinstance(age_value, (int, float)):
        return int(age_value)
    
    # Extract numeric value from strings like '18 Years'
    if isinstance(age_value, str):
        match = re.search(r'\d+', age_value)
        if match:
            return int(match.group())
    
    return 0


class LLMMatcher:
    """LLM-based clinical trial eligibility matcher."""
    
    def __init__(self, model: str = None, temperature: float = None):
        """
        Initialize LLM matcher.
        
        Args:
            model: LLM model name
            temperature: Sampling temperature
        """
        self.client = client
        self.model = model or LLM_MODEL
        self.temperature = temperature or LLM_TEMPERATURE
        
        if not self.client:
            logger.warning("OpenAI client not initialized. Set OPENAI_API_KEY environment variable.")
    
    def format_lab_values(self, lab_values: Dict[str, float]) -> str:
        """Format lab values for prompt."""
        return '\n'.join([f"  - {test}: {value}" for test, value in lab_values.items()])
    
    def format_vital_signs(self, vital_signs: Dict[str, float]) -> str:
        """Format vital signs for prompt."""
        return '\n'.join([f"  - {sign}: {value}" for sign, value in vital_signs.items()])
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def call_llm(self, messages: List[Dict[str, str]], max_tokens: int = 1500) -> str:
        """
        Call LLM with retry logic.
        
        Args:
            messages: List of message dictionaries
            max_tokens: Maximum tokens to generate
            
        Returns:
            LLM response text
        """
        if not self.client:
            raise ValueError("OpenAI client not initialized")
        
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=max_tokens
        )
        
        return response.choices[0].message.content.strip()
    
    def parse_json_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse JSON from LLM response.
        
        Args:
            response_text: LLM response text
            
        Returns:
            Parsed JSON dictionary
        """
        # Remove markdown code blocks if present
        response_text = re.sub(r'```json\s*|\s*```', '', response_text)
        response_text = response_text.strip()
        
        try:
            return json.loads(response_text)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}")
            logger.debug(f"Response text: {response_text}")
            return {}
    
    def evaluate_trial(self, patient: PatientProfile, trial: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate patient eligibility for a trial using LLM.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Dictionary with eligibility assessment
        """
        if not self.client:
            logger.error("Cannot evaluate trial: OpenAI client not initialized")
            return {
                'nct_id': trial.get('nct_id'),
                'eligible': None,
                'confidence': 0.0,
                'reasoning': "LLM not available",
                'matched_criteria': [],
                'failed_criteria': [],
                'uncertain_criteria': []
            }
        
        # Prepare prompt
        prompt = ELIGIBILITY_ASSESSMENT_PROMPT.format(
            trial_title=trial.get('title', 'N/A'),
            nct_id=trial.get('nct_id', 'N/A'),
            conditions=', '.join(trial.get('conditions', [])),
            eligibility_criteria=trial.get('eligibility_criteria', 'No criteria available'),
            patient_age=patient.age,
            patient_sex=patient.sex,
            patient_conditions=', '.join(patient.conditions),
            patient_medications=', '.join(patient.medications),
            lab_values=self.format_lab_values(patient.lab_values),
            vital_signs=self.format_vital_signs(patient.vital_signs),
            performance_status=patient.performance_status,
            medical_history=patient.medical_history
        )
        
        try:
            # Call LLM
            response_text = self.call_llm([
                {"role": "system", "content": "You are an expert clinical trial eligibility assessor. Always respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ])
            
            # Parse response
            result = self.parse_json_response(response_text)
            
            # Add metadata
            result['nct_id'] = trial.get('nct_id')
            result['trial_title'] = trial.get('title')
            result['model'] = self.model
            
            return result
        
        except Exception as e:
            logger.error(f"Error evaluating trial {trial.get('nct_id')}: {e}")
            return {
                'nct_id': trial.get('nct_id'),
                'trial_title': trial.get('title'),
                'eligible': None,
                'confidence': 0.0,
                'reasoning': f"Error: {str(e)}",
                'matched_criteria': [],
                'failed_criteria': [],
                'uncertain_criteria': []
            }
    
    def rank_trials(
        self,
        patient: PatientProfile,
        trials: List[Dict[str, Any]],
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Rank trials for a patient using LLM.
        
        Args:
            patient: Patient profile
            trials: List of trial information
            top_k: Number of top trials to return
            
        Returns:
            Ranked list of trials
        """
        if not self.client:
            logger.error("Cannot rank trials: OpenAI client not initialized")
            return []
        
        # Prepare patient summary
        patient_summary = f"""
Patient ID: {patient.patient_id}
Age: {patient.age} | Sex: {patient.sex}
Conditions: {', '.join(patient.conditions)}
Medications: {', '.join(patient.medications)}
ECOG Performance Status: {patient.performance_status}
"""
        
        # Prepare trials list (limit to top candidates to fit in context)
        trials_list = []
        for i, trial in enumerate(trials[:20]):  # Limit to 20 trials
            trial_summary = f"""
{i+1}. {trial.get('nct_id')} - {trial.get('title', 'N/A')[:100]}
   Conditions: {', '.join(trial.get('conditions', [])[:3])}
   Age Range: {trial.get('min_age', 0)}-{trial.get('max_age', 120)}
   Sex: {trial.get('sex', 'ALL')}
"""
            trials_list.append(trial_summary)
        
        trials_text = '\n'.join(trials_list)
        
        # Prepare prompt
        prompt = TRIAL_RANKING_PROMPT.format(
            patient_summary=patient_summary,
            trials_list=trials_text
        )
        
        try:
            # Call LLM
            response_text = self.call_llm([
                {"role": "system", "content": "You are a clinical trial matching expert. Respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ], max_tokens=2000)
            
            # Parse response
            result = self.parse_json_response(response_text)
            ranked_trials = result.get('ranked_trials', [])
            
            # Merge with full trial data
            nct_to_trial = {t.get('nct_id'): t for t in trials}
            
            full_ranked = []
            for ranked in ranked_trials[:top_k]:
                nct_id = ranked.get('nct_id')
                if nct_id in nct_to_trial:
                    trial_data = nct_to_trial[nct_id].copy()
                    trial_data['rank'] = ranked.get('rank')
                    trial_data['match_score'] = ranked.get('match_score', 0) / 100.0  # Normalize
                    trial_data['justification'] = ranked.get('justification', '')
                    full_ranked.append(trial_data)
            
            return full_ranked
        
        except Exception as e:
            logger.error(f"Error ranking trials: {e}")
            return trials[:top_k]  # Return original order as fallback
    
    def find_matching_trials(
        self,
        patient: PatientProfile,
        trials: List[Dict[str, Any]],
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Find and rank matching trials for a patient.
        
        Args:
            patient: Patient profile
            trials: List of trial information
            top_k: Number of top trials to return
            
        Returns:
            List of trial matches with scores
        """
        logger.info(f"Finding LLM-based matches for patient {patient.patient_id}")
        
        # First, do a quick filtering based on basic criteria
        filtered_trials = []
        for trial in trials:
            min_age = parse_age(trial.get('min_age', 0))
            max_age = parse_age(trial.get('max_age', 120))
            sex = trial.get('sex', 'ALL')
            
            # Basic filtering
            if min_age <= patient.age <= max_age:
                if sex == 'ALL' or sex == patient.sex:
                    filtered_trials.append(trial)
        
        logger.info(f"Filtered to {len(filtered_trials)} trials based on basic criteria")
        
        # If too many trials, sample or use ranking
        if len(filtered_trials) > 50:
            # Use LLM to rank top candidates
            ranked = self.rank_trials(patient, filtered_trials, top_k=min(20, top_k * 2))
            trials_to_evaluate = ranked
        else:
            trials_to_evaluate = filtered_trials[:min(20, len(filtered_trials))]
        
        # Detailed evaluation of top candidates
        results = []
        for trial in trials_to_evaluate:
            evaluation = self.evaluate_trial(patient, trial)
            results.append(evaluation)
        
        # Sort by eligibility and confidence
        results.sort(
            key=lambda x: (
                x.get('eligible', False) if x.get('eligible') is not None else False,
                x.get('confidence', 0.0)
            ),
            reverse=True
        )
        
        return results[:top_k]
