# Clinical Trial Matcher Analysis

This notebook provides analysis and visualization of the clinical trial matching system results.

## Setup

```python
import json
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 6)

# Paths
DATA_DIR = Path("../data")
EVAL_DIR = DATA_DIR / "evaluation"
VIZ_DIR = Path("../visualizations")
VIZ_DIR.mkdir(exist_ok=True)
```

## Load Data

```python
# Load evaluation results
with open(EVAL_DIR / "evaluation_results.json", 'r') as f:
    results = json.load(f)

# Load ground truth
with open(EVAL_DIR / "ground_truth.json", 'r') as f:
    ground_truth_data = json.load(f)

print(f"Loaded results for {len(results)} matchers")
```

## Performance Comparison

```python
# Extract metrics
metrics_df = pd.DataFrame([
    {
        'Matcher': name,
        'Accuracy': data['metrics']['accuracy'],
        'Precision': data['metrics']['precision'],
        'Recall': data['metrics']['recall'],
        'F1': data['metrics']['f1'],
        'ROC-AUC': data['metrics'].get('roc_auc', 0),
        'Time (s)': data['elapsed_time']
    }
    for name, data in results.items()
])

metrics_df
```

### Metrics Visualization

```python
# Bar plot comparison
fig, axes = plt.subplots(2, 2, figsize=(14, 10))

metrics_to_plot = ['Accuracy', 'Precision', 'Recall', 'F1']

for idx, metric in enumerate(metrics_to_plot):
    ax = axes[idx // 2, idx % 2]
    sns.barplot(data=metrics_df, x='Matcher', y=metric, ax=ax)
    ax.set_title(f'{metric} Comparison', fontsize=14, fontweight='bold')
    ax.set_ylim(0, 1)
    ax.tick_params(axis='x', rotation=45)

plt.tight_layout()
plt.savefig(VIZ_DIR / 'metrics_comparison.png', dpi=300, bbox_inches='tight')
plt.show()
```

### Confusion Matrix

```python
from sklearn.metrics import confusion_matrix
import numpy as np

# Get confusion matrix for each matcher
fig, axes = plt.subplots(1, len(results), figsize=(5*len(results), 4))

if len(results) == 1:
    axes = [axes]

for idx, (name, data) in enumerate(results.items()):
    metrics = data['metrics']
    
    # Extract confusion matrix values
    tn = metrics.get('true_negatives', 0)
    fp = metrics.get('false_positives', 0)
    fn = metrics.get('false_negatives', 0)
    tp = metrics.get('true_positives', 0)
    
    cm = np.array([[tn, fp], [fn, tp]])
    
    # Plot
    ax = axes[idx]
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=ax,
                xticklabels=['Ineligible', 'Eligible'],
                yticklabels=['Ineligible', 'Eligible'])
    ax.set_title(f'{name}', fontsize=12, fontweight='bold')
    ax.set_ylabel('True Label')
    ax.set_xlabel('Predicted Label')

plt.tight_layout()
plt.savefig(VIZ_DIR / 'confusion_matrices.png', dpi=300, bbox_inches='tight')
plt.show()
```

## Execution Time Analysis

```python
# Time comparison
fig, ax = plt.subplots(figsize=(10, 6))

sns.barplot(data=metrics_df, x='Matcher', y='Time (s)', ax=ax, palette='viridis')
ax.set_title('Execution Time Comparison', fontsize=16, fontweight='bold')
ax.set_ylabel('Time (seconds)', fontsize=12)
ax.set_xlabel('Matcher', fontsize=12)
ax.tick_params(axis='x', rotation=45)

for container in ax.containers:
    ax.bar_label(container, fmt='%.1f')

plt.tight_layout()
plt.savefig(VIZ_DIR / 'execution_time.png', dpi=300, bbox_inches='tight')
plt.show()
```

## Trade-off Analysis

```python
# Accuracy vs Time trade-off
fig, ax = plt.subplots(figsize=(10, 6))

scatter = ax.scatter(metrics_df['Time (s)'], metrics_df['F1'], 
                     s=200, alpha=0.6, c=range(len(metrics_df)), cmap='Set2')

for idx, row in metrics_df.iterrows():
    ax.annotate(row['Matcher'], 
                (row['Time (s)'], row['F1']),
                xytext=(5, 5), textcoords='offset points',
                fontsize=10, fontweight='bold')

ax.set_xlabel('Execution Time (seconds)', fontsize=12)
ax.set_ylabel('F1 Score', fontsize=12)
ax.set_title('Performance vs Efficiency Trade-off', fontsize=16, fontweight='bold')
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(VIZ_DIR / 'tradeoff_analysis.png', dpi=300, bbox_inches='tight')
plt.show()
```

## Summary Statistics

```python
print("="*60)
print("EVALUATION SUMMARY")
print("="*60)
print(f"\nBest Accuracy: {metrics_df.loc[metrics_df['Accuracy'].idxmax(), 'Matcher']} "
      f"({metrics_df['Accuracy'].max():.3f})")
print(f"Best F1 Score: {metrics_df.loc[metrics_df['F1'].idxmax(), 'Matcher']} "
      f"({metrics_df['F1'].max():.3f})")
print(f"Fastest: {metrics_df.loc[metrics_df['Time (s)'].idxmin(), 'Matcher']} "
      f"({metrics_df['Time (s)'].min():.1f}s)")
print("\nFull Results:")
print(metrics_df.to_string(index=False))
print("="*60)
```

## Export Report

```python
# Create summary report
report = f"""
# Clinical Trial Matching Evaluation Report

Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}

## Summary

Total matchers evaluated: {len(results)}

## Performance Metrics

{metrics_df.to_markdown(index=False)}

## Key Findings

1. **Best Overall Performance**: {metrics_df.loc[metrics_df['F1'].idxmax(), 'Matcher']} 
   achieved the highest F1 score of {metrics_df['F1'].max():.3f}

2. **Fastest Execution**: {metrics_df.loc[metrics_df['Time (s)'].idxmin(), 'Matcher']} 
   completed in {metrics_df['Time (s)'].min():.1f} seconds

3. **Trade-off**: The hybrid approach balances accuracy and efficiency

## Visualizations

- Metrics Comparison: visualizations/metrics_comparison.png
- Confusion Matrices: visualizations/confusion_matrices.png
- Execution Time: visualizations/execution_time.png
- Trade-off Analysis: visualizations/tradeoff_analysis.png
"""

with open(VIZ_DIR / "evaluation_report.md", 'w') as f:
    f.write(report)

print("Report saved to:", VIZ_DIR / "evaluation_report.md")
```
