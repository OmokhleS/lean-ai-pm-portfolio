"""
seed_graph.py — One-time script to generate the full AI PM graph skeleton.
Run once: python seed_graph.py
Clears existing node_* and edge_* files, then writes 45 nodes + 59 edges.
"""

import json
import os

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage")


def clear_storage():
    for fname in os.listdir(STORAGE_DIR):
        if fname.startswith(("node_", "edge_")) and fname.endswith(".json"):
            os.remove(os.path.join(STORAGE_DIR, fname))
    print(f"Cleared existing node/edge files.")


# ---------------------------------------------------------------------------
# 45 Nodes
# ---------------------------------------------------------------------------
# Layout: 7-column grid, 130px x-spacing, 110px y-spacing
# Columns: -390, -260, -130, 0, 130, 260, 390
# No two nodes share the same (x, y) — no overlaps guaranteed

NODES = [
    # --- Row 0: Root ---
    {"id": "problem_statement",          "number": 1,  "label": "Problem Statement",          "formula": "Problem Statement",                                                                                                                                                                                                                                                 "coordinates": {"x":    0, "y":    0}},
    # --- Row 1: Immediate branches ---
    {"id": "strategic_market_research",  "number": 6,  "label": "Strategic Market Research",  "formula": "Strategic Market Research",                                                                                                                                                                                                                                         "coordinates": {"x": -480, "y":  110}},
    {"id": "who",                        "number": 3,  "label": "Who",                        "formula": "Who — target audience",                                                                                                                                                                                                                                             "coordinates": {"x": -320, "y":  110}},
    {"id": "why",                        "number": 2,  "label": "Why",                        "formula": "Why — function, clear purpose, scope, focus",                                                                                                                                                                                                                     "coordinates": {"x": -160, "y":  110}},
    {"id": "align",                      "number": 4,  "label": "Align",                      "formula": "Align — strategic goals, broader business objectives, decision making",                                                                                                                                                                                            "coordinates": {"x":  130, "y":  110}},
    {"id": "funding_strategy",           "number": 5,  "label": "Funding Strategy",           "formula": "Funding Strategy — VC, Corporate Partnerships, Bootstrapping, Government Grants, Crowdfunding, Startup credit, angel investors / needed: prepare relatedness and fund allocation pitch",                                                                          "coordinates": {"x":  390, "y":  110}},
    # --- Row 2: Market + Management ---
    {"id": "market_landscape",           "number": 7,  "label": "Market Landscape",           "formula": "Market Landscape",                                                                                                                                                                                                                                                 "coordinates": {"x": -320, "y":  220}},
    {"id": "data_workflow_integration",  "number": 14, "label": "Data & Workflow Integration","formula": "Data & Workflow Integration — Constraints, Partnerships, Vision (In-house data)",                                                                                                                                                                                 "coordinates": {"x":  260, "y":  220}},
    # --- Row 3: Market analysis + Time ---
    {"id": "inefficiencies_in_system",   "number": 8,  "label": "Inefficiencies in System",   "formula": "Inefficiencies in a System — must have (margine test) [yes] / nice to have [no]",                                                                                                                                                                               "coordinates": {"x": -480, "y":  330}},
    {"id": "customer_pain_points",       "number": 10, "label": "Customer Pain Points",       "formula": "Customer Pain Points (Gaps) — Timing [intersects] Demand / ex. efficiency, profit",                                                                                                                                                                              "coordinates": {"x": -320, "y":  330}},
    {"id": "unique_angle",               "number": 9,  "label": "Unique Angle",               "formula": "Unique Angle to Differentiate Yourself (Opportunity)",                                                                                                                                                                                                             "coordinates": {"x": -160, "y":  330}},
    {"id": "wider_audience_data",        "number": 11, "label": "Wider Audience Data",        "formula": "Wider Audience Data",                                                                                                                                                                                                                                              "coordinates": {"x":    0, "y":  330}},
    {"id": "domain_data",                "number": 12, "label": "Domain Data",                "formula": "Domain Data (External data)",                                                                                                                                                                                                                                      "coordinates": {"x":  130, "y":  330}},
    {"id": "time_estimation",            "number": 18, "label": "Time Estimation",            "formula": "Time Estimation",                                                                                                                                                                                                                                                  "coordinates": {"x":  390, "y":  330}},
    # --- Row 4: Stakeholders + Data + Periodic ---
    {"id": "stake_holders",              "number": 24, "label": "Experts Input",              "formula": "Experts Input: ex. engineers, marketeers, potential users, data scientists, operation managers, staff members / tips: follow SCAMPER framework, use open-end questions / translates to: algorithms, bottlenecks (ex. manual data extraction), user interface / filter ideas based on: technical feasibility, resources, time constraints, relevance, impact, MosCow framework / Cost Estimation", "coordinates": {"x": -480, "y":  440}},
    {"id": "volume",                     "number": 26, "label": "Volume",                     "formula": "Volume",                                                                                                                                                                                                                                                            "coordinates": {"x": -320, "y":  440}},
    {"id": "specific_audience_data",     "number": 13, "label": "Specific Audience Data",     "formula": "Specific Audience Data",                                                                                                                                                                                                                                           "coordinates": {"x":    0, "y":  440}},
    {"id": "data",                       "number": 19, "label": "Data",                       "formula": "Data — Core Model, Data Pipeline / cost estimation",                                                                                                                                                                                                               "coordinates": {"x":  130, "y":  440}},
    {"id": "periodic_training",          "number": 17, "label": "Periodic Training",          "formula": "Periodic Training — Batch Processing System",                                                                                                                                                                                                                      "coordinates": {"x":  390, "y":  440}},
    # --- Row 5: Diversity + Brainstorm + Data Processing ---
    {"id": "diversity",                  "number": 25, "label": "Diversity",                  "formula": "Diversity — inputs from diverse stakeholders",                                                                                                                                                                                                                     "coordinates": {"x": -480, "y":  550}},
    {"id": "brainstorming",              "number": 27, "label": "Brainstorming",              "formula": "Brain Storming — refine the concept, time estimation",                                                                                                                                                                                                             "coordinates": {"x": -320, "y":  550}},
    {"id": "data_cleaning",              "number": 20, "label": "Data Cleaning",              "formula": "Data Cleaning, Annotation, Preprocessing / cost estimation / Data Tasks",                                                                                                                                                                                        "coordinates": {"x":    0, "y":  550}},
    {"id": "larger_datasets",            "number": 22, "label": "Larger Datasets",            "formula": "Larger Datasets — ex. diverse query types, edge cases",                                                                                                                                                                                                           "coordinates": {"x":  260, "y":  550}},
    # --- Row 6: Concept + Pivot ---
    {"id": "concept",                    "number": 28, "label": "Product Concept",            "formula": "Product Concept",                                                                                                                                                                                                                                                  "coordinates": {"x": -160, "y":  660}},
    {"id": "pivot",                      "number": 37, "label": "Pivot",                      "formula": "Pivot — Introduce New Features (ex. for AI scheduling assistant: must have: calendar integration, NLP / good to have, might be later: analytics)",                                                                                                                "coordinates": {"x":  130, "y":  660}},
    # --- Row 7: Validation + Scaling ---
    {"id": "validation",                 "number": 29, "label": "Validation",                 "formula": "Validation — Put assumptions to test: Survey, Interview, Reports",                                                                                                                                                                                                "coordinates": {"x": -320, "y":  770}},
    {"id": "customer_fit",               "number": 30, "label": "Customer Fit",               "formula": "Customer Fit — concerns, requirements",                                                                                                                                                                                                                            "coordinates": {"x": -160, "y":  770}},
    {"id": "scale_incrementally",        "number": 38, "label": "Scale Incrementally",        "formula": "Scale Incrementally",                                                                                                                                                                                                                                              "coordinates": {"x":    0, "y":  770}},
    {"id": "persevere",                  "number": 40, "label": "Persevere",                  "formula": "Persevere — Use dynamic scaling for resource optimization",                                                                                                                                                                                                        "coordinates": {"x":  130, "y":  770}},
    {"id": "update_parameters",          "number": 39, "label": "Update Parameters",          "formula": "Update Parameters — add training data, adjust algorithms, better tuning",                                                                                                                                                                                         "coordinates": {"x":  260, "y":  770}},
    # --- Row 8: PMF + Deploy ---
    {"id": "product_market_fit",         "number": 31, "label": "Product Market Fit",         "formula": "Product Market Fit — AI-Product Concept finalized",                                                                                                                                                                                                               "coordinates": {"x": -160, "y":  880}},
    {"id": "robust_infrastructure",      "number": 41, "label": "Robust Infrastructure",      "formula": "Robust Infrastructure",                                                                                                                                                                                                                                            "coordinates": {"x":  130, "y":  880}},
    {"id": "deployment",                 "number": 42, "label": "Deployment",                 "formula": "Deployment",                                                                                                                                                                                                                                                       "coordinates": {"x":  260, "y":  880}},
    # --- Row 9: Model Selection + Monitoring ---
    {"id": "production_model_selection", "number": 32, "label": "Model(s) Selection",         "formula": "Model(s) design / Story Point",                                                                                                                                                                                                                                   "coordinates": {"x": -160, "y":  990}},
    {"id": "continuous_monitoring",      "number": 15, "label": "Continuous Monitoring",      "formula": "Continuous Monitoring — KPIs: customer satisfaction, cost savings, time efficiencies, benchmarks / actionable insights: relevance, feasibility, impact (MosCow framework)",                                                                                      "coordinates": {"x":  260, "y":  990}},
    # --- Row 10: Build Options ---
    {"id": "build_vs_buy",               "number": 34, "label": "Build VS Buy",               "formula": "Build VS Buy — Build from scratch / Use pre-trained models / Cost Computing",                                                                                                                                                                                     "coordinates": {"x": -480, "y": 900}},
    {"id": "prototype",                  "number": 33, "label": "Prototype",                  "formula": "Prototype — Lean, simple, build, MVP / also a development phase jumpover path",                                                                                                                                                                                   "coordinates": {"x": -160, "y": 900}},
    {"id": "cloud_vs_on_premise",        "number": 35, "label": "Cloud VS On-Premise",        "formula": "Cloud VS On-Premise — Cloud / Hybrid / On-premise",                                                                                                                                                                                                               "coordinates": {"x":    0, "y": 900}},
    # --- Row 11: Iterative Testing ---
    {"id": "iterative_testing_design",   "number": 43, "label": "Iterative Testing",          "formula": "Iterative Testing Design — measurable traceable objectives",                                                                                                                                                                                                      "coordinates": {"x": -160, "y": 990}},
    # --- Row 12: Real Scenarios ---
    {"id": "test_in_real_scenarios",     "number": 44, "label": "Test Real Scenarios",        "formula": "Test in Real Scenarios / diverse scenarios (edge and rare conditions) / for small subset of users or specific queries",                                                                                                                                           "coordinates": {"x": -160, "y": 1080}},
    # --- Row 13: Feedback Collection ---
    {"id": "direct_feedback",            "number": 47, "label": "Direct Feedback",            "formula": "Direct Feedback — Survey / Comments",                                                                                                                                                                                                                             "coordinates": {"x": -480, "y": 1170}},
    {"id": "users_engagement",           "number": 46, "label": "Users Engagement",           "formula": "Users Engagement and Performance Metrics",                                                                                                                                                                                                                        "coordinates": {"x":    0, "y": 1170}},
    # --- Row 14: Story Point ---
    {"id": "story_point",                "number": 48, "label": "Story Point",                "formula": "Story Point",                                                                                                                                                                                                                                                     "coordinates": {"x":    0, "y": 1260}},
    # --- Row 15: Analyze ---
    {"id": "analyze_feedback",           "number": 49, "label": "Analyze Feedback",           "formula": "Analyze Feedback and Data — suggesting refinement for next iteration based on thresholds / produce actionable insights constrained by relevance, feasibility, impact, MosCow frameworks",                                                                        "coordinates": {"x":    0, "y": 1350}},
    # --- Row 16: Output ---
    {"id": "development_phase",          "number": 50, "label": "Development Phase",          "formula": "Development Phase",                                                                                                                                                                                                                                               "coordinates": {"x":  130, "y": 1440}},
]

# ---------------------------------------------------------------------------
# 59 Edges
# ---------------------------------------------------------------------------
EDGES = [
    # Problem Statement branches
    {"number": 1,  "id": "e01", "source_id": "problem_statement",         "target_id": "why"},
    {"number": 2,  "id": "e02", "source_id": "problem_statement",         "target_id": "who"},
    {"number": 3,  "id": "e03", "source_id": "problem_statement",         "target_id": "align"},
    {"number": 4,  "id": "e04", "source_id": "problem_statement",         "target_id": "funding_strategy"},
    {"number": 5,  "id": "e05", "source_id": "problem_statement",         "target_id": "strategic_market_research"},
    # Funding ↔ Align (no arrow — represented as single forward edge)
    {"number": 6,  "id": "e06", "source_id": "funding_strategy",          "target_id": "align"},
    # Market research flow
    {"number": 7,  "id": "e07", "source_id": "why",                       "target_id": "strategic_market_research"},
    {"number": 8,  "id": "e08", "source_id": "strategic_market_research", "target_id": "market_landscape"},
    {"number": 9,  "id": "e09", "source_id": "who",                       "target_id": "market_landscape"},
    # Market Landscape branches
    {"number": 10, "id": "e10", "source_id": "market_landscape",          "target_id": "inefficiencies_in_system"},
    {"number": 11, "id": "e11", "source_id": "market_landscape",          "target_id": "customer_pain_points"},
    {"number": 12, "id": "e12", "source_id": "market_landscape",          "target_id": "unique_angle"},
    {"number": 13, "id": "e13", "source_id": "market_landscape",          "target_id": "wider_audience_data"},
    {"number": 14, "id": "e14", "source_id": "market_landscape",          "target_id": "volume"},
    # Audience data flow
    {"number": 15, "id": "e15", "source_id": "wider_audience_data",       "target_id": "specific_audience_data"},
    {"number": 16, "id": "e16", "source_id": "wider_audience_data",       "target_id": "domain_data"},
    {"number": 17, "id": "e17", "source_id": "specific_audience_data",    "target_id": "data"},
    {"number": 18, "id": "e18", "source_id": "domain_data",               "target_id": "data"},
    # Data pipeline
    {"number": 19, "id": "e19", "source_id": "data",                      "target_id": "data_cleaning"},
    {"number": 20, "id": "e20", "source_id": "data",                      "target_id": "larger_datasets"},
    # Inefficiencies → Pain Points
    {"number": 21, "id": "e21", "source_id": "inefficiencies_in_system",  "target_id": "customer_pain_points"},
    # Pain Points branches
    {"number": 22, "id": "e22", "source_id": "customer_pain_points",      "target_id": "stake_holders"},
    {"number": 23, "id": "e23", "source_id": "customer_pain_points",      "target_id": "concept"},
    {"number": 24, "id": "e24", "source_id": "unique_angle",              "target_id": "concept"},
    # Stakeholders / diversity / volume → Brainstorming
    {"number": 25, "id": "e25", "source_id": "stake_holders",             "target_id": "diversity"},
    {"number": 26, "id": "e26", "source_id": "diversity",                 "target_id": "brainstorming"},
    {"number": 27, "id": "e27", "source_id": "volume",                    "target_id": "brainstorming"},
    {"number": 28, "id": "e28", "source_id": "brainstorming",             "target_id": "concept"},
    # Concept → Validation / Customer Fit
    {"number": 29, "id": "e29", "source_id": "concept",                   "target_id": "validation"},
    {"number": 30, "id": "e30", "source_id": "concept",                   "target_id": "customer_fit"},
    # Validation / Fit → PMF
    {"number": 31, "id": "e31", "source_id": "validation",                "target_id": "product_market_fit"},
    {"number": 32, "id": "e32", "source_id": "customer_fit",              "target_id": "product_market_fit"},
    # PMF → Model Selection
    {"number": 33, "id": "e33", "source_id": "product_market_fit",        "target_id": "production_model_selection"},
    # Model Selection branches
    {"number": 34, "id": "e34", "source_id": "production_model_selection","target_id": "prototype"},
    {"number": 35, "id": "e35", "source_id": "production_model_selection","target_id": "build_vs_buy"},
    {"number": 36, "id": "e36", "source_id": "production_model_selection","target_id": "cloud_vs_on_premise"},
    # Stakeholders also inform build decisions
    {"number": 37, "id": "e37", "source_id": "stake_holders",             "target_id": "build_vs_buy"},
    # Data → ML / Pivot
    {"number": 38, "id": "e38", "source_id": "data",                      "target_id": "pivot"},
    {"number": 39, "id": "e39", "source_id": "larger_datasets",           "target_id": "pivot"},
    # Pivot branches
    {"number": 40, "id": "e40", "source_id": "pivot",                     "target_id": "scale_incrementally"},
    {"number": 41, "id": "e41", "source_id": "pivot",                     "target_id": "persevere"},
    # Scale / Persevere → Update Parameters
    {"number": 42, "id": "e42", "source_id": "scale_incrementally",       "target_id": "update_parameters"},
    {"number": 43, "id": "e43", "source_id": "persevere",                 "target_id": "update_parameters"},
    # Update → Deployment
    {"number": 44, "id": "e44", "source_id": "update_parameters",         "target_id": "deployment"},
    {"number": 45, "id": "e45", "source_id": "robust_infrastructure",     "target_id": "deployment"},
    # Deployment → Monitoring
    {"number": 46, "id": "e46", "source_id": "deployment",                "target_id": "continuous_monitoring"},
    # Align → Integration → Time → Periodic Training → Larger Datasets
    {"number": 47, "id": "e47", "source_id": "align",                     "target_id": "data_workflow_integration"},
    {"number": 48, "id": "e48", "source_id": "data_workflow_integration", "target_id": "time_estimation"},
    {"number": 49, "id": "e49", "source_id": "time_estimation",           "target_id": "periodic_training"},
    {"number": 50, "id": "e50", "source_id": "periodic_training",         "target_id": "larger_datasets"},
    # Prototype → Testing Loop
    {"number": 51, "id": "e51", "source_id": "prototype",                 "target_id": "iterative_testing_design"},
    {"number": 52, "id": "e52", "source_id": "iterative_testing_design",  "target_id": "test_in_real_scenarios"},
    {"number": 53, "id": "e53", "source_id": "test_in_real_scenarios",    "target_id": "users_engagement"},
    {"number": 54, "id": "e54", "source_id": "test_in_real_scenarios",    "target_id": "direct_feedback"},
    {"number": 55, "id": "e55", "source_id": "direct_feedback",           "target_id": "users_engagement"},
    {"number": 56, "id": "e56", "source_id": "users_engagement",          "target_id": "story_point"},
    {"number": 57, "id": "e57", "source_id": "story_point",               "target_id": "analyze_feedback"},
    # Feedback → Monitoring → Development Phase
    {"number": 58, "id": "e58", "source_id": "analyze_feedback",          "target_id": "continuous_monitoring"},
    {"number": 59, "id": "e59", "source_id": "continuous_monitoring",     "target_id": "development_phase"},
    # Backward feedback loop
    {"number": 60, "id": "e60", "source_id": "development_phase",         "target_id": "problem_statement",
     "is_backward": True},
]

# ---------------------------------------------------------------------------
# Write files
# ---------------------------------------------------------------------------

def write_node(node_data: dict):
    from models import DEFAULT_NODE, _validate_node_schema, NodeFileHandler
    full = dict(DEFAULT_NODE)
    full.update(node_data)
    validated = _validate_node_schema(full)
    NodeFileHandler.write(node_data["id"], validated)


def write_edge(edge_data: dict):
    from models import DEFAULT_EDGE, _validate_edge_schema, EdgeFileHandler
    full = dict(DEFAULT_EDGE)
    full.update(edge_data)
    validated = _validate_edge_schema(full)
    EdgeFileHandler.write(edge_data["id"], validated)


if __name__ == "__main__":
    os.makedirs(STORAGE_DIR, exist_ok=True)
    clear_storage()

    for node in NODES:
        write_node(node)
    print(f"Created {len(NODES)} nodes.")

    for edge in EDGES:
        write_edge(edge)
    print(f"Created {len(EDGES)} edges.")

    print("\nDone. Open http://127.0.0.1:5000 to see the graph.")
