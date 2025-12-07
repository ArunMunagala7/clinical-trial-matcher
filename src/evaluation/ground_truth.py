"""
Generate ground truth labels for evaluation.
"""
import json
import random
from typing import List, Dict, Any, Tuple
from tqdm import tqdm

from ..patient_generation.patient_schema import PatientProfile
from ..patient_generation.generate_patients import load_patients
from ..matching.rule_matcher import RuleBasedMatcher
from ..utils import setup_logger, RAW_DATA_DIR, EVALUATION_DIR, CONFIG

logger = setup_logger(__name__)


class GroundTruthGenerator:
    """Generate ground truth labels for patient-trial pairs."""
    
    def __init__(self):
        """Initialize ground truth generator."""
        self.rule_matcher = RuleBasedMatcher()
    
    def generate_labels_for_pair(
        self,
        patient: PatientProfile,
        trial: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate ground truth label for a patient-trial pair.
        
        Args:
            patient: Patient profile
            trial: Trial information
            
        Returns:
            Dictionary with label and explanation
        """
        # Use rule-based matcher as ground truth
        evaluation = self.rule_matcher.evaluate_trial(patient, trial)
        
        return {
            'patient_id': patient.patient_id,
            'nct_id': trial['nct_id'],
            'trial_title': trial['title'],
            'eligible': evaluation['eligible'],
            'match_score': evaluation['match_score'],
            'confidence': evaluation['confidence'],
            'passed_checks': evaluation['passed_checks'],
            'failed_checks': evaluation['failed_checks'],
            'explanation': self._generate_explanation(evaluation)
        }
    
    def _generate_explanation(self, evaluation: Dict[str, Any]) -> str:
        """Generate human-readable explanation."""
        if evaluation['eligible']:
            explanation = f"Patient is ELIGIBLE. Passed checks: {'; '.join(evaluation['passed_checks'])}"
        else:
            explanation = f"Patient is INELIGIBLE. Failed checks: {'; '.join(evaluation['failed_checks'])}"
        
        return explanation
    
    def create_evaluation_dataset(
        self,
        patients: List[PatientProfile],
        trials: List[Dict[str, Any]],
        num_pairs: int = 300
    ) -> Tuple[List[Dict[str, Any]], Dict[str, List[str]]]:
        """
        Create evaluation dataset with ground truth labels.
        
        Args:
            patients: List of patient profiles
            trials: List of trials
            num_pairs: Number of patient-trial pairs to generate
            
        Returns:
            Tuple of (labeled_pairs, relevant_trials_per_patient)
        """
        logger.info(f"Creating evaluation dataset with {num_pairs} pairs")
        
        labeled_pairs = []
        relevant_trials_per_patient = {}
        
        # Ensure we have good coverage
        pairs_per_patient = max(3, num_pairs // len(patients))
        
        for patient in tqdm(patients, desc="Generating ground truth"):
            patient_relevant_trials = []
            
            # Sample trials for this patient
            sampled_trials = random.sample(trials, min(pairs_per_patient, len(trials)))
            
            for trial in sampled_trials:
                label = self.generate_labels_for_pair(patient, trial)
                labeled_pairs.append(label)
                
                # Track relevant (eligible) trials
                if label['eligible']:
                    patient_relevant_trials.append(trial['nct_id'])
            
            relevant_trials_per_patient[patient.patient_id] = patient_relevant_trials
        
        # Limit to requested number of pairs
        labeled_pairs = labeled_pairs[:num_pairs]
        
        logger.info(f"Generated {len(labeled_pairs)} labeled pairs")
        
        # Calculate statistics
        num_eligible = sum(1 for pair in labeled_pairs if pair['eligible'])
        num_ineligible = len(labeled_pairs) - num_eligible
        
        logger.info(f"Eligible pairs: {num_eligible} ({num_eligible/len(labeled_pairs)*100:.1f}%)")
        logger.info(f"Ineligible pairs: {num_ineligible} ({num_ineligible/len(labeled_pairs)*100:.1f}%)")
        
        return labeled_pairs, relevant_trials_per_patient


def main():
    """Main function to generate ground truth dataset."""
    logger.info("Starting ground truth generation")
    
    # Load patients
    patients = load_patients()
    if not patients:
        logger.error("No patients found. Please generate patients first.")
        return
    
    # Load trials
    trials_file = RAW_DATA_DIR / "trials_parsed.json"
    with open(trials_file, 'r') as f:
        trials = json.load(f)
    
    logger.info(f"Loaded {len(patients)} patients and {len(trials)} trials")
    
    # Create evaluation dataset
    generator = GroundTruthGenerator()
    
    # Use subset of patients for evaluation
    num_eval_patients = min(CONFIG['evaluation']['num_test_trials'], len(patients))
    eval_patients = patients[:num_eval_patients]
    
    labeled_pairs, relevant_trials = generator.create_evaluation_dataset(
        eval_patients,
        trials,
        num_pairs=CONFIG['evaluation'].get('num_pairs', 300)
    )
    
    # Save ground truth
    output_file = EVALUATION_DIR / "ground_truth.json"
    with open(output_file, 'w') as f:
        json.dump({
            'labeled_pairs': labeled_pairs,
            'relevant_trials_per_patient': relevant_trials,
            'metadata': {
                'num_patients': len(eval_patients),
                'num_trials': len(trials),
                'num_pairs': len(labeled_pairs)
            }
        }, f, indent=2)
    
    logger.info(f"Ground truth saved to {output_file}")
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"Ground Truth Generation Summary")
    print(f"{'='*60}")
    print(f"Patients evaluated: {len(eval_patients)}")
    print(f"Trials in pool: {len(trials)}")
    print(f"Labeled pairs: {len(labeled_pairs)}")
    print(f"Patients with relevant trials: {len([p for p in relevant_trials.values() if p])}")
    print(f"Output: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
