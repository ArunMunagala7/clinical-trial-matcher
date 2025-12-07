"""
Detailed pipeline with comprehensive visibility into each stage.
Shows examples, statistics, and intermediate results.
"""
import json
import random
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax
from rich.tree import Tree
from rich import print as rprint

from src.patient_generation.generate_patients import PatientGenerator, load_conditions_from_trials, save_patients
from src.matching.rule_matcher import RuleBasedMatcher
from src.matching.llm_matcher import LLMMatcher
from src.matching.hybrid_matcher import HybridMatcher
from src.knowledge_graph.neo4j_client import Neo4jClient
from src.knowledge_graph.graph_builder import GraphBuilder
from src.data_acquisition.fetch_trials import ClinicalTrialsAPI, parse_trial_data
from src.utils import RAW_DATA_DIR, PATIENTS_DIR, setup_logger, DISEASE_AREAS

console = Console()
logger = setup_logger(__name__)


def print_header(title: str):
    """Print a formatted section header."""
    console.print(f"\n{'='*80}", style="bold cyan")
    console.print(f"{title.center(80)}", style="bold cyan")
    console.print(f"{'='*80}\n", style="bold cyan")


def print_subheader(title: str):
    """Print a formatted subsection header."""
    console.print(f"\n{title}", style="bold yellow")
    console.print(f"{'-'*len(title)}", style="yellow")


def show_trial_example(trial: dict, index: int = 1):
    """Display a detailed trial example."""
    print_subheader(f"Example Trial #{index}: {trial.get('nct_id', 'N/A')}")
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Field", style="cyan", width=20)
    table.add_column("Value", style="white")
    
    table.add_row("NCT ID", trial.get('nct_id', 'N/A'))
    table.add_row("Title", trial.get('title', 'N/A')[:100] + "...")
    table.add_row("Status", trial.get('status', 'N/A'))
    table.add_row("Phase", str(trial.get('phase', 'N/A')))
    table.add_row("Age Range", f"{trial.get('min_age', 'N/A')} - {trial.get('max_age', 'N/A')}")
    table.add_row("Sex", trial.get('sex', 'N/A'))
    table.add_row("Conditions", ", ".join(trial.get('conditions', [])[:3]))
    
    console.print(table)
    
    # Show eligibility criteria sample
    if trial.get('eligibility_criteria'):
        criteria_text = trial['eligibility_criteria'][:300] + "..."
        console.print("\n[bold]Eligibility Criteria (excerpt):[/bold]")
        console.print(Panel(criteria_text, border_style="blue"))


def show_patient_example(patient, index: int = 1):
    """Display a detailed patient example."""
    print_subheader(f"Example Patient #{index}: {patient.patient_id}")
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Field", style="cyan", width=20)
    table.add_column("Value", style="white")
    
    table.add_row("Patient ID", patient.patient_id)
    table.add_row("Age", str(patient.age))
    table.add_row("Sex", patient.sex)
    table.add_row("Conditions", ", ".join(patient.conditions))
    table.add_row("Medications", ", ".join(patient.medications[:3]) + "..." if len(patient.medications) > 3 else ", ".join(patient.medications))
    table.add_row("Performance Status", f"ECOG {patient.performance_status}")
    
    console.print(table)
    
    # Lab values
    console.print("\n[bold]Lab Values:[/bold]")
    lab_table = Table(show_header=False)
    for test, value in list(patient.lab_values.items())[:4]:
        lab_table.add_row(f"  {test}", f"{value}")
    console.print(lab_table)
    
    # Medical history
    console.print("\n[bold]Medical History:[/bold]")
    console.print(Panel(patient.medical_history, border_style="green"))


def show_knowledge_graph_stats(stats: dict):
    """Display knowledge graph statistics and structure."""
    print_subheader("Knowledge Graph Statistics")
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Entity Type", style="cyan", width=25)
    table.add_column("Count", style="green", justify="right")
    
    table.add_row("Trials", str(stats.get('trials', 0)))
    table.add_row("Conditions", str(stats.get('conditions', 0)))
    table.add_row("Interventions", str(stats.get('interventions', 0)))
    table.add_row("Eligibility Criteria", str(stats.get('criteria', 0)))
    table.add_row("Locations", str(stats.get('locations', 0)))
    table.add_row("Total Relationships", str(stats.get('total_relationships', 0)))
    
    console.print(table)


def show_graph_structure_example(neo4j_client: Neo4jClient):
    """Show example of graph structure with actual data."""
    print_subheader("Knowledge Graph Structure Example")
    
    # Get a sample trial with all its relationships
    query = """
    MATCH (t:Trial)
    WITH t LIMIT 1
    OPTIONAL MATCH (t)-[:HAS_CONDITION]->(c:Condition)
    OPTIONAL MATCH (t)-[:REQUIRES_INTERVENTION]->(i:Intervention)
    OPTIONAL MATCH (t)-[:HAS_CRITERION]->(cr:EligibilityCriterion)
    RETURN t.nct_id as nct_id, 
           t.title as title,
           collect(DISTINCT c.name)[..3] as conditions,
           collect(DISTINCT i.name)[..3] as interventions,
           count(DISTINCT cr) as num_criteria
    """
    
    result = neo4j_client.execute_query(query, {})
    
    if result:
        trial_data = result[0]
        
        # Create a tree visualization
        tree = Tree(f"[bold cyan]Trial: {trial_data['nct_id']}[/bold cyan]")
        tree.add(f"[yellow]Title: {trial_data['title'][:60]}...[/yellow]")
        
        # Conditions branch
        conditions_branch = tree.add("[green]Conditions[/green]")
        for condition in trial_data['conditions']:
            conditions_branch.add(f"• {condition}")
        
        # Interventions branch
        interventions_branch = tree.add("[blue]Interventions[/blue]")
        for intervention in trial_data['interventions']:
            interventions_branch.add(f"• {intervention}")
        
        # Criteria
        tree.add(f"[magenta]Eligibility Criteria: {trial_data['num_criteria']} total[/magenta]")
        
        console.print(tree)


def show_matching_process(patient, trial, evaluation: dict):
    """Show detailed matching process for one patient-trial pair."""
    print_subheader(f"Matching: {patient.patient_id} ↔ {trial.get('nct_id')}")
    
    console.print(f"\n[bold]Patient:[/bold] {patient.age}yo {patient.sex}")
    console.print(f"[bold]Conditions:[/bold] {', '.join(patient.conditions[:2])}")
    console.print(f"\n[bold]Trial:[/bold] {trial.get('title', '')[:80]}...")
    console.print(f"[bold]Age Range:[/bold] {trial.get('min_age')} - {trial.get('max_age')}")
    console.print(f"[bold]Sex:[/bold] {trial.get('sex')}")
    
    # Show evaluation results
    console.print(f"\n[bold]Match Evaluation:[/bold]")
    
    result_table = Table(show_header=False, box=None)
    result_table.add_column("Criteria", style="cyan")
    result_table.add_column("Status", style="white")
    
    result_table.add_row("Eligible", "✓ Yes" if evaluation.get('eligible') else "✗ No")
    result_table.add_row("Match Score", f"{evaluation.get('match_score', 0):.2f}")
    result_table.add_row("Confidence", f"{evaluation.get('confidence', 0):.2f}")
    
    console.print(result_table)
    
    # Show detailed criteria checks
    if evaluation.get('details'):
        console.print("\n[bold]Criteria Checks:[/bold]")
        criteria_table = Table(show_header=True, header_style="bold")
        criteria_table.add_column("Check", style="cyan")
        criteria_table.add_column("Result", style="white")
        
        for key, value in evaluation['details'].items():
            status = "✓" if value else "✗"
            criteria_table.add_row(key.replace('_', ' ').title(), status)
        
        console.print(criteria_table)


def step1_fetch_trials():
    """Step 1: Fetch trials with detailed output."""
    print_header("STEP 1: FETCHING CLINICAL TRIALS")
    
    console.print("[bold]Fetching trials from ClinicalTrials.gov API...[/bold]\n")
    
    # Fetch trials
    api = ClinicalTrialsAPI()
    raw_trials = api.fetch_trials_by_diseases(DISEASE_AREAS, trials_per_disease=50)
    
    # Parse trials
    console.print(f"[yellow]Parsing {len(raw_trials)} trials...[/yellow]")
    trials = []
    for trial in raw_trials[:50]:  # Limit for demo
        try:
            parsed = parse_trial_data(trial)
            trials.append(parsed)
        except Exception as e:
            logger.debug(f"Error parsing trial: {e}")
    
    # Show statistics
    print_subheader("Trial Collection Statistics")
    console.print(f"Total trials fetched: [bold green]{len(trials)}[/bold green]")
    
    # Disease distribution
    disease_counts = {}
    for trial in trials:
        for condition in trial.get('conditions', []):
            disease_counts[condition] = disease_counts.get(condition, 0) + 1
    
    top_diseases = sorted(disease_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    
    disease_table = Table(show_header=True, header_style="bold magenta")
    disease_table.add_column("Condition", style="cyan")
    disease_table.add_column("# Trials", style="green", justify="right")
    
    for disease, count in top_diseases:
        disease_table.add_row(disease, str(count))
    
    console.print(disease_table)
    
    # Show example trials
    console.print("\n")
    for i in range(min(2, len(trials))):
        show_trial_example(trials[i], i + 1)
    
    return trials


def step2_build_graph(trials):
    """Step 2: Build knowledge graph with detailed output."""
    print_header("STEP 2: BUILDING KNOWLEDGE GRAPH")
    
    console.print("[bold]Connecting to Neo4j and building graph...[/bold]\n")
    
    # Build graph
    neo4j_client = Neo4jClient()
    builder = GraphBuilder(neo4j_client)
    
    console.print("[yellow]Clearing existing data and initializing graph...[/yellow]")
    builder.initialize_graph(clear_existing=True)
    
    console.print(f"[yellow]Processing {len(trials)} trials...[/yellow]\n")
    builder.build_graph_from_trials(trials)
    
    # Get statistics
    stats = neo4j_client.get_database_stats()
    
    # Show statistics
    show_knowledge_graph_stats(stats)
    
    # Show graph structure example
    console.print("\n")
    show_graph_structure_example(neo4j_client)
    
    # Show sample queries
    print_subheader("Example Graph Queries")
    
    # Query 1: Trials for a specific condition
    console.print("\n[bold cyan]Query:[/bold cyan] Find trials for 'Diabetes'")
    query = """
    MATCH (t:Trial)-[:HAS_CONDITION]->(c:Condition)
    WHERE toLower(c.name) CONTAINS 'diabetes'
    RETURN t.nct_id as nct_id, t.title as title
    LIMIT 3
    """
    results = neo4j_client.execute_query(query, {})
    for r in results:
        console.print(f"  • {r['nct_id']}: {r['title'][:70]}...")
    
    # Query 2: Common interventions
    console.print("\n[bold cyan]Query:[/bold cyan] Most common interventions")
    query = """
    MATCH (i:Intervention)<-[:REQUIRES_INTERVENTION]-(t:Trial)
    RETURN i.name as intervention, count(t) as trial_count
    ORDER BY trial_count DESC
    LIMIT 5
    """
    results = neo4j_client.execute_query(query, {})
    intervention_table = Table(show_header=False)
    for r in results:
        intervention_table.add_row(f"  {r['intervention']}", f"{r['trial_count']} trials")
    console.print(intervention_table)
    
    return neo4j_client, stats


def step3_generate_patients(trials):
    """Step 3: Generate patients with detailed output."""
    print_header("STEP 3: GENERATING SYNTHETIC PATIENTS")
    
    # Load conditions
    conditions_pool = load_conditions_from_trials()
    console.print(f"[bold]Condition pool:[/bold] {len(conditions_pool)} unique conditions from trials\n")
    
    # Generate patients
    generator = PatientGenerator(conditions_pool=conditions_pool)
    num_patients = 20  # Smaller number for detailed view
    
    console.print(f"[yellow]Generating {num_patients} synthetic patients using GPT-4o-mini...[/yellow]\n")
    patients = generator.generate_patients(num_patients)
    
    # Save patients
    save_patients(patients, "patients_demo.json")
    
    # Statistics
    print_subheader("Patient Generation Statistics")
    
    age_ranges = {"18-30": 0, "31-50": 0, "51-70": 0, "70+": 0}
    sex_counts = {"MALE": 0, "FEMALE": 0}
    condition_counts = {}
    
    for patient in patients:
        # Age
        if patient.age <= 30:
            age_ranges["18-30"] += 1
        elif patient.age <= 50:
            age_ranges["31-50"] += 1
        elif patient.age <= 70:
            age_ranges["51-70"] += 1
        else:
            age_ranges["70+"] += 1
        
        # Sex
        sex_counts[patient.sex] = sex_counts.get(patient.sex, 0) + 1
        
        # Conditions
        for condition in patient.conditions:
            condition_counts[condition] = condition_counts.get(condition, 0) + 1
    
    # Age distribution
    console.print("\n[bold]Age Distribution:[/bold]")
    age_table = Table(show_header=False)
    for age_range, count in age_ranges.items():
        age_table.add_row(age_range, str(count))
    console.print(age_table)
    
    # Sex distribution
    console.print("\n[bold]Sex Distribution:[/bold]")
    console.print(f"  Male: {sex_counts['MALE']}")
    console.print(f"  Female: {sex_counts['FEMALE']}")
    
    # Top conditions
    console.print("\n[bold]Most Common Conditions:[/bold]")
    top_conditions = sorted(condition_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    cond_table = Table(show_header=False)
    for cond, count in top_conditions:
        cond_table.add_row(f"  {cond}", str(count))
    console.print(cond_table)
    
    # Show example patients
    console.print("\n")
    for i in range(min(3, len(patients))):
        show_patient_example(patients[i], i + 1)
    
    return patients


def step4_demonstrate_matching(patients, trials, neo4j_client):
    """Step 4: Demonstrate matching with detailed output."""
    print_header("STEP 4: MATCHING DEMONSTRATION")
    
    # Initialize matchers
    rule_matcher = RuleBasedMatcher()
    hybrid_matcher = HybridMatcher(neo4j_client=neo4j_client, use_llm=False)
    
    # Pick a patient
    patient = random.choice(patients)
    
    console.print(f"[bold]Selected Patient: {patient.patient_id}[/bold]")
    console.print(f"Age: {patient.age}, Sex: {patient.sex}")
    console.print(f"Conditions: {', '.join(patient.conditions)}\n")
    
    # Method 1: Rule-based matching
    print_subheader("Method 1: Rule-Based Matching")
    console.print("[yellow]Evaluating all trials using rule-based criteria...[/yellow]\n")
    
    rule_matches = []
    for trial in trials[:50]:  # Limit for demo
        evaluation = rule_matcher.evaluate_trial(patient, trial)
        if evaluation['match_score'] > 0:
            rule_matches.append((trial, evaluation))
    
    rule_matches.sort(key=lambda x: x[1]['match_score'], reverse=True)
    
    console.print(f"[bold green]Found {len(rule_matches)} potential matches[/bold green]\n")
    
    # Show top matches
    if rule_matches:
        console.print("[bold]Top 3 Rule-Based Matches:[/bold]\n")
        match_table = Table(show_header=True, header_style="bold magenta")
        match_table.add_column("Rank", style="cyan", width=5)
        match_table.add_column("NCT ID", style="yellow", width=15)
        match_table.add_column("Title", style="white", width=40)
        match_table.add_column("Score", style="green", justify="right", width=8)
        
        for i, (trial, eval_result) in enumerate(rule_matches[:3], 1):
            match_table.add_row(
                str(i),
                trial['nct_id'],
                trial['title'][:37] + "...",
                f"{eval_result['match_score']:.2f}"
            )
        
        console.print(match_table)
        
        # Show detailed evaluation for top match
        console.print("\n")
        show_matching_process(patient, rule_matches[0][0], rule_matches[0][1])
    
    # Method 2: Graph-based retrieval (Hybrid without LLM)
    print_subheader("\nMethod 2: Graph-Based Retrieval")
    console.print("[yellow]Using knowledge graph to find candidate trials...[/yellow]\n")
    
    graph_matches = hybrid_matcher.find_matching_trials(patient, top_k=10)
    
    console.print(f"[bold green]Retrieved {len(graph_matches)} matches from graph[/bold green]\n")
    
    if graph_matches:
        console.print("[bold]Top Graph-Based Matches:[/bold]\n")
        graph_table = Table(show_header=True, header_style="bold magenta")
        graph_table.add_column("Rank", style="cyan", width=5)
        graph_table.add_column("NCT ID", style="yellow", width=15)
        graph_table.add_column("Title", style="white", width=40)
        graph_table.add_column("Score", style="green", justify="right", width=8)
        
        for i, match in enumerate(graph_matches[:3], 1):
            graph_table.add_row(
                str(i),
                match['nct_id'],
                match.get('trial_title', '')[:37] + "...",
                f"{match.get('combined_score', 0):.2f}"
            )
        
        console.print(graph_table)
    
    # Comparison
    print_subheader("\nMethod Comparison")
    comparison_table = Table(show_header=True, header_style="bold magenta")
    comparison_table.add_column("Method", style="cyan", width=25)
    comparison_table.add_column("Matches Found", style="green", justify="right")
    comparison_table.add_column("Speed", style="yellow")
    comparison_table.add_column("Accuracy", style="blue")
    
    comparison_table.add_row("Rule-Based", str(len(rule_matches)), "Fast", "High (explicit rules)")
    comparison_table.add_row("Graph-Based", str(len(graph_matches)), "Very Fast", "Good (semantic matching)")
    comparison_table.add_row("LLM-Based", "N/A (not run)", "Slow", "Very High (nuanced)")
    
    console.print(comparison_table)


def main():
    """Run the detailed pipeline."""
    console.print("\n")
    console.print(Panel.fit(
        "[bold cyan]AI-Powered Clinical Trial Matching System[/bold cyan]\n"
        "[yellow]Detailed Pipeline with Full Visibility[/yellow]",
        border_style="cyan"
    ))
    
    try:
        # Step 1: Fetch trials
        trials = step1_fetch_trials()
        
        console.print("\n[dim]Press Ctrl+C to stop at any time...[/dim]\n")
        import time
        time.sleep(2)
        
        # Step 2: Build knowledge graph
        neo4j_client, stats = step2_build_graph(trials)
        
        time.sleep(2)
        
        # Step 3: Generate patients
        patients = step3_generate_patients(trials)
        
        time.sleep(2)
        
        # Step 4: Demonstrate matching
        step4_demonstrate_matching(patients, trials, neo4j_client)
        
        # Final summary
        print_header("PIPELINE COMPLETE")
        
        summary_table = Table(show_header=True, header_style="bold magenta")
        summary_table.add_column("Component", style="cyan", width=30)
        summary_table.add_column("Count", style="green", justify="right")
        
        summary_table.add_row("Clinical Trials", str(len(trials)))
        summary_table.add_row("Conditions in Graph", str(stats.get('conditions', 0)))
        summary_table.add_row("Interventions in Graph", str(stats.get('interventions', 0)))
        summary_table.add_row("Graph Relationships", str(stats.get('total_relationships', 0)))
        summary_table.add_row("Synthetic Patients", str(len(patients)))
        
        console.print(summary_table)
        
        console.print("\n[bold green]✓ Pipeline completed successfully![/bold green]")
        console.print("\n[dim]All data has been saved to the data/ directory.[/dim]")
        
        # Cleanup
        neo4j_client.close()
        
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Pipeline interrupted by user.[/yellow]")
    except Exception as e:
        console.print(f"\n\n[bold red]Error: {e}[/bold red]")
        import traceback
        console.print(traceback.format_exc())


if __name__ == "__main__":
    main()
