import pytest


@pytest.fixture
def container():
    from rafcon.core.states.execution_state import ExecutionState
    from rafcon.core.states.hierarchy_state import HierarchyState
    container = HierarchyState("container", state_id="CONTAINER")
    for name in "AB":
        state = ExecutionState(name, state_id=name)
        state.add_input_data_port("in", "int", 0, data_port_id=1)
        state.add_input_data_port("other_in", "int", 0, data_port_id=2)
        state.add_output_data_port("out", "int", 0, data_port_id=3)
        container.add_state(state)
    container.add_scoped_variable("scoped", "int", 7, scoped_variable_id=4)
    container.add_scoped_variable("other", "int", 8, scoped_variable_id=5)
    container.add_default_values_of_scoped_variables_to_scoped_data()
    return container


def get_inputs(container, name="A"):
    return container.get_inputs_for_state(container.states[name])


def test_changed_data_flows_are_used(container):
    assert get_inputs(container) == {"in": 0, "other_in": 0}
    flow_id = container.add_data_flow("CONTAINER", 4, "A", 1)
    assert get_inputs(container) == {"in": 7, "other_in": 0}
    flow = container.data_flows[flow_id]
    flow.modify_origin("CONTAINER", 5)
    assert get_inputs(container) == {"in": 8, "other_in": 0}
    flow.from_key = 4
    assert get_inputs(container) == {"in": 7, "other_in": 0}
    flow.to_key = 2
    assert get_inputs(container) == {"in": 0, "other_in": 7}
    flow.modify_target("B", 1)
    assert get_inputs(container) == {"in": 0, "other_in": 0}
    assert get_inputs(container, "B") == {"in": 7, "other_in": 0}
    with pytest.raises(ValueError):
        flow.modify_target("B", 99)
    assert get_inputs(container, "B") == {"in": 7, "other_in": 0}
    container.remove_data_flow(flow_id)
    assert get_inputs(container, "B") == {"in": 0, "other_in": 0}


def test_replaced_data_flows_are_used(container):
    from rafcon.core.state_elements.data_flow import DataFlow
    container.add_data_flow("CONTAINER", 4, "A", 1, data_flow_id=1)
    assert get_inputs(container)["in"] == 7
    container.data_flows = {1: DataFlow("CONTAINER", 5, "A", 1, 1)}
    assert get_inputs(container)["in"] == 8
    container.data_flows.pop(1)
    assert get_inputs(container)["in"] == 0


def test_newest_value_is_used(container):
    """With several data flows to the same port, the value which was written last wins, not the order of the flows"""
    container.add_data_flow("CONTAINER", 4, "A", 1)
    container.add_data_flow("CONTAINER", 5, "A", 1)
    container.add_data_flow("B", 3, "CONTAINER", 4)
    assert get_inputs(container)["in"] == 8
    container.update_scoped_variables_with_output_dictionary({"out": 9}, container.states["B"])
    assert get_inputs(container)["in"] == 9


def test_changed_transitions_are_used(container):
    a, b = container.states["A"], container.states["B"]
    assert container.get_transition_for_outcome(a, a.outcomes[0]) is None
    transition_id = container.add_transition("A", 0, "B", None)
    transition = container.transitions[transition_id]
    assert container.get_transition_for_outcome(a, a.outcomes[0]) is transition
    transition.modify_origin("B", 0)
    assert container.get_transition_for_outcome(a, a.outcomes[0]) is None
    assert container.get_transition_for_outcome(b, b.outcomes[0]) is transition
    transition.from_state = "A"
    assert container.get_transition_for_outcome(a, a.outcomes[0]) is transition
    transition.from_outcome = -1
    assert container.get_transition_for_outcome(a, a.outcomes[0]) is None
    assert container.get_transition_for_outcome(a, a.outcomes[-1]) is transition
    container.remove_transition(transition_id)
    assert container.get_transition_for_outcome(a, a.outcomes[-1]) is None


def test_changed_state_id_is_used(container):
    container.add_data_flow("CONTAINER", 4, "A", 1)
    assert get_inputs(container)["in"] == 7
    container.change_state_id("NEW")
    container.add_default_values_of_scoped_variables_to_scoped_data()
    container.scoped_data["4NEW"].value = 10
    assert get_inputs(container)["in"] == 10
    container.change_state_id("NEWER")
    assert get_inputs(container)["in"] == 0
