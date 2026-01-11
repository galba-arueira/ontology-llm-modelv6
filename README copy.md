# Model v6 - Ontology-Guided Investigation System

## 📋 Overview

This repository contains the experimental artifacts for the **Model v6** research project, which demonstrates that compact language models (3B parameters) guided by domain ontologies can achieve performance comparable to models 7× larger in specialized investigative tasks.

**Key Results**: 85.3% accuracy with 15× speedup and 96% cost reduction compared to 20B baseline.

---

## 📁 Repository Structure

```
ontology-llm-modelv6/
├── modelv6/              # Qwen2.5-3B test execution logs
│   └── *.log            # Individual test run timestamps and results
├── gptoss20b/           # GPT-OSS 20B baseline test logs
│   └── *.log            # Baseline comparison execution traces
├── ontologia.ttl        # OIC-v6 Domain Ontology (OWL/Turtle)
└── README.md            # This file
```

---

## 🧪 Experimental Artifacts

### 1. Model v6 Test Logs (`modelv6/*.log`)

Execution traces from the **Qwen2.5-3B-Instruct** model running in ontology-guided agentic mode using MCP (Model Context Protocol) tools.

**Configuration**:
- **Model**: Qwen2.5-3B-Instruct
- **Architecture**: Dual-mode (Router @ temp=0.0 + Explainer @ temp=0.3)
- **Tools**: 17 specialized Neo4j query functions
- **Test Suite**: 224 cases (4 complexity levels)

**Log Format**:
```
[TIMESTAMP] Query: "Quem é o dono do telefone 11999887766?"
[TIMESTAMP] Tool Selected: buscar_dono_telefone
[TIMESTAMP] Cypher: MATCH (p:TargetPerson)-[:HAS_PHONE]->...
[TIMESTAMP] Result: SUCCESS (7.6s)
```

**Metrics**:
- **Total Runtime**: 28.4 minutes
- **Accuracy**: 85.3% (191/224)
- **Median Latency**: 7.6s per query

---

### 2. Baseline Test Logs (`gptoss20b/*.log`)

Execution traces from the **GPT-OSS 20B** baseline model using schema-aware prompting (no ontology guidance).

**Configuration**:
- **Model**: GPT-OSS-20B (open-source)
- **Architecture**: Single-shot generation with full DB schema in context
- **Approach**: Direct Cypher generation (no MCP tools)
- **Test Suite**: Same 224 cases

**Log Format**:
```
[TIMESTAMP] Query: "Quem é o dono do telefone 11999887766?"
[TIMESTAMP] Generated Cypher: MATCH (p:TargetPerson)...
[TIMESTAMP] Result: SUCCESS (116.2s)
```

**Metrics**:
- **Total Runtime**: 7 hours 14 minutes
- **Accuracy**: 89.7% (201/224)
- **Median Latency**: 116.2s per query

---

### 3. Domain Ontology (`ontologia.ttl`)

The **OIC-v6 (Open Investigation Core)** ontology in Turtle/RDF format.

**Specifications**:
- **Format**: OWL 2 DL (Web Ontology Language)
- **Classes**: 52 (TargetPerson, Vehicle, Case, PhoneNumber, etc.)
- **Object Properties**: 27 (includes Property Chains for multi-hop inference)
- **Datatype Properties**: 15 (identifiers, timestamps, scores)
- **Validation**: SHACL shapes for data integrity
- **Standards**: Aligned with UCO (Unified Cyber Ontology)

**Key Features**:
- **Interoperability**: `owl:equivalentClass` mappings for legacy vocabularies
- **Inference**: Property chains for automatic link discovery (3-hop reasoning)
- **Validation**: SHACL constraints for forensic chain-of-custody
- **Cybercrime Taxonomy**: Technical classification (`:Ransomware`, `:Phishing`) decoupled from legal codes

**Statistics** (validated with OWL-RL reasoner):
- Base triples: 587
- Inferred triples: 2799 (476% inference rate)
- Consistency: ✅ No logical contradictions detected

---

## 🔬 Experimental Design

### Test Suite Breakdown

| Level | Type | Description | Count | % |
|-------|------|-------------|-------|---|
| **I** | Lookup | Direct attribute retrieval (1-hop) | 102 | 45.5% |
| **II** | Relational | Single relationship navigation (2-hop) | 54 | 24.1% |
| **III** | Multi-Hop | Complex inference (≥3 hops) | 27 | 12.1% |
| **IV** | Stress | Edge cases, format variations | 41 | 18.3% |
| | | **Total** | **224** | **100%** |

### Performance Comparison

| Metric | Model v6 (3B) | Baseline (20B) | Improvement |
|--------|---------------|----------------|-------------|
| **Accuracy** | 85.3% | 89.7% | -4.4% (not significant, p=0.199) |
| **Runtime** | 28.4 min | 434 min | **15.3× faster** |
| **Cost/1K queries** | $0.04 | $0.40 | **10× cheaper** |
| **Syntax Errors** | 0% | 12% | **100% reduction** |

---

## 🛠️ Usage

### Loading the Ontology

**Neo4j (Cypher)**:
```cypher
// Import Turtle file into Neo4j using neosemantics (n10s)
CALL n10s.rdf.import.fetch(
  "file:///path/to/ontologia.ttl", 
  "Turtle"
);
```

**Python (rdflib)**:
```python
from rdflib import Graph

g = Graph()
g.parse("ontologia.ttl", format="turtle")

# Query example
query = """
PREFIX : <http://www.lrge.systems/ontologies/oic#>
SELECT ?name WHERE {
    ?person a :TargetPerson ;
            :cpf "12345678900" ;
            foaf:name ?name .
}
"""
results = g.query(query)
```

### Analyzing Test Logs

**Extract accuracy by level**:
```bash
# Count successes in Model v6
grep "Result: SUCCESS" modelv6/*.log | wc -l

# Analyze latency distribution
grep "Result:" modelv6/*.log | grep -oP '\([\d.]+s\)' | \
  awk -F'[()]' '{print $2}' | sort -n | head -20
```

---

## 📊 Validation

The ontology was validated using:
- **Syntax**: RDFLib 7.4.0 Turtle parser ✅
- **Logic**: OWL-RL reasoner (no contradictions) ✅  
- **Inference**: 2799 automatic derivations (476% expansion) ✅

See [`validation_report.md`](../artigo/artigo_lascas/validation_report.md) for full technical audit.

---

## 📄 Citation

If you use these artifacts in your research, please cite:

```bibtex
@article{arueira2026modelv6,
  title={Architecture over Scale: Compact LLMs Achieve Competitive Performance in Specialized Domains via Ontology Guidance},
  author={Arueira, Galba and others},
  journal={arXiv preprint},
  year={2026}
}
```

---

## 📝 License

**Research Artifacts** - Available for academic and non-commercial use.  
Ontology: CC BY 4.0  
Code/Logs: MIT License

---

## 🔗 Related Resources

- **Full Paper**: 
- **Ontology Specification**: [`ontologia.md`](../artigo/artigo_lascas/ontologia.md)
- **Validation Report**: [`validation_report.md`](../artigo/artigo_lascas/validation_report.md)
- **SHACL Shapes**: [`oic_shacl_shapes.ttl`](../artigo/artigo_lascas/oic_shacl_shapes.ttl)
- **SWRL Rules**: [`oic_swrl_rules.ttl`](../artigo/artigo_lascas/oic_swrl_rules.ttl)

---

**Last Updated**: 2026-01-11  
**Contact**: arueira95@gmail.com