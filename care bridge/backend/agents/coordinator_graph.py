from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from agents.recovery_agent import analyze_recovery
from agents.medication_agent import analyze_medications
from agents.followup_agent import analyze_followups
from agents.coordinator import coordinate_care


class CareState(TypedDict):
    checkins: list
    medicines: list
    followups: list

    recovery_analysis: dict
    medication_analysis: dict
    followup_analysis: dict
    coordination: dict


def recovery_node(state: CareState):
    return {
        "recovery_analysis": analyze_recovery(
            state["checkins"]
        )
    }


def medication_node(state: CareState):
    return {
        "medication_analysis": analyze_medications(
            state["medicines"]
        )
    }


def followup_node(state: CareState):
    return {
        "followup_analysis": analyze_followups(
            state["followups"]
        )
    }


def coordinator_node(state: CareState):
    return {
        "coordination": coordinate_care(
            state["recovery_analysis"],
            state["medication_analysis"],
            state["followup_analysis"]
        )
    }


graph = StateGraph(CareState)

# ==========================================
# AGENTS
# ==========================================

graph.add_node(
    "recovery_agent",
    recovery_node
)

graph.add_node(
    "medication_agent",
    medication_node
)

graph.add_node(
    "followup_agent",
    followup_node
)

graph.add_node(
    "care_coordinator",
    coordinator_node
)

# ==========================================
# START → AGENTS
# ==========================================

graph.add_edge(
    START,
    "recovery_agent"
)

graph.add_edge(
    START,
    "medication_agent"
)

graph.add_edge(
    START,
    "followup_agent"
)

# ==========================================
# AGENTS → COORDINATOR
# ==========================================

graph.add_edge(
    "recovery_agent",
    "care_coordinator"
)

graph.add_edge(
    "medication_agent",
    "care_coordinator"
)

graph.add_edge(
    "followup_agent",
    "care_coordinator"
)

# ==========================================
# COORDINATOR → END
# ==========================================

graph.add_edge(
    "care_coordinator",
    END
)


care_graph = graph.compile()