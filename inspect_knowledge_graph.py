"""
Knowledge Graph Inspection Tool
Connects to Neo4j and shows detailed information about the clinical trial knowledge graph.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.knowledge_graph.neo4j_client import Neo4jClient
from rich.console import Console
from rich.table import Table
from rich import print as rprint

console = Console()

def main():
    """Inspect the Neo4j knowledge graph."""
    
    rprint("\n[bold cyan]="*40)
    rprint("[bold cyan]KNOWLEDGE GRAPH INSPECTION")
    rprint("[bold cyan]="*40 + "\n")
    
    # Connect to Neo4j
    try:
        neo4j = Neo4jClient()
        rprint("[green]✓ Connected to Neo4j[/green]\n")
    except Exception as e:
        rprint(f"[red]✗ Failed to connect to Neo4j: {e}[/red]")
        return
    
    # 1. Node Counts
    rprint("[bold yellow]📊 Node Statistics[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    node_table = Table(title="Node Counts by Type")
    node_table.add_column("Node Type", style="cyan")
    node_table.add_column("Count", justify="right", style="magenta")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH (n)
            RETURN DISTINCT labels(n)[0] as type, count(*) as count
            ORDER BY count DESC
        """)
        total_nodes = 0
        for record in result:
            node_table.add_row(record['type'], str(record['count']))
            total_nodes += record['count']
    
    console.print(node_table)
    rprint(f"\n[bold]Total Nodes: {total_nodes:,}[/bold]\n")
    
    # 2. Relationship Counts
    rprint("[bold yellow]🔗 Relationship Statistics[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    rel_table = Table(title="Relationship Counts by Type")
    rel_table.add_column("Relationship Type", style="green")
    rel_table.add_column("Count", justify="right", style="magenta")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH ()-[r]->()
            RETURN type(r) as relationship, count(*) as count
            ORDER BY count DESC
        """)
        total_rels = 0
        for record in result:
            rel_table.add_row(record['relationship'], str(record['count']))
            total_rels += record['count']
    
    console.print(rel_table)
    rprint(f"\n[bold]Total Relationships: {total_rels:,}[/bold]\n")
    
    # 3. Sample Trials
    rprint("[bold yellow]🏥 Sample Clinical Trials[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH (t:Trial)
            RETURN t.nct_id as nct_id, t.title as title, t.phase as phase
            LIMIT 5
        """)
        for i, record in enumerate(result, 1):
            rprint(f"\n[cyan]{i}. {record['nct_id']}[/cyan]")
            if record['phase']:
                rprint(f"   [dim]Phase: {record['phase']}[/dim]")
            rprint(f"   {record['title'][:90]}...")
    
    print()
    
    # 4. Trial-Condition Network
    rprint("[bold yellow]🔍 Trial-Condition Connections (Sample)[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH (t:Trial)-[:HAS_CONDITION]->(c:Condition)
            RETURN t.nct_id as trial, c.name as condition
            LIMIT 10
        """)
        for record in result:
            rprint(f"  [cyan]{record['trial']}[/cyan] [dim]→[/dim] [green]{record['condition']}[/green]")
    
    print()
    
    # 5. Most Common Conditions
    rprint("[bold yellow]📈 Top 10 Most Studied Conditions[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    condition_table = Table()
    condition_table.add_column("Rank", style="dim")
    condition_table.add_column("Condition", style="green")
    condition_table.add_column("Trials", justify="right", style="cyan")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH (c:Condition)<-[:HAS_CONDITION]-(t:Trial)
            RETURN c.name as condition, count(t) as trial_count
            ORDER BY trial_count DESC
            LIMIT 10
        """)
        for i, record in enumerate(result, 1):
            condition_table.add_row(
                str(i),
                record['condition'],
                str(record['trial_count'])
            )
    
    console.print(condition_table)
    print()
    
    # 6. Most Common Interventions
    rprint("[bold yellow]💊 Top 10 Most Used Interventions[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    intervention_table = Table()
    intervention_table.add_column("Rank", style="dim")
    intervention_table.add_column("Intervention", style="blue")
    intervention_table.add_column("Trials", justify="right", style="cyan")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH (i:Intervention)<-[:REQUIRES_INTERVENTION]-(t:Trial)
            RETURN i.name as intervention, count(t) as trial_count
            ORDER BY trial_count DESC
            LIMIT 10
        """)
        for i, record in enumerate(result, 1):
            intervention_table.add_row(
                str(i),
                record['intervention'],
                str(record['trial_count'])
            )
    
    console.print(intervention_table)
    print()
    
    # 7. Age Distribution
    rprint("[bold yellow]📅 Age Eligibility Distribution[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    with neo4j.driver.session() as session:
        result = session.run("""
            MATCH (t:Trial)
            WHERE t.min_age IS NOT NULL
            RETURN 
                min(toInteger(t.min_age)) as youngest_min,
                max(toInteger(t.min_age)) as oldest_min,
                avg(toInteger(t.min_age)) as avg_min,
                count(*) as trials_with_age
        """)
        record = result.single()
        if record:
            rprint(f"  Trials with age criteria: [cyan]{record['trials_with_age']}[/cyan]")
            rprint(f"  Minimum age range: [green]{record['youngest_min']}[/green] to [green]{record['oldest_min']}[/green]")
            rprint(f"  Average minimum age: [yellow]{record['avg_min']:.1f}[/yellow]")
    
    print()
    
    # 8. Patient Nodes (if any)
    rprint("[bold yellow]👥 Patient Data in Graph[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    with neo4j.driver.session() as session:
        result = session.run("MATCH (p:Patient) RETURN count(p) as patient_count")
        record = result.single()
        patient_count = record['patient_count'] if record else 0
        
        if patient_count > 0:
            rprint(f"  [green]✓ Found {patient_count} patient nodes in graph[/green]")
            
            # Show sample patient-trial relationships
            result = session.run("""
                MATCH (p:Patient)-[r]->(t:Trial)
                RETURN p.patient_id as patient, type(r) as relationship, t.nct_id as trial
                LIMIT 5
            """)
            rprint("\n  Sample Patient-Trial Relationships:")
            for record in result:
                rprint(f"    [cyan]{record['patient']}[/cyan] [dim]--[{record['relationship']}]-->[/dim] [green]{record['trial']}[/green]")
        else:
            rprint("  [dim]ℹ No patient nodes found (patients not added to graph yet)[/dim]")
    
    print()
    
    # 9. Graph Density
    rprint("[bold yellow]📊 Graph Density Metrics[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    with neo4j.driver.session() as session:
        # Average connections per trial
        result = session.run("""
            MATCH (t:Trial)-[r]-()
            WITH t, count(r) as connections
            RETURN count(DISTINCT t) as trials, avg(connections) as avg_connections
        """)
        record = result.single()
        if record:
            rprint(f"  Total trials: [cyan]{record['trials']}[/cyan]")
            rprint(f"  Average connections per trial: [yellow]{record['avg_connections']:.1f}[/yellow]")
        
        # Most connected trial
        result = session.run("""
            MATCH (t:Trial)-[r]-()
            WITH t, count(r) as connections
            ORDER BY connections DESC
            LIMIT 1
            RETURN t.nct_id as nct_id, t.title as title, connections
        """)
        record = result.single()
        if record:
            rprint(f"\n  Most connected trial: [cyan]{record['nct_id']}[/cyan]")
            rprint(f"  Connections: [green]{record['connections']}[/green]")
            rprint(f"  Title: {record['title'][:70]}...")
    
    print()
    
    # 10. Useful Queries
    rprint("[bold yellow]💡 Useful Cypher Queries[/bold yellow]")
    rprint("[dim]─"*80 + "[/dim]")
    
    rprint("""
[dim]Find trials for a condition:[/dim]
[cyan]MATCH (t:Trial)-[:HAS_CONDITION]->(c:Condition)
WHERE c.name CONTAINS 'Diabetes'
RETURN t.nct_id, t.title
LIMIT 20[/cyan]

[dim]Find trials by age range:[/dim]
[cyan]MATCH (t:Trial)
WHERE toInteger(t.min_age) <= 50 AND toInteger(t.max_age) >= 50
RETURN t.nct_id, t.title, t.min_age, t.max_age
LIMIT 20[/cyan]

[dim]Visualize trial network:[/dim]
[cyan]MATCH (t:Trial)-[r]-(n)
WHERE t.nct_id = 'NCT06518018'
RETURN t, r, n
LIMIT 50[/cyan]

[dim]Find similar trials:[/dim]
[cyan]MATCH (t1:Trial)-[:HAS_CONDITION]->(c:Condition)<-[:HAS_CONDITION]-(t2:Trial)
WHERE t1.nct_id = 'NCT06518018' AND t1 <> t2
RETURN DISTINCT t2.nct_id, t2.title, count(c) as shared_conditions
ORDER BY shared_conditions DESC
LIMIT 10[/cyan]
    """)
    
    print()
    
    # Close connection
    neo4j.close()
    rprint("[green]✓ Inspection complete![/green]\n")
    
    # Instructions
    rprint("[bold cyan]Next Steps:[/bold cyan]")
    rprint("  1. Open Neo4j Browser: http://localhost:7474")
    rprint("  2. Login with: neo4j / #Faster52!")
    rprint("  3. Try the Cypher queries above")
    rprint("  4. Click on nodes to explore relationships\n")


if __name__ == "__main__":
    main()
