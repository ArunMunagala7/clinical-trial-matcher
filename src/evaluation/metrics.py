"""
Evaluation metrics for clinical trial matching.
"""
import numpy as np
from typing import List, Dict, Any, Tuple
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix
)
from ..utils import setup_logger

logger = setup_logger(__name__)


class MatchingMetrics:
    """Calculate evaluation metrics for matching systems."""
    
    @staticmethod
    def classification_metrics(
        y_true: List[bool],
        y_pred: List[bool],
        y_scores: List[float] = None
    ) -> Dict[str, float]:
        """
        Calculate classification metrics.
        
        Args:
            y_true: Ground truth labels
            y_pred: Predicted labels
            y_scores: Prediction scores (for ROC-AUC)
            
        Returns:
            Dictionary of metrics
        """
        metrics = {
            'accuracy': accuracy_score(y_true, y_pred),
            'precision': precision_score(y_true, y_pred, zero_division=0),
            'recall': recall_score(y_true, y_pred, zero_division=0),
            'f1': f1_score(y_true, y_pred, zero_division=0)
        }
        
        # ROC-AUC (requires scores)
        if y_scores is not None and len(set(y_true)) > 1:
            try:
                metrics['roc_auc'] = roc_auc_score(y_true, y_scores)
            except ValueError:
                metrics['roc_auc'] = 0.0
        else:
            metrics['roc_auc'] = 0.0
        
        # Confusion matrix
        try:
            cm = confusion_matrix(y_true, y_pred, labels=[False, True])
            if cm.shape == (2, 2):
                tn, fp, fn, tp = cm.ravel()
            else:
                # Handle edge case where only one class is present
                tn = fp = fn = tp = 0
                if len(set(y_true)) == 1 and len(set(y_pred)) == 1:
                    if y_true[0] == y_pred[0] == False:
                        tn = len(y_true)
                    elif y_true[0] == y_pred[0] == True:
                        tp = len(y_true)
            
            metrics['true_positives'] = int(tp)
            metrics['false_positives'] = int(fp)
            metrics['true_negatives'] = int(tn)
            metrics['false_negatives'] = int(fn)
        except Exception as e:
            logger.warning(f"Error calculating confusion matrix: {e}")
            metrics['true_positives'] = 0
            metrics['false_positives'] = 0
            metrics['true_negatives'] = 0
            metrics['false_negatives'] = 0
        
        return metrics
    
    @staticmethod
    def mean_reciprocal_rank(relevant_positions: List[int]) -> float:
        """
        Calculate Mean Reciprocal Rank (MRR).
        
        Args:
            relevant_positions: List of positions (1-indexed) of first relevant item per query
            
        Returns:
            MRR score
        """
        if not relevant_positions:
            return 0.0
        
        reciprocal_ranks = [1.0 / pos if pos > 0 else 0.0 for pos in relevant_positions]
        return np.mean(reciprocal_ranks)
    
    @staticmethod
    def ndcg_at_k(relevances: List[List[float]], k: int = 5) -> float:
        """
        Calculate Normalized Discounted Cumulative Gain at k (NDCG@k).
        
        Args:
            relevances: List of relevance scores for each query (already ranked)
            k: Cutoff position
            
        Returns:
            NDCG@k score
        """
        def dcg_at_k(scores: List[float], k: int) -> float:
            """Calculate DCG@k."""
            scores = scores[:k]
            if not scores:
                return 0.0
            return np.sum([
                (2**score - 1) / np.log2(i + 2)
                for i, score in enumerate(scores)
            ])
        
        ndcg_scores = []
        for rel_scores in relevances:
            if not rel_scores:
                continue
            
            # DCG with current ranking
            dcg = dcg_at_k(rel_scores, k)
            
            # Ideal DCG (sorted in descending order)
            ideal_scores = sorted(rel_scores, reverse=True)
            idcg = dcg_at_k(ideal_scores, k)
            
            # NDCG
            if idcg > 0:
                ndcg_scores.append(dcg / idcg)
            else:
                ndcg_scores.append(0.0)
        
        return np.mean(ndcg_scores) if ndcg_scores else 0.0
    
    @staticmethod
    def hit_rate_at_k(has_relevant: List[bool], k: int = 5) -> float:
        """
        Calculate Hit Rate@k (percentage of queries with at least one relevant item in top k).
        
        Args:
            has_relevant: List of booleans indicating if top-k contains relevant item
            k: Cutoff position (for documentation)
            
        Returns:
            Hit rate
        """
        if not has_relevant:
            return 0.0
        return np.mean([1.0 if hr else 0.0 for hr in has_relevant])
    
    @staticmethod
    def calculate_ranking_metrics(
        rankings: List[Dict[str, Any]],
        ground_truth: Dict[str, List[str]],
        k_values: List[int] = [3, 5, 10]
    ) -> Dict[str, float]:
        """
        Calculate all ranking metrics.
        
        Args:
            rankings: List of ranking results per patient
                     Each item: {'patient_id': str, 'ranked_trials': [{'nct_id': str, 'score': float, 'relevant': bool}]}
            ground_truth: Dictionary mapping patient_id to list of relevant trial NCT IDs
            k_values: List of k values for metrics
            
        Returns:
            Dictionary of metrics
        """
        # MRR calculation
        first_relevant_positions = []
        
        # NDCG calculation
        relevance_lists = []
        
        # Hit rate calculation
        hit_rates = {k: [] for k in k_values}
        
        for ranking in rankings:
            patient_id = ranking['patient_id']
            ranked_trials = ranking['ranked_trials']
            relevant_nct_ids = set(ground_truth.get(patient_id, []))
            
            # Find position of first relevant trial
            first_pos = 0
            for i, trial in enumerate(ranked_trials, 1):
                if trial['nct_id'] in relevant_nct_ids:
                    first_pos = i
                    break
            first_relevant_positions.append(first_pos)
            
            # Create relevance list (binary: 1 if relevant, 0 otherwise)
            relevance_scores = [
                1.0 if trial['nct_id'] in relevant_nct_ids else 0.0
                for trial in ranked_trials
            ]
            relevance_lists.append(relevance_scores)
            
            # Check hit rate for each k
            for k in k_values:
                top_k_ncts = {trial['nct_id'] for trial in ranked_trials[:k]}
                has_hit = bool(top_k_ncts & relevant_nct_ids)
                hit_rates[k].append(has_hit)
        
        # Calculate metrics
        metrics = {
            'mrr': MatchingMetrics.mean_reciprocal_rank(first_relevant_positions)
        }
        
        for k in k_values:
            metrics[f'ndcg_{k}'] = MatchingMetrics.ndcg_at_k(relevance_lists, k)
            metrics[f'hit_rate_{k}'] = MatchingMetrics.hit_rate_at_k(hit_rates[k], k)
        
        return metrics
    
    @staticmethod
    def criterion_level_accuracy(
        predictions: List[Dict[str, Any]],
        ground_truth: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """
        Calculate criterion-level matching accuracy.
        
        Args:
            predictions: List of criterion evaluations
            ground_truth: List of ground truth criterion evaluations
            
        Returns:
            Dictionary with accuracy metrics
        """
        if not predictions or not ground_truth:
            return {'criterion_accuracy': 0.0, 'num_criteria': 0}
        
        # Match predictions with ground truth
        correct = 0
        total = 0
        
        for pred, truth in zip(predictions, ground_truth):
            if pred.get('criterion_id') == truth.get('criterion_id'):
                if pred.get('meets_criterion') == truth.get('meets_criterion'):
                    correct += 1
                total += 1
        
        accuracy = correct / total if total > 0 else 0.0
        
        return {
            'criterion_accuracy': accuracy,
            'num_criteria': total,
            'correct_criteria': correct
        }
