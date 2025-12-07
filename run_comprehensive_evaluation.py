"""
Comprehensive evaluation of all three matchers against realistic test cases.
Tests rule-based, LLM-based, and hybrid matchers with detailed reporting.
"""
import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

sys.path.insert(0, str(Path(__file__).parent))

from src.matching.rule_matcher import RuleBasedMatcher
from src.matching.llm_matcher import LLMMatcher
from src.matching.hybrid_matcher import HybridMatcher
from src.patient_generation.patient_schema import PatientProfile
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import track
from rich import print as rprint

console = Console()


def evaluate_matcher(matcher, matcher_name, test_cases, verbose=True):
    """Evaluate a single matcher against test cases."""
    
    results = {
        'matcher_name': matcher_name,
        'total_cases': len(test_cases),
        'correct': 0,
        'incorrect': 0,
        'true_positives': 0,
        'true_negatives': 0,
        'false_positives': 0,
        'false_negatives': 0,
        'predictions': [],
        'errors': []
    }
    
    if verbose:
        rprint(f"\n[bold cyan]{'='*80}[/bold cyan]")
        rprint(f"[bold cyan]EVALUATING: {matcher_name.upper()}[/bold cyan]")
        rprint(f"[bold cyan]{'='*80}[/bold cyan]\n")
    
    for i, case in enumerate(track(test_cases, description=f"Testing {matcher_name}...")):
        patient_data = case['patient']
        trial = case['trial']
        expected = case['expected_eligible']
        
        # Convert patient dict to PatientProfile
        patient = PatientProfile(**patient_data)
        
        try:
            # Evaluate based on matcher type
            if matcher_name == 'rule-based':
                result = matcher.evaluate_trial(patient, trial)
                prediction = result['eligible']
                confidence = result['confidence']
                reasoning = f"Score: {result['match_score']:.2f}, Checks: {len(result['passed_checks'])}/{len(result['passed_checks']) + len(result['failed_checks'])}"
                
            elif matcher_name == 'llm-based':
                result = matcher.evaluate_trial(patient, trial)
                prediction = result.get('eligible', False)
                # Also consider uncertain (None) as potentially eligible if confidence > 0.5
                if prediction is None and result.get('confidence', 0) > 0.5:
                    prediction = True
                confidence = result.get('confidence', 0.0)
                reasoning = result.get('reasoning', result.get('explanation', 'No reasoning'))[:200]
                
            elif matcher_name == 'hybrid':
                # Hybrid matcher works differently - it's designed for finding matches across many trials
                # For evaluation, we'll use rule-based + LLM on the single trial
                rule_result = RuleBasedMatcher().evaluate_trial(patient, trial)
                
                # If rule-based rejects, hybrid rejects
                if not rule_result['eligible']:
                    prediction = False
                    confidence = rule_result['confidence']
                    reasoning = f"Rule-based rejected: {rule_result.get('failed_checks', [])}"
                else:
                    # If rule-based accepts, check with LLM
                    llm_result = LLMMatcher().evaluate_trial(patient, trial)
                    prediction = llm_result.get('eligible', False)
                    if prediction is None and llm_result.get('confidence', 0) > 0.5:
                        prediction = True
                    confidence = llm_result.get('confidence', 0.0)
                    reasoning = llm_result.get('reasoning', 'No reasoning')[:200]
                
            else:
                raise ValueError(f"Unknown matcher: {matcher_name}")
            
            # Record prediction
            is_correct = (prediction == expected)
            
            if is_correct:
                results['correct'] += 1
            else:
                results['incorrect'] += 1
            
            # Confusion matrix
            if expected and prediction:
                results['true_positives'] += 1
            elif expected and not prediction:
                results['false_negatives'] += 1
            elif not expected and prediction:
                results['false_positives'] += 1
            elif not expected and not prediction:
                results['true_negatives'] += 1
            
            results['predictions'].append({
                'case_id': i + 1,
                'patient_id': patient.patient_id,
                'trial_id': trial['nct_id'],
                'expected': expected,
                'predicted': prediction,
                'correct': is_correct,
                'confidence': confidence,
                'reasoning': reasoning
            })
            
        except Exception as e:
            results['errors'].append({
                'case_id': i + 1,
                'patient_id': patient.patient_id,
                'trial_id': trial['nct_id'],
                'error': str(e)
            })
            results['incorrect'] += 1
    
    # Calculate metrics
    tp = results['true_positives']
    tn = results['true_negatives']
    fp = results['false_positives']
    fn = results['false_negatives']
    
    total = tp + tn + fp + fn
    results['accuracy'] = (tp + tn) / total if total > 0 else 0.0
    results['precision'] = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    results['recall'] = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    results['f1_score'] = 2 * (results['precision'] * results['recall']) / (results['precision'] + results['recall']) if (results['precision'] + results['recall']) > 0 else 0.0
    
    return results


def print_results_summary(all_results):
    """Print a summary table of all matcher results."""
    
    rprint("\n[bold yellow]"+ "="*80 + "[/bold yellow]")
    rprint("[bold yellow]EVALUATION SUMMARY[/bold yellow]")
    rprint("[bold yellow]"+ "="*80 + "[/bold yellow]\n")
    
    # Create summary table
    table = Table(title="Matcher Performance Comparison")
    table.add_column("Matcher", style="cyan", justify="left")
    table.add_column("Accuracy", justify="right", style="green")
    table.add_column("Precision", justify="right", style="blue")
    table.add_column("Recall", justify="right", style="magenta")
    table.add_column("F1 Score", justify="right", style="yellow")
    table.add_column("Correct", justify="right")
    table.add_column("Total", justify="right")
    
    for results in all_results:
        table.add_row(
            results['matcher_name'].title(),
            f"{results['accuracy']*100:.1f}%",
            f"{results['precision']*100:.1f}%",
            f"{results['recall']*100:.1f}%",
            f"{results['f1_score']*100:.1f}%",
            str(results['correct']),
            str(results['total_cases'])
        )
    
    console.print(table)
    
    # Confusion matrices
    rprint("\n[bold yellow]Confusion Matrices:[/bold yellow]\n")
    
    for results in all_results:
        cm_table = Table(title=f"{results['matcher_name'].title()} Confusion Matrix")
        cm_table.add_column("", style="cyan")
        cm_table.add_column("Predicted: Eligible", justify="center")
        cm_table.add_column("Predicted: Ineligible", justify="center")
        
        cm_table.add_row(
            "Actual: Eligible",
            f"[green]{results['true_positives']}[/green] (TP)",
            f"[red]{results['false_negatives']}[/red] (FN)"
        )
        cm_table.add_row(
            "Actual: Ineligible",
            f"[red]{results['false_positives']}[/red] (FP)",
            f"[green]{results['true_negatives']}[/green] (TN)"
        )
        
        console.print(cm_table)
        print()


def print_detailed_errors(all_results):
    """Print detailed information about incorrect predictions."""
    
    rprint("[bold red]Detailed Error Analysis:[/bold red]\n")
    
    for results in all_results:
        incorrect_cases = [p for p in results['predictions'] if not p['correct']]
        
        if not incorrect_cases:
            rprint(f"[green]✓ {results['matcher_name'].title()}: No errors![/green]\n")
            continue
        
        rprint(f"[yellow]{results['matcher_name'].title()}: {len(incorrect_cases)} incorrect predictions[/yellow]")
        
        for case in incorrect_cases[:5]:  # Show first 5 errors
            rprint(f"\n  [dim]Case {case['case_id']}:[/dim]")
            rprint(f"  Patient: [cyan]{case['patient_id']}[/cyan]")
            rprint(f"  Trial: [cyan]{case['trial_id']}[/cyan]")
            rprint(f"  Expected: [green]{case['expected']}[/green], Got: [red]{case['predicted']}[/red]")
            rprint(f"  Confidence: {case['confidence']:.2f}")
            rprint(f"  Reasoning: {case['reasoning']}")
        
        if len(incorrect_cases) > 5:
            rprint(f"\n  [dim]... and {len(incorrect_cases) - 5} more errors[/dim]")
        
        print()
    
    # Print errors (exceptions)
    for results in all_results:
        if results['errors']:
            rprint(f"[bold red]{results['matcher_name'].title()}: {len(results['errors'])} exceptions occurred[/bold red]")
            for error in results['errors'][:3]:
                rprint(f"  Case {error['case_id']}: {error['error']}")
            print()


def main():
    """Run comprehensive evaluation."""
    
    console.print(Panel.fit(
        "[bold cyan]Clinical Trial Matcher Comprehensive Evaluation[/bold cyan]\n"
        "Testing all three matchers against realistic patient-trial pairs",
        border_style="cyan"
    ))
    
    # Load test cases
    test_cases_path = Path('data/evaluation/realistic_test_cases.json')
    
    if not test_cases_path.exists():
        rprint("[red]Error: Test cases not found. Run create_realistic_test_cases.py first.[/red]")
        return
    
    with open(test_cases_path, 'r') as f:
        data = json.load(f)
        test_cases = data['cases']
    
    rprint(f"\n[green]✓ Loaded {len(test_cases)} test cases from {data['num_trials']} trials[/green]")
    rprint(f"[dim]Created: {data['created_at']}[/dim]\n")
    
    # Initialize matchers
    rprint("[yellow]Initializing matchers...[/yellow]")
    rule_matcher = RuleBasedMatcher()
    llm_matcher = LLMMatcher()
    hybrid_matcher = HybridMatcher()
    rprint("[green]✓ All matchers initialized[/green]\n")
    
    # Evaluate each matcher
    all_results = []
    
    # 1. Rule-based matcher
    rule_results = evaluate_matcher(rule_matcher, 'rule-based', test_cases)
    all_results.append(rule_results)
    
    # 2. LLM-based matcher
    llm_results = evaluate_matcher(llm_matcher, 'llm-based', test_cases)
    all_results.append(llm_results)
    
    # 3. Hybrid matcher
    hybrid_results = evaluate_matcher(hybrid_matcher, 'hybrid', test_cases)
    all_results.append(hybrid_results)
    
    # Print summary
    print_results_summary(all_results)
    
    # Print detailed errors
    print_detailed_errors(all_results)
    
    # Save detailed results
    output_path = Path('data/evaluation/comprehensive_evaluation_results.json')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'test_cases_used': len(test_cases),
            'results': all_results
        }, f, indent=2)
    
    rprint(f"\n[green]✓ Detailed results saved to: {output_path}[/green]")
    
    # Final verdict
    rprint("\n" + "="*80)
    rprint("[bold cyan]FINAL VERDICT:[/bold cyan]\n")
    
    best_accuracy = max(r['accuracy'] for r in all_results)
    best_matcher = [r for r in all_results if r['accuracy'] == best_accuracy][0]
    
    rprint(f"🏆 Best Performer: [bold green]{best_matcher['matcher_name'].title()}[/bold green]")
    rprint(f"   Accuracy: [green]{best_accuracy*100:.1f}%[/green]")
    rprint(f"   F1 Score: [green]{best_matcher['f1_score']*100:.1f}%[/green]")
    
    # Recommendations
    rprint("\n[bold yellow]Recommendations:[/bold yellow]")
    
    if best_matcher['accuracy'] >= 0.9:
        rprint("  ✅ Excellent performance! System is ready for production use.")
    elif best_matcher['accuracy'] >= 0.7:
        rprint("  ⚠️  Good performance, but consider fine-tuning for better accuracy.")
    else:
        rprint("  ❌ Performance needs improvement. Review matching logic and criteria.")
    
    rprint("\n" + "="*80 + "\n")


if __name__ == "__main__":
    main()
