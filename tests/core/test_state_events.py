import threading


def test_events_are_created_when_needed():
    from rafcon.core.states.execution_state import ExecutionState
    state = ExecutionState("state")
    assert not (state.preempted or state.started or state.paused)
    state.preempted = False
    assert "_preempted_event" not in vars(state)

    # a script can keep the event, as the dialog libraries do
    event = state._preempted
    assert isinstance(event, threading.Event) and not event.is_set()
    state.preempted = True
    assert event.is_set() and state.preempted and state._preempted is event
    state.preempted = False
    assert not event.is_set()
    event.set()
    assert state.preempted


def test_waiting_for_events():
    from rafcon.core.states.execution_state import ExecutionState
    for attribute, function in (("paused", "wait_for_interruption"), ("preempted", "wait_for_interruption"),
                                ("started", "wait_for_unpause"), ("preempted", "wait_for_unpause")):
        # the event is set before somebody waits for it
        state = ExecutionState("state")
        assert not getattr(state, function)(0)
        setattr(state, attribute, True)
        assert getattr(state, function)(0)
        setattr(state, attribute, False)
        assert not getattr(state, function)(0)
        # and while somebody waits
        state = ExecutionState("state")
        results = []
        thread = threading.Thread(target=lambda: results.append(getattr(state, function)(10)))
        thread.start()
        setattr(state, attribute, True)
        thread.join()
        assert results == [True]
        assert getattr(state, attribute)


def test_events_are_not_shared():
    from rafcon.core.states.execution_state import ExecutionState
    first, second = ExecutionState("first"), ExecutionState("second")
    first.preempted = True
    assert not second.preempted
    assert first._preempted is not second._preempted
