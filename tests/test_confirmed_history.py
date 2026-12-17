
from uuid import uuid4

from src.memory import (
    get_checkpointer,
    load_confirmed_history,
    save_confirmed_history
)

from src.agent import get_confirmed_user_history


def main():

    thread_id = f"memory_test_{uuid4()}"

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    confirmed_history = [
        {
            "role": "user",
            "content": (
                "Our company uses an AI system "
                "to screen job applicants."
            )
        },
        {
            "role": "user",
            "content": (
                "The system automatically rejects "
                "unsuitable applicants."
            )
        }
    ]

    print("\n--- CONFIRMED HISTORY TEST ---")

    # TEST 1: Initial storage.

    save_confirmed_history(
        thread_id,
        confirmed_history
    )

    print("Initial history storage: PASSED")

    # TEST 2: Persistent retrieval.

    recovered_history = load_confirmed_history(
        thread_id
    )

    assert recovered_history == confirmed_history

    print("Persistent retrieval: PASSED")

    # TEST 3: Agent integration.

    with get_checkpointer() as checkpointer:

        recovered_history = (
            get_confirmed_user_history(
                checkpointer,
                config
            )
        )

        assert recovered_history == confirmed_history

    print("Agent history retrieval: PASSED")

    # TEST 4: History update.

    updated_history = confirmed_history + [
        {
            "role": "user",
            "content": (
                "A human recruiter reviews "
                "all rejected applications."
            )
        }
    ]

    save_confirmed_history(
        thread_id,
        updated_history
    )

    assert (
        load_confirmed_history(thread_id)
        == updated_history
    )

    print("History update: PASSED")

    # TEST 5: Idempotent storage.

    save_confirmed_history(
        thread_id,
        updated_history
    )

    assert (
        load_confirmed_history(thread_id)
        == updated_history
    )

    assert len(
        load_confirmed_history(thread_id)
    ) == 3

    print("Idempotent storage: PASSED")

    # TEST 6: Thread isolation.

    unrelated_thread = f"unrelated_{uuid4()}"

    assert (
        load_confirmed_history(unrelated_thread)
        == []
    )

    save_confirmed_history(
        unrelated_thread,
        [
            {
                "role": "user",
                "content": "An unrelated AI system."
            }
        ]
    )

    assert (
        load_confirmed_history(thread_id)
        == updated_history
    )

    print("Thread isolation: PASSED")

    # TEST 7: Reject assistant-generated information.

    invalid_history = [
        {
            "role": "assistant",
            "content": "An unconfirmed assumption."
        }
    ]

    try:

        save_confirmed_history(
            thread_id,
            invalid_history
        )

    except ValueError:

        print("User-only history validation: PASSED")

    else:

        raise AssertionError(
            "Assistant-generated information "
            "was incorrectly accepted."
        )

    assert (
        load_confirmed_history(thread_id)
        == updated_history
    )

    print("\nRecovered final history:")

    for message in load_confirmed_history(thread_id):

        print("-", message["content"])

    print("\n--- ALL MEMORY CHECKS PASSED ---")


if __name__ == "__main__":

    main()
