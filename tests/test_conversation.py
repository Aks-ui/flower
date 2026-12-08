from jarvis.brain.conversation import Conversation


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def turn(n: int):
    return [{"role": "user", "content": f"q{n}"}, {"role": "assistant", "content": f"a{n}"}]


def test_keeps_only_last_n_turns():
    conversation = Conversation(max_turns=3)
    for n in range(5):
        conversation.add_turn(turn(n))
    assert [m["content"] for m in conversation.history()] == ["q2", "a2", "q3", "a3", "q4", "a4"]


def test_resets_after_idle_timeout():
    clock = FakeClock()
    conversation = Conversation(idle_reset_s=180, clock=clock)
    conversation.add_turn(turn(1))
    clock.now = 179
    assert not conversation.reset_if_stale()
    clock.now = 181
    assert conversation.reset_if_stale()
    assert conversation.history() == []


def test_history_copies_are_safe_to_extend():
    conversation = Conversation()
    conversation.add_turn(turn(1))
    history = conversation.history()
    history.append({"role": "user", "content": "extra"})
    history[0]["content"] = "changed"
    assert conversation.history()[0]["content"] == "q1"
    assert len(conversation.history()) == 2
