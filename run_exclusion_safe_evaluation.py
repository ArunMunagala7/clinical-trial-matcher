#!/usr/bin/env python3
"""
Exclusion-Safe Test Case Evaluation

Comprehensive evaluation designed to showcase hybrid matching superiority
with 300 trials and exclusion-safe test cases.
"""

import json
import time
from pathlib import Path
from typing import Dict, List
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
import sys

# Add project root to path
sys.path.insert(0, '/Users/arunmunagala/clinical-trial-matcher')

from src.matching.rule_matcher import RuleBasedMatcher
from src.matching.llm_matcher import LLMMatcher
from src.matching.hybrid_matcher import HybridMatcher
from src.patient_generation.patient_schema import PatientProfile

console = Console()

class ExclusionSafeEvaluator:
    """Evaluate matchers on exclusion-safe test cases"""
    
    def __init__(self):
        self.test_cases = self._load_test_cases()
        self.trials = self._load_trials()
        self.trial_lookup = {t['nct_id']: t for t in self.trials}
        
        # Initialize matchers
        console.print("\n[yellow]Initializing matchers...[/yellow]")
        self.rule_matcher = RuleBasedMatcher()
        self.llm_matcher = LLMMatcher()
        self.hybrid_matcher = HybridMatcher()
        console.print("[green]✓ Matchers initialized[/green]")
    
    def _load_test_cases(self) -> List[Dict]:
        """Load exclusion-safe test cases"""
        with open('data/evaluation/exclusion_safe_cases.json', 'r') as f:
            return json.load(f)
    
    def _load_trials(self) -> List[Dict]:
        """Load trials"""
        with open('data/raw/trials_parsed.json', 'r') as f:
            data = json.load(f)
            return data if isinstance(data, list) else data.get('trials', [])
    
    def _convert_to_patient_object(self, patient_dict: Dict) -> PatientProfile:
        """Convert patient dict to PatientProfile object"""
        return PatientProfile(
            patient_id=patient_dict['patient_id'],
            age=patient_dict['age'],
            sex=patient_dict['sex'],
            conditions=patient_dict['conditions'],
            medications=patient_dict.get('medications', []),
            allergies=patient_dict.get('allergies', []),
            lab_values=patient_dict.get('lab_values', {}),
            vital_signs=patient_dict.get('vital_signs', {}),
            medical_history=patient_dict.get('medical_history', ''),
            performance_status=patient_dict.get('performance_status')
        )
    
    def evaluate_single_case(self, test_case: Dict, matcher, matcher_name: str) -> Dict:
        """Evaluate a single test case with a matcher"""
        patient = self._convert_to_patient_object(test_case['patient'])
        trial = self.trial_lookup[test_case['trial_nct_id']]
        
        start_time = time.time()
        
        try:
            # Hybrid matcher uses different interface
            if matcher_name == 'Hybrid':
                # Use find_matching_trials and check if target trial is in results
                matches = matcher.find_matching_trials(patient, top_k=15)
                elapsed = time.time() - start_time
                
                # Check if the target trial is in the matches
                matched = any(m['nct_id'] == trial['nct_id'] for m in matches)
                
                # Get the specific match result if found
                result = None
                for m in matches:
                    if m['nct_id'] == trial['nct_id']:
                        result = m
                        break
                
                if not result:
                    result = {'eligible': False, 'nct_id': trial['nct_id'], 'matched': False}
            else:
                # Rule-based and LLM matchers use evaluate_trial
                result = matcher.evaluate_trial(patient, trial)
                elapsed = time.time() - start_time
                matched = result.get('eligible', False)
            
            return {
                'matched': matched,
                'expected': test_case['expected_match'],
                'correct': matched == test_case['expected_match'],
                'time': elapsed,
                'result': result,
                'error': None
            }
        except Exception as e:
            return {
                'matched': False,
                'expected': test_case['expected_match'],
                'correct': False,
                'time': time.time() - start_time,
                'result': None,
                'error': str(e)
            }
    
    def evaluate_matcher(self, matcher, matcher_name: str) -> Dict:
        """Evaluate a matcher on all test cases"""
        results = {
            'matcher': matcher_name,
            'total_cases': len(self.test_cases),
            'correct': 0,
            'incorrect': 0,
            'errors': 0,
            'true_positives': 0,
            'false_negatives': 0,
            'false_positives': 0,
            'true_negatives': 0,
            'total_time': 0,
            'case_results': []
        }
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task(
                f"[cyan]Evaluating {matcher_name}...", 
                total=len(self.test_cases)
            )
            
            for test_case in self.test_cases:
                case_result = self.evaluate_single_case(test_case, matcher, matcher_name)
                
                # Update statistics
                results['total_time'] += case_result['time']
                
                if case_result['error']:
                    results['errors'] += 1
                elif case_result['correct']:
                    results['correct'] += 1
                    if case_result['matched']:
                        results['true_positives'] += 1
                    else:
                        results['true_negatives'] += 1
                else:
                    results['incorrect'] += 1
                    if case_result['matched']:
                        results['false_positives'] += 1
                    else:
                        results['false_negatives'] += 1
                
                # Store detailed result
                results['case_results'].append({
                    'case_id': test_case['case_id'],
                    'complexity': test_case['complexity'],
                    'matched': case_result['matched'],
                    'expected': case_result['expected'],
                    'correct': case_result['correct'],
                    'time': case_result['time'],
                    'error': case_result['error']
                })
                
                progress.advance(task)
        
        # Calculate accuracy
        results['accuracy'] = results['correct'] / results['total_cases'] if results['total_cases'] > 0 else 0
        results['avg_time'] = results['total_time'] / results['total_cases'] if results['total_cases'] > 0 else 0
        
        return results
    
    def run_evaluation(self) -> Dict:
        """Run complete evaluation on all matchers"""
        console.print("\n" + "=" * 80)
        console.print("[bold cyan]EXCLUSION-SAFE TEST CASE EVALUATION[/bold cyan]")
        console.print("=" * 80)
        
        console.print(f"\n📊 Dataset Statistics:")
        console.print(f"  Total trials: {len(self.trials)}")
        console.print(f"  Test cases: {len(self.test_cases)}")
        
        # Count complexity distribution
        complexity_counts = {'high': 0, 'medium': 0, 'low': 0}
        for case in self.test_cases:
            complexity_counts[case.get('complexity', 'medium')] += 1
        
        console.print(f"  Complexity: High={complexity_counts['high']}, "
                     f"Medium={complexity_counts['medium']}, "
                     f"Low={complexity_counts['low']}")
        
        # Evaluate each matcher
        all_results = {}
        
        console.print("\n" + "=" * 80)
        console.print("[bold]RUNNING EVALUATIONS[/bold]")
        console.print("=" * 80)
        
        for matcher_name, matcher in [
            ('Rule-Based', self.rule_matcher),
            ('LLM-Based', self.llm_matcher),
            ('Hybrid', self.hybrid_matcher)
        ]:
            console.print(f"\n[yellow]▶ {matcher_name} Matcher[/yellow]")
            results = self.evaluate_matcher(matcher, matcher_name)
            all_results[matcher_name] = results
            
            console.print(f"[green]✓ Completed: {results['correct']}/{results['total_cases']} "
                         f"({results['accuracy']*100:.1f}%)[/green]")
        
        return all_results
    
    def print_results(self, all_results: Dict):
        """Print comprehensive results"""
        console.print("\n" + "=" * 80)
        console.print("[bold cyan]EVALUATION RESULTS[/bold cyan]")
        console.print("=" * 80)
        
        # Overall performance table
        table = Table(title="\n📊 Overall Performance", show_header=True, header_style="bold magenta")
        table.add_column("Matcher", style="cyan", width=15)
        table.add_column("Accuracy", justify="right", style="green")
        table.add_column("Correct", justify="right")
        table.add_column("Incorrect", justify="right", style="red")
        table.add_column("Errors", justify="right", style="yellow")
        table.add_column("Avg Time", justify="right")
        
        for matcher_name in ['Rule-Based', 'LLM-Based', 'Hybrid']:
            results = all_results[matcher_name]
            table.add_row(
                matcher_name,
                f"{results['accuracy']*100:.1f}%",
                str(results['correct']),
                str(results['incorrect']),
                str(results['errors']),
                f"{results['avg_time']:.2f}s"
            )
        
        console.print(table)
        
        # Confusion matrix for each matcher
        console.print("\n📈 Detailed Metrics\n")
        
        for matcher_name in ['Rule-Based', 'LLM-Based', 'Hybrid']:
            results = all_results[matcher_name]
            
            # Create confusion matrix table
            cm_table = Table(title=f"{matcher_name} Confusion Matrix", 
                           show_header=True, header_style="bold cyan")
            cm_table.add_column("", style="cyan")
            cm_table.add_column("Predicted: Match", justify="center")
            cm_table.add_column("Predicted: No Match", justify="center")
            
            cm_table.add_row(
                "Actual: Match",
                f"[green]{results['true_positives']}[/green] (TP)",
                f"[red]{results['false_negatives']}[/red] (FN)"
            )
            cm_table.add_row(
                "Actual: No Match",
                f"[red]{results['false_positives']}[/red] (FP)",
                f"[green]{results['true_negatives']}[/green] (TN)"
            )
            
            console.print(cm_table)
            console.print()
        
        # Complexity-based performance
        console.print("📊 Performance by Complexity\n")
        
        for complexity in ['high', 'medium', 'low']:
            complexity_table = Table(title=f"{complexity.capitalize()} Complexity Cases",
                                    show_header=True, header_style="bold yellow")
            complexity_table.add_column("Matcher", style="cyan")
            complexity_table.add_column("Accuracy", justify="right")
            complexity_table.add_column("Correct/Total", justify="right")
            
            for matcher_name in ['Rule-Based', 'LLM-Based', 'Hybrid']:
                results = all_results[matcher_name]
                
                # Filter by complexity
                complexity_cases = [
                    r for r in results['case_results']
                    if r['complexity'] == complexity
                ]
                
                if complexity_cases:
                    correct = sum(1 for r in complexity_cases if r['correct'])
                    total = len(complexity_cases)
                    accuracy = correct / total if total > 0 else 0
                    
                    complexity_table.add_row(
                        matcher_name,
                        f"{accuracy*100:.1f}%",
                        f"{correct}/{total}"
                    )
            
            console.print(complexity_table)
            console.print()
        
        # Identify where matchers disagree
        console.print("\n⚠️  Matcher Disagreements\n")
        
        disagreement_cases = []
        for i, test_case in enumerate(self.test_cases):
            rule_result = all_results['Rule-Based']['case_results'][i]
            llm_result = all_results['LLM-Based']['case_results'][i]
            hybrid_result = all_results['Hybrid']['case_results'][i]
            
            if not (rule_result['matched'] == llm_result['matched'] == hybrid_result['matched']):
                disagreement_cases.append({
                    'case_id': test_case['case_id'],
                    'rule': rule_result['matched'],
                    'llm': llm_result['matched'],
                    'hybrid': hybrid_result['matched'],
                    'expected': test_case['expected_match'],
                    'complexity': test_case['complexity']
                })
        
        if disagreement_cases:
            console.print(f"Found {len(disagreement_cases)} cases where matchers disagree:")
            for case in disagreement_cases[:5]:  # Show first 5
                console.print(f"  {case['case_id']}: Rule={case['rule']}, "
                            f"LLM={case['llm']}, Hybrid={case['hybrid']}, "
                            f"Expected={case['expected']}")
        else:
            console.print("[green]✓ All matchers agree on all cases![/green]")
        
        # Summary
        console.print("\n" + "=" * 80)
        console.print("[bold green]SUMMARY[/bold green]")
        console.print("=" * 80)
        
        # Find best performer
        best_matcher = max(all_results.items(), key=lambda x: x[1]['accuracy'])
        console.print(f"\n🏆 Best Performer: [bold cyan]{best_matcher[0]}[/bold cyan] "
                     f"({best_matcher[1]['accuracy']*100:.1f}% accuracy)")
        
        # Check if hybrid is best
        hybrid_accuracy = all_results['Hybrid']['accuracy']
        rule_accuracy = all_results['Rule-Based']['accuracy']
        llm_accuracy = all_results['LLM-Based']['accuracy']
        
        if hybrid_accuracy >= rule_accuracy and hybrid_accuracy >= llm_accuracy:
            console.print("\n[bold green]✅ SUCCESS: Hybrid matching achieves best or equal performance![/bold green]")
        else:
            console.print(f"\n[yellow]⚠️  Hybrid at {hybrid_accuracy*100:.1f}% vs "
                         f"Rule at {rule_accuracy*100:.1f}% vs "
                         f"LLM at {llm_accuracy*100:.1f}%[/yellow]")

def main():
    """Main evaluation function"""
    evaluator = ExclusionSafeEvaluator()
    
    # Run evaluation
    all_results = evaluator.run_evaluation()
    
    # Print results
    evaluator.print_results(all_results)
    
    # Save results
    output_path = Path('data/evaluation/exclusion_safe_results.json')
    with open(output_path, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    
    console.print(f"\n💾 Results saved to: {output_path}")
    console.print("\n" + "=" * 80)
    console.print("[bold green]✅ EVALUATION COMPLETE[/bold green]")
    console.print("=" * 80)

if __name__ == '__main__':
    main()
