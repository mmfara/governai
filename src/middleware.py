# from langchain.agents.middleware import (
#     SummarizationMiddleware
# )

# from src.models import get_llm


# def get_governance_middleware():

#     return [
#         SummarizationMiddleware(
#             model=get_llm(),
#             trigger=("tokens", 12000),
#             keep=("messages", 10)
#         )
#     ]


from langchain.agents.middleware import (
    SummarizationMiddleware,
    HumanInTheLoopMiddleware,
    ToolCallLimitMiddleware
)

from src.models import get_llm



def get_governance_middleware():

    return [

        SummarizationMiddleware(
            model=get_llm(),
            trigger=("tokens", 24000),
            keep=("messages", 15)
        ),

        ToolCallLimitMiddleware(
            tool_name="search_eu_ai_act",
            run_limit=10,
            exit_behavior="continue"
        )

    ]


def get_review_middleware():

    return [
        HumanInTheLoopMiddleware(
            interrupt_on={
                "finalize_assessment": {
                    "allowed_decisions": [
                        "approve",
                        "edit",
                        "reject"
                    ]
                }
            },
            description_prefix=(
                "Human approval required before "
                "finalizing this AI risk assessment"
            )
        )
    ]