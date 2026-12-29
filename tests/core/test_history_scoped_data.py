from tests import utils


def test_history_keeps_the_values_of_each_point_in_time():
    """The history items share unchanged values, later executions must not change the recorded ones"""
    import rafcon.core.singleton as singleton
    from rafcon.core.execution.execution_history_items import CallItem, ReturnItem
    from rafcon.core.state_machine import StateMachine
    from rafcon.core.states.execution_state import ExecutionState
    from rafcon.core.states.hierarchy_state import HierarchyState
    utils.initialize_environment_core()
    try:
        root = HierarchyState("root", state_id="ROOT")
        root.add_scoped_variable("counter", "int", 0, scoped_variable_id=1)
        root.add_scoped_variable("constant", "int", 5, scoped_variable_id=2)
        names = ["A", "B", "C"]
        for name in names:
            state = ExecutionState(name, state_id=name)
            state.script_text = "def execute(self, inputs, outputs, gvm):\n" \
                                "    outputs['out'] = inputs['in'] + 1\n    return 0\n"
            state.add_input_data_port("in", "int", 0, data_port_id=1)
            state.add_output_data_port("out", "int", 0, data_port_id=2)
            root.add_state(state)
            root.add_data_flow("ROOT", 1, name, 1)
            root.add_data_flow(name, 2, "ROOT", 1)
        root.set_start_state("A")
        for origin, target in (("A", "B"), ("B", "C")):
            root.add_transition(origin, 0, target, None)
        root.add_transition("C", 0, "ROOT", 0)

        state_machine = StateMachine(root)
        singleton.state_machine_manager.add_state_machine(state_machine)
        singleton.state_machine_execution_engine.start(state_machine.state_machine_id)
        singleton.state_machine_execution_engine.join()

        items = [item for item in state_machine.execution_histories[0]
                 if isinstance(item, (CallItem, ReturnItem)) and item.state_reference is not root]
        assert [type(item) for item in items] == [CallItem, ReturnItem] * 3
        assert [item.scoped_data["1ROOT"].value for item in items] == [0, 1, 1, 2, 2, 3]
        assert [item.child_state_input_output_data for item in items] == \
            [{"in": 0}, {"out": 1}, {"in": 1}, {"out": 2}, {"in": 2}, {"out": 3}]
        assert len({id(item.scoped_data) for item in items}) == len(items)
        assert len({id(item.scoped_data["2ROOT"]) for item in items}) == 1
    finally:
        utils.shutdown_environment_only_core()


def test_time_stamps_are_increasing():
    from rafcon.core.state_elements.scope import generate_time_stamp
    time_stamps = [generate_time_stamp() for _ in range(1000)]
    assert time_stamps == sorted(set(time_stamps))
