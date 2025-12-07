"""
Main evaluation script for comparing matching systems.
"""
import json
import time
from pathlib import Path
from typing import List, Dict, Any
from tqdm import tqdm

from .metrics import MatchingMetrics
from .ground_truth import GroundTruthGenerator
from .detailed_logger import DetailedEvaluationLogger
from ..patient_generation.patient_schema import PatientProfile
from ..patient_generation.generate_patients import load_patients
from ..matching.rule_matcher import RuleBasedMatcher
from ..matching.llm_matcher import LLMMatcher
from ..matching.hybrid_matcher import HybridMatcher
from ..knowledge_graph.neo4j_client import Neo4jClient
from ..utils import setup_logger, RAW_DATA_DIR, EVALUATION_DIR, VISUALIZATIONS_DIR, CONFIG

logger = setup_logger(__name__)


class MatchingEvaluator:
    """Evaluate and compare different matching systems."""
    
    def __init__(self, enable_detailed_logging: bool = True):
        """Initialize evaluator."""
        self.metrics_calculator = MatchingMetrics()
        self.results = {}
        self.detailed_logger = DetailedEvaluationLogger() if enable_detailed_logging else None
    
    def evaluate_matcher(
        self,
        matcher_name: str,
        matcher,
        patients: List[PatientProfile],
        trials: List[Dict[str, Any]],
        ground_truth: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Evaluate a specific matcher.
        
        Args:
            matcher_name: Name of the matcher
            matcher: Matcher instance
            patients: List of patients
            trials: List of trials
            ground_truth: Ground truth labels
            
        Returns:
            Dictionary with evaluation results
        """
        logger.info(f"Evaluating {matcher_name}...")
        
        # Determine matcher type for logging
        if 'rule' in matcher_name.lower():
            matcher_type = 'rule_based'
        elif 'llm' in matcher_name.lower():
            matcher_type = 'llm_based'
        else:
            matcher_type = 'hybrid'
        
        predictions = []
        y_true = []
        y_pred = []
        y_scores = []
        
        start_time = time.time()
        
        # Group ground truth by patient
        gt_by_patient = {}
        for gt in ground_truth:
            patient_id = gt['patient_id']
            if patient_id not in gt_by_patient:
                gt_by_patient[patient_id] = []
            gt_by_patient[patient_id].append(gt)
        
        # Evaluate each patient
        for patient in tqdm(patients, desc=f"Evaluating {matcher_name}"):
            patient_gt = gt_by_patient.get(patient.patient_id, [])
            
            if not patient_gt:
                continue
            
            # Get predictions from matcher
            if hasattr(matcher, 'find_matching_trials'):
                # Check if it's LLM matcher (takes trials) or Hybrid matcher (doesn't)
                if hasattr(matcher, 'llm_matcher'):
                    # Hybrid matcher - doesn't take trials argument
                    matches = matcher.find_matching_trials(patient, top_k=20)
                else:
                    # LLM matcher - takes trials argument
                    matches = matcher.find_matching_trials(patient, trials, top_k=20)
            elif hasattr(matcher, 'evaluate_trial'):
                # Rule-based matcher
                matches = [matcher.evaluate_trial(patient, trial) for trial in trials]
            else:
                continue
            
            # Match predictions with ground truth
            for gt_item in patient_gt:
                nct_id = gt_item['nct_id']
                
                # Find prediction for this trial - handle different match formats
                pred = None
                for m in matches:
                    if isinstance(m, dict) and m.get('nct_id') == nct_id:
                        pred = m
                        break
                
                # Also get the full trial data for logging
                trial_data = None
                for t in trials:
                    if isinstance(t, dict) and t.get('nct_id') == nct_id:
                        trial_data = t
                        break
                
                # If matcher didn't return a prediction for this trial, treat as "ineligible"
                # This is important for hybrid/retrieval-based matchers that don't evaluate all trials
                if pred:
                    # Get eligibility prediction
                    pred_eligible = pred.get('eligible', False)
                    if pred_eligible is None:
                        pred_eligible = pred.get('match_score', 0) > 0.5
                    
                    # Get confidence/score
                    score = pred.get('confidence', pred.get('match_score', 0))
                else:
                    # No prediction = assumed ineligible (not in top-k results)
                    pred_eligible = False
                    score = 0.0
                
                y_true.append(gt_item['eligible'])
                y_pred.append(bool(pred_eligible))
                y_scores.append(float(score))
                
                predictions.append({
                    'patient_id': patient.patient_id,
                    'nct_id': nct_id,
                    'ground_truth': gt_item['eligible'],
                    'predicted': pred_eligible,
                    'score': score
                })
                
                # Log detailed decision if logger enabled
                if self.detailed_logger and trial_data:
                    reasoning = pred.get('reasoning', pred.get('explanation', '')) if pred else "Trial not retrieved/ranked by matcher"
                    checks = pred.get('checks', pred.get('criteria_results', {})) if pred else {}
                    
                    self.detailed_logger.log_match_decision(
                        matcher_type=matcher_type,
                        patient_id=patient.patient_id,
                        trial_id=nct_id,
                        patient_data=patient.dict() if hasattr(patient, 'dict') else patient.__dict__,
                        trial_data=trial_data,
                        decision=pred_eligible,
                        score=score,
                        reasoning=reasoning,
                        checks_performed=checks
                    )
        
        elapsed_time = time.time() - start_time
        
        # Save detailed logs for this matcher
        if self.detailed_logger:
            self.detailed_logger.save_matcher_results(matcher_type)
        
        # Calculate metrics
        if y_true and y_pred:
            classification_metrics = self.metrics_calculator.classification_metrics(
                y_true, y_pred, y_scores
            )
        else:
            classification_metrics = {}
            logger.warning(f"No predictions generated for {matcher_name}")
        
        results = {
            'matcher_name': matcher_name,
            'num_predictions': len(predictions),
            'elapsed_time': elapsed_time,
            'avg_time_per_patient': elapsed_time / len(patients) if patients else 0,
            'metrics': classification_metrics,
            'predictions': predictions
        }
        
        logger.info(f"{matcher_name} - Accuracy: {classification_metrics.get('accuracy', 0):.3f}, "
                   f"F1: {classification_metrics.get('f1', 0):.3f}, "
                   f"Time: {elapsed_time:.1f}s")
        
        return results
    
    def run_evaluation(self) -> Dict[str, Any]:
        """Run complete evaluation comparing all matchers."""
        logger.info("Starting comprehensive evaluation")
        
        # Load data
        logger.info("Loading data...")
        patients = load_patients()[:10]  # LIMIT: Only evaluate 10 patients for speed
        
        trials_file = RAW_DATA_DIR / "trials_parsed.json"
        with open(trials_file, 'r') as f:
            trials = json.load(f)[:50]  # LIMIT: Only 50 trials for speed
        
        # Log patients and trials if detailed logging enabled
        if self.detailed_logger:
            # Convert patients to dict format for logging
            patients_data = []
            for p in patients:
                if hasattr(p, 'dict'):
                    patients_data.append(p.dict())
                else:
                    patients_data.append(p.__dict__)
            self.detailed_logger.log_patients(patients_data)
            self.detailed_logger.log_trials(trials)
        
        # Load or generate ground truth
        gt_file = EVALUATION_DIR / "ground_truth.json"
        if gt_file.exists():
            logger.info("Loading existing ground truth...")
            with open(gt_file, 'r') as f:
                gt_data = json.load(f)
                ground_truth = gt_data['labeled_pairs']
        else:
            logger.info("Generating ground truth...")
            generator = GroundTruthGenerator()
            num_eval_patients = min(50, len(patients))
            ground_truth, _ = generator.create_evaluation_dataset(
                patients[:num_eval_patients],
                trials,
                num_pairs=300
            )
            
            # Save ground truth
            with open(gt_file, 'w') as f:
                json.dump({'labeled_pairs': ground_truth}, f, indent=2)
        
        # Get unique patients from ground truth
        patient_ids = list(set(gt['patient_id'] for gt in ground_truth))
        eval_patients = [p for p in patients if p.patient_id in patient_ids]
        
        logger.info(f"Evaluating on {len(eval_patients)} patients, {len(trials)} trials, "
                   f"{len(ground_truth)} ground truth labels")
        
        all_results = {}
        
        # 1. Evaluate Rule-based Matcher
        try:
            rule_matcher = RuleBasedMatcher()
            all_results['rule_based'] = self.evaluate_matcher(
                'Rule-Based',
                rule_matcher,
                eval_patients,
                trials,
                ground_truth
            )
        except Exception as e:
            logger.error(f"Error evaluating rule-based matcher: {e}")
        
        # 2. Evaluate LLM Matcher
        try:
            llm_matcher = LLMMatcher()
            # Use subset for LLM due to cost/time
            llm_patients = eval_patients[:10]
            llm_gt = [gt for gt in ground_truth if gt['patient_id'] in [p.patient_id for p in llm_patients]]
            
            all_results['llm_based'] = self.evaluate_matcher(
                'LLM-Based',
                llm_matcher,
                llm_patients,
                trials,
                llm_gt
            )
        except Exception as e:
            logger.error(f"Error evaluating LLM matcher: {e}")
        
        # 3. Evaluate Hybrid Matcher (if Neo4j is available)
        try:
            neo4j_client = Neo4jClient()
            hybrid_matcher = HybridMatcher(neo4j_client=neo4j_client, use_llm=True)
            
            # Use subset for hybrid
            hybrid_patients = eval_patients[:15]
            hybrid_gt = [gt for gt in ground_truth if gt['patient_id'] in [p.patient_id for p in hybrid_patients]]
            
            all_results['hybrid'] = self.evaluate_matcher(
                'Hybrid (Graph + LLM)',
                hybrid_matcher,
                hybrid_patients,
                trials,
                hybrid_gt
            )
            
            hybrid_matcher.close()
        except Exception as e:
            logger.error(f"Error evaluating hybrid matcher (Neo4j may not be available): {e}")
        
        # Save detailed summary if logger enabled
        if self.detailed_logger:
            # Compile metrics from all matchers
            all_metrics = {}
            for name, result in all_results.items():
                all_metrics[name] = {
                    'accuracy': result.get('accuracy', 0),
                    'f1': result.get('f1', 0),
                    'time': result.get('elapsed_time', 0)
                }
            self.detailed_logger.save_summary(all_metrics)
        
        # Save results
        results_file = EVALUATION_DIR / "evaluation_results.json"
        with open(results_file, 'w') as f:
            # Remove predictions to reduce file size
            summary_results = {}
            for name, result in all_results.items():
                summary_results[name] = {
                    k: v for k, v in result.items() if k != 'predictions'
                }
            json.dump(summary_results, f, indent=2)
        
        logger.info(f"Evaluation results saved to {results_file}")
        
        # Print comparison
        self.print_comparison(all_results)
        
        return all_results
    
    def print_comparison(self, results: Dict[str, Dict[str, Any]]):
        """Print comparison table of all matchers."""
        print(f"\n{'='*80}")
        print(f"EVALUATION RESULTS COMPARISON")
        print(f"{'='*80}\n")
        
        # Header
        print(f"{'Matcher':<20} {'Accuracy':>10} {'Precision':>10} {'Recall':>10} "
              f"{'F1':>10} {'ROC-AUC':>10} {'Time(s)':>10}")
        print(f"{'-'*80}")
        
        # Results
        for matcher_name, result in results.items():
            metrics = result.get('metrics', {})
            print(f"{matcher_name:<20} "
                  f"{metrics.get('accuracy', 0):>10.3f} "
                  f"{metrics.get('precision', 0):>10.3f} "
                  f"{metrics.get('recall', 0):>10.3f} "
                  f"{metrics.get('f1', 0):>10.3f} "
                  f"{metrics.get('roc_auc', 0):>10.3f} "
                  f"{result.get('elapsed_time', 0):>10.1f}")
        
        print(f"{'='*80}\n")


def main():
    """Main evaluation function."""
    evaluator = MatchingEvaluator()
    results = evaluator.run_evaluation()
    
    print("\nEvaluation complete! Check results in:", EVALUATION_DIR)


if __name__ == "__main__":
    main()
