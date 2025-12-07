"""
Detailed logging for evaluation to save complete matching process.
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List
from ..utils import EVALUATION_DIR


class DetailedEvaluationLogger:
    """Logs complete evaluation process with all details."""
    
    def __init__(self, output_dir: Path = None):
        """Initialize logger."""
        if output_dir is None:
            output_dir = EVALUATION_DIR / "detailed_logs"
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create timestamped run directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_dir = self.output_dir / f"run_{timestamp}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        
        # Storage for this run
        self.patients_used = []
        self.trials_used = []
        self.matching_details = {
            'rule_based': [],
            'llm_based': [],
            'hybrid': []
        }
        self.summary = {
            'run_timestamp': timestamp,
            'num_patients': 0,
            'num_trials': 0,
            'matchers_evaluated': []
        }
        
    def log_patients(self, patients: List[Dict[str, Any]]):
        """Save all patients used in evaluation."""
        self.patients_used = patients
        self.summary['num_patients'] = len(patients)
        
        # Save to file
        output_file = self.run_dir / "patients_used.json"
        with open(output_file, 'w') as f:
            json.dump(patients, f, indent=2)
        print(f"✓ Saved {len(patients)} patients to {output_file}")
    
    def log_trials(self, trials: List[Dict[str, Any]]):
        """Save all trials used in evaluation."""
        self.trials_used = trials
        self.summary['num_trials'] = len(trials)
        
        # Save to file
        output_file = self.run_dir / "trials_used.json"
        with open(output_file, 'w') as f:
            json.dump(trials, f, indent=2)
        print(f"✓ Saved {len(trials)} trials to {output_file}")
    
    def log_match_decision(
        self,
        matcher_type: str,
        patient_id: str,
        trial_id: str,
        patient_data: Dict[str, Any],
        trial_data: Dict[str, Any],
        decision: bool,
        score: float,
        reasoning: str = None,
        checks_performed: Dict[str, Any] = None
    ):
        """
        Log a single matching decision with complete details.
        
        Args:
            matcher_type: 'rule_based', 'llm_based', or 'hybrid'
            patient_id: Patient ID
            trial_id: Trial NCT ID
            patient_data: Complete patient profile
            trial_data: Complete trial information
            decision: True if eligible, False if not
            score: Confidence/match score
            reasoning: Explanation (for LLM/hybrid)
            checks_performed: Dict of individual checks (for rule-based)
        """
        match_record = {
            'patient_id': patient_id,
            'trial_id': trial_id,
            'decision': decision,
            'score': score,
            'timestamp': datetime.now().isoformat(),
            'patient_summary': {
                'age': patient_data.get('age'),
                'sex': patient_data.get('sex'),
                'conditions': patient_data.get('conditions', []),
                'ecog_status': patient_data.get('performance_status', 'Unknown')  # performance_status is an int, not a dict
            },
            'trial_summary': {
                'title': trial_data.get('title'),
                'phase': trial_data.get('phase'),
                'conditions': trial_data.get('conditions', [])
            }
        }
        
        # Add matcher-specific details
        if matcher_type == 'rule_based' and checks_performed:
            match_record['checks_performed'] = checks_performed
            match_record['reasoning'] = self._format_rule_reasoning(checks_performed)
        elif matcher_type in ['llm_based', 'hybrid'] and reasoning:
            match_record['reasoning'] = reasoning
        
        # Store in memory
        self.matching_details[matcher_type].append(match_record)
    
    def _format_rule_reasoning(self, checks: Dict[str, Any]) -> str:
        """Format rule-based checks into human-readable reasoning."""
        passed = []
        failed = []
        
        for check_name, result in checks.items():
            if result.get('passed', False):
                passed.append(f"✓ {check_name}: {result.get('reason', 'OK')}")
            else:
                failed.append(f"✗ {check_name}: {result.get('reason', 'Failed')}")
        
        reasoning = []
        if failed:
            reasoning.append("INELIGIBLE - Failed checks:")
            reasoning.extend(failed)
        if passed:
            reasoning.append("\nPassed checks:")
            reasoning.extend(passed)
        
        return '\n'.join(reasoning) if reasoning else "No checks performed"
    
    def save_matcher_results(self, matcher_type: str):
        """Save all matching decisions for a specific matcher."""
        if matcher_type not in self.matching_details:
            return
        
        matches = self.matching_details[matcher_type]
        if not matches:
            return
        
        # Save detailed matches
        output_file = self.run_dir / f"{matcher_type}_matches.json"
        with open(output_file, 'w') as f:
            json.dump(matches, f, indent=2)
        print(f"✓ Saved {len(matches)} {matcher_type} match decisions to {output_file}")
        
        # Create human-readable report
        self._create_readable_report(matcher_type, matches)
        
        # Update summary
        if matcher_type not in self.summary['matchers_evaluated']:
            self.summary['matchers_evaluated'].append(matcher_type)
    
    def _create_readable_report(self, matcher_type: str, matches: List[Dict[str, Any]]):
        """Create a human-readable markdown report."""
        report_file = self.run_dir / f"{matcher_type}_report.md"
        
        with open(report_file, 'w') as f:
            f.write(f"# {matcher_type.replace('_', ' ').title()} Matching Report\n\n")
            f.write(f"**Total Evaluations:** {len(matches)}\n\n")
            
            eligible = sum(1 for m in matches if m['decision'])
            ineligible = len(matches) - eligible
            f.write(f"**Eligible:** {eligible} ({eligible/len(matches)*100:.1f}%)\n")
            f.write(f"**Ineligible:** {ineligible} ({ineligible/len(matches)*100:.1f}%)\n\n")
            
            f.write("---\n\n")
            
            # Group by patient
            by_patient = {}
            for match in matches:
                pid = match['patient_id']
                if pid not in by_patient:
                    by_patient[pid] = []
                by_patient[pid].append(match)
            
            # Write each patient's matches
            for patient_id, patient_matches in by_patient.items():
                f.write(f"## Patient: {patient_id}\n\n")
                
                # Patient summary
                first_match = patient_matches[0]
                ps = first_match['patient_summary']
                f.write(f"**Demographics:** {ps['age']}yo {ps['sex']}\n")
                f.write(f"**Conditions:** {', '.join(ps['conditions']) if ps['conditions'] else 'None'}\n")
                f.write(f"**ECOG Status:** {ps.get('ecog_status', 'Unknown')}\n\n")
                
                # Eligible trials
                eligible_trials = [m for m in patient_matches if m['decision']]
                if eligible_trials:
                    f.write(f"### ✓ Eligible Trials ({len(eligible_trials)})\n\n")
                    for match in eligible_trials:
                        f.write(f"**{match['trial_id']}** - {match['trial_summary']['title']}\n")
                        f.write(f"- **Score:** {match['score']:.2f}\n")
                        if match.get('reasoning'):
                            f.write(f"- **Reasoning:** {match['reasoning'][:200]}...\n")
                        f.write("\n")
                else:
                    f.write("### No Eligible Trials Found\n\n")
                
                # Sample ineligible trials (first 3)
                ineligible_trials = [m for m in patient_matches if not m['decision']]
                if ineligible_trials:
                    f.write(f"### ✗ Sample Ineligible Trials (showing 3 of {len(ineligible_trials)})\n\n")
                    for match in ineligible_trials[:3]:
                        f.write(f"**{match['trial_id']}** - {match['trial_summary']['title']}\n")
                        if match.get('reasoning'):
                            reasoning = match['reasoning']
                            # Extract just the failure reason
                            if '✗' in reasoning:
                                lines = reasoning.split('\n')
                                failed_lines = [l for l in lines if '✗' in l]
                                f.write(f"- **Reason:** {failed_lines[0] if failed_lines else reasoning[:150]}\n")
                            else:
                                f.write(f"- **Reason:** {reasoning[:150]}\n")
                        f.write("\n")
                
                f.write("---\n\n")
        
        print(f"✓ Created readable report: {report_file}")
    
    def save_summary(self, metrics: Dict[str, Any] = None):
        """Save final summary of evaluation run."""
        if metrics:
            self.summary['metrics'] = metrics
        
        summary_file = self.run_dir / "summary.json"
        with open(summary_file, 'w') as f:
            json.dump(self.summary, f, indent=2)
        
        # Create README
        readme_file = self.run_dir / "README.md"
        with open(readme_file, 'w') as f:
            f.write("# Evaluation Run Summary\n\n")
            f.write(f"**Run Time:** {self.summary['run_timestamp']}\n")
            f.write(f"**Patients Evaluated:** {self.summary['num_patients']}\n")
            f.write(f"**Trials in Pool:** {self.summary['num_trials']}\n")
            f.write(f"**Matchers Tested:** {', '.join(self.summary['matchers_evaluated'])}\n\n")
            
            f.write("## Files Generated\n\n")
            f.write("- `patients_used.json` - Complete patient profiles\n")
            f.write("- `trials_used.json` - Complete trial data\n")
            
            for matcher in self.summary['matchers_evaluated']:
                f.write(f"- `{matcher}_matches.json` - All {matcher} decisions (JSON)\n")
                f.write(f"- `{matcher}_report.md` - Human-readable {matcher} report\n")
            
            f.write("\n## Quick Links\n\n")
            for matcher in self.summary['matchers_evaluated']:
                f.write(f"- [{matcher.replace('_', ' ').title()} Report]({matcher}_report.md)\n")
        
        print(f"\n{'='*60}")
        print(f"✓ Evaluation complete!")
        print(f"✓ All logs saved to: {self.run_dir}")
        print(f"✓ View summary: {readme_file}")
        print(f"{'='*60}\n")
        
        return self.run_dir
