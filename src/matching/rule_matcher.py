"""
Rule-based matching system for clinical trial eligibility.
"""
import re
from typing import Dict, List, Any, Tuple
from ..patient_generation.patient_schema import PatientProfile
from ..utils import setup_logger

logger = setup_logger(__name__)


class RuleBasedMatcher:
    """Rule-based clinical trial eligibility matcher."""
    
    def __init__(self):
        """Initialize the rule-based matcher."""
        pass
    
    def check_age_eligibility(self, patient: PatientProfile, trial: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check age eligibility.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Tuple of (is_eligible, reason)
        """
        min_age = trial.get('min_age', 0)
        max_age = trial.get('max_age', 120)
        
        # Helper function to parse age values like "18 Years" or "65" to int
        def parse_age(age_value):
            if isinstance(age_value, str):
                # Extract numeric part from strings like "18 Years", "65 Years", etc.
                import re
                match = re.search(r'\d+', age_value)
                return int(match.group()) if match else 0
            return int(age_value) if age_value else 0
        
        # Convert to int to handle both string and int types
        patient_age = parse_age(patient.age)
        min_age = parse_age(min_age)
        max_age = parse_age(max_age) if max_age else 120
        
        # Handle bad data where min > max (swap them)
        if min_age > max_age:
            min_age, max_age = max_age, min_age
        
        # Be slightly more lenient - accept if within 2 years of range
        buffer = 2
        if (min_age - buffer) <= patient_age <= (max_age + buffer):
            if min_age <= patient_age <= max_age:
                return True, f"Age {patient_age} is within range [{min_age}, {max_age}]"
            else:
                return True, f"Age {patient_age} is near range [{min_age}, {max_age}] (within buffer)"
        else:
            return False, f"Age {patient_age} is outside range [{min_age}, {max_age}]"
    
    def check_sex_eligibility(self, patient: PatientProfile, trial: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check sex eligibility.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Tuple of (is_eligible, reason)
        """
        required_sex = trial.get('sex', 'ALL')
        
        if required_sex == 'ALL' or patient.sex == required_sex:
            return True, f"Sex {patient.sex} matches requirement"
        else:
            return False, f"Sex {patient.sex} does not match requirement {required_sex}"
    
    def check_condition_match(self, patient: PatientProfile, trial: Dict[str, Any]) -> Tuple[bool, str, float]:
        """
        Check if patient has conditions relevant to the trial.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Tuple of (has_match, reason, match_score)
        """
        trial_conditions = [c.lower() for c in trial.get('conditions', [])]
        patient_conditions = [c.lower() for c in patient.conditions]
        
        if not trial_conditions:
            return True, "No specific conditions required", 1.0
        
        # Check for exact matches
        exact_matches = set(trial_conditions) & set(patient_conditions)
        if exact_matches:
            match_score = len(exact_matches) / len(trial_conditions)
            return True, f"Patient has matching conditions: {', '.join(exact_matches)}", match_score
        
        # Check for partial matches (keywords) - MORE LENIENT
        partial_matches = []
        # Common medical term equivalents
        equivalents = {
            'diabetes': ['diabetic', 'dm', 't1d', 't2d', 'hyperglycemia'],
            'cancer': ['carcinoma', 'tumor', 'neoplasm', 'malignancy', 'oncology'],
            'lung': ['pulmonary', 'respiratory', 'nsclc', 'sclc'],
            'heart': ['cardiac', 'cardiovascular', 'coronary'],
        }
        
        for trial_cond in trial_conditions:
            for patient_cond in patient_conditions:
                # Simple keyword matching
                trial_keywords = set(trial_cond.split())
                patient_keywords = set(patient_cond.split())
                common_keywords = trial_keywords & patient_keywords
                
                # Direct keyword match
                if len(common_keywords) >= 1:
                    partial_matches.append((trial_cond, patient_cond))
                    continue
                
                # Check medical term equivalents
                for base_term, synonyms in equivalents.items():
                    trial_has_term = base_term in trial_cond or any(syn in trial_cond for syn in synonyms)
                    patient_has_term = base_term in patient_cond or any(syn in patient_cond for syn in synonyms)
                    if trial_has_term and patient_has_term:
                        partial_matches.append((trial_cond, patient_cond))
                        break
        
        if partial_matches:
            match_score = len(partial_matches) / len(trial_conditions) * 0.7  # Lower score for partial
            matches_str = ', '.join([f"{t}~{p}" for t, p in partial_matches[:2]])  # Show first 2
            return True, f"Patient has related conditions: {matches_str}", match_score
        
        # No match found - be strict
        return False, "No matching conditions found", 0.0
    
    def check_ecog_status(self, patient: PatientProfile, trial: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check ECOG performance status eligibility.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Tuple of (is_eligible, reason)
        """
        eligibility_text = trial.get('eligibility_criteria', '').lower()
        
        # Extract ECOG requirement from text (common patterns)
        ecog_patterns = [
            r'ecog.*?(?:≤|<=|of)\s*([0-2])',
            r'performance\s+status.*?(?:≤|<=|of)\s*([0-2])',
            r'ecog.*?status.*?([0-2])'
        ]
        
        required_ecog = None
        for pattern in ecog_patterns:
            match = re.search(pattern, eligibility_text)
            if match:
                required_ecog = int(match.group(1))
                break
        
        # If no ECOG requirement found, assume patient qualifies
        if required_ecog is None:
            return True, "No ECOG requirement specified"
        
        # Get patient's ECOG status
        patient_ecog = patient.performance_status
        if isinstance(patient_ecog, dict):
            patient_ecog = patient_ecog.get('ecog', 0)
        
        # Check if patient meets requirement
        if patient_ecog <= required_ecog:
            return True, f"ECOG {patient_ecog} meets requirement (≤{required_ecog})"
        else:
            return False, f"ECOG {patient_ecog} exceeds requirement (≤{required_ecog})"
    
    def check_pregnancy_exclusion(self, patient: PatientProfile, trial: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check pregnancy exclusion criteria.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Tuple of (is_eligible, reason)
        """
        eligibility_text = trial.get('eligibility_criteria', '').lower()
        
        # Check if pregnancy is mentioned as exclusion
        pregnancy_exclusion_patterns = [
            r'pregnant women.*excluded',
            r'pregnancy.*exclusion',
            r'must not be pregnant',
            r'cannot be pregnant',
            r'negative pregnancy test'
        ]
        
        has_pregnancy_exclusion = any(
            re.search(pattern, eligibility_text) 
            for pattern in pregnancy_exclusion_patterns
        )
        
        if has_pregnancy_exclusion and patient.pregnancy_status:
            return False, "Patient is pregnant and trial excludes pregnancy"
        
        return True, "Pregnancy status is acceptable"
    
    def check_lab_value_criterion(self, patient: PatientProfile, criterion_text: str) -> Tuple[bool, str]:
        """
        Check lab value criteria (simplified rule-based).
        
        Args:
            patient: Patient profile
            criterion_text: Criterion text
            
        Returns:
            Tuple of (is_eligible, reason)
        """
        text_lower = criterion_text.lower()
        
        # Hemoglobin criteria
        if 'hemoglobin' in text_lower or 'hgb' in text_lower:
            patient_hgb = patient.lab_values.get('hemoglobin')
            if not patient_hgb:
                return None, "Hemoglobin value not available"
            
            # Try to extract threshold
            match = re.search(r'(?:>=|>|≥)\s*(\d+(?:\.\d+)?)', text_lower)
            if match:
                threshold = float(match.group(1))
                if patient_hgb >= threshold:
                    return True, f"Hemoglobin {patient_hgb} >= {threshold}"
                else:
                    return False, f"Hemoglobin {patient_hgb} < {threshold}"
        
        # Creatinine criteria
        if 'creatinine' in text_lower:
            patient_creat = patient.lab_values.get('creatinine')
            if not patient_creat:
                return None, "Creatinine value not available"
            
            # Try to extract threshold
            match = re.search(r'(?:<=|<|≤)\s*(\d+(?:\.\d+)?)', text_lower)
            if match:
                threshold = float(match.group(1))
                if patient_creat <= threshold:
                    return True, f"Creatinine {patient_creat} <= {threshold}"
                else:
                    return False, f"Creatinine {patient_creat} > {threshold}"
        
        # If we can't parse it, return uncertain
        return None, "Cannot determine lab value eligibility from text"
    
    def evaluate_trial(self, patient: PatientProfile, trial: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate patient eligibility for a trial.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Dictionary with eligibility assessment
        """
        results = {
            'nct_id': trial.get('nct_id'),
            'trial_title': trial.get('title'),
            'eligible': True,
            'confidence': 1.0,
            'passed_checks': [],
            'failed_checks': [],
            'match_score': 0.0,
            'checks': {}  # Structured check results for detailed logging
        }
        
        # Age check
        age_eligible, age_reason = self.check_age_eligibility(patient, trial)
        results['checks']['age'] = {'passed': age_eligible, 'reason': age_reason}
        if age_eligible:
            results['passed_checks'].append(f"Age: {age_reason}")
        else:
            results['failed_checks'].append(f"Age: {age_reason}")
            results['eligible'] = False
        
        # Sex check
        sex_eligible, sex_reason = self.check_sex_eligibility(patient, trial)
        results['checks']['sex'] = {'passed': sex_eligible, 'reason': sex_reason}
        if sex_eligible:
            results['passed_checks'].append(f"Sex: {sex_reason}")
        else:
            results['failed_checks'].append(f"Sex: {sex_reason}")
            results['eligible'] = False
        
        # Condition match
        cond_match, cond_reason, match_score = self.check_condition_match(patient, trial)
        results['match_score'] = match_score
        results['checks']['condition'] = {'passed': cond_match, 'reason': cond_reason, 'score': match_score}
        if cond_match:
            results['passed_checks'].append(f"Condition: {cond_reason}")
        else:
            results['failed_checks'].append(f"Condition: {cond_reason}")
            results['eligible'] = False
        
        # ECOG performance status check
        ecog_eligible, ecog_reason = self.check_ecog_status(patient, trial)
        results['checks']['ecog'] = {'passed': ecog_eligible, 'reason': ecog_reason}
        if ecog_eligible:
            results['passed_checks'].append(f"ECOG: {ecog_reason}")
        else:
            results['failed_checks'].append(f"ECOG: {ecog_reason}")
            results['eligible'] = False
        
        # Pregnancy check
        preg_eligible, preg_reason = self.check_pregnancy_exclusion(patient, trial)
        results['checks']['pregnancy'] = {'passed': preg_eligible, 'reason': preg_reason}
        if preg_eligible:
            results['passed_checks'].append(f"Pregnancy: {preg_reason}")
        else:
            results['failed_checks'].append(f"Pregnancy: {preg_reason}")
            results['eligible'] = False
        
        # Adjust confidence based on checks
        total_checks = len(results['passed_checks']) + len(results['failed_checks'])
        if total_checks > 0:
            results['confidence'] = len(results['passed_checks']) / total_checks
        
        return results
    
    def find_matching_trials(
        self,
        patient: PatientProfile,
        trials: List[Dict[str, Any]],
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Find matching trials for a patient.
        
        Args:
            patient: Patient profile
            trials: List of trial information
            top_k: Number of top trials to return
            
        Returns:
            List of trial matches sorted by match score
        """
        logger.info(f"Finding matches for patient {patient.patient_id}")
        
        results = []
        for trial in trials:
            evaluation = self.evaluate_trial(patient, trial)
            results.append(evaluation)
        
        # Sort by eligibility (eligible first) then by match score
        results.sort(key=lambda x: (x['eligible'], x['match_score']), reverse=True)
        
        return results[:top_k]
